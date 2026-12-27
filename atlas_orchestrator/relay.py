"""Bounded, account-session-based Atlas task relay.

Run from a trusted copy of this code. Shared queue text is matched against
locally approved tasks; agent output is never used as a shell command.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import core

ROLES = ("gpt", "antigravity")
KEY_ENV = {"OPENAI_API_KEY", "CODEX_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY",
           "ANTIGRAVITY_API_KEY", "GOOGLE_APPLICATION_CREDENTIALS",
           "GOOGLE_CLOUD_API_KEY", "ANTHROPIC_API_KEY", "OPENROUTER_API_KEY",
           "AZURE_OPENAI_API_KEY"}
QUOTA = re.compile(r"rate.limit|quota|resource.exhausted|credit.*exhaust|usage.limit|\b429\b", re.I)
DENIED = re.compile(r"permission denied|approval required|soft.denied|tool.*blocked|requires approval", re.I)


class RelayError(RuntimeError):
    pass


def account_env():
    return {k: v for k, v in os.environ.items() if k.upper() not in KEY_ENV}


def fingerprint(task):
    data = {k: task.get(k) for k in ("id", "role", "title", "depends_on", "acceptance")}
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def run(args, cwd=None, timeout=30, env=None):
    return subprocess.run(args, cwd=cwd, timeout=timeout, env=env, text=True,
                          encoding="utf-8", errors="replace", capture_output=True,
                          stdin=subprocess.DEVNULL)


def git(root, *args):
    p = run(["git", "-C", str(root), *args], timeout=60)
    if p.returncode:
        raise RelayError(f"Git {args[0]} failed; queue preserved for reconciliation")
    return p.stdout.strip()


def sync(config):
    root = Path(config["queue_clone"]).resolve()
    if git(root, "rev-parse", "--show-toplevel").replace("\\", "/").rstrip("/").lower() != str(root).replace("\\", "/").rstrip("/").lower():
        raise RelayError("Queue clone must be a repository root")
    if git(root, "remote", "get-url", "origin") != config["expected_origin"]:
        raise RelayError("Unexpected queue origin")
    if git(root, "branch", "--show-current") != "main" or git(root, "status", "--porcelain"):
        raise RelayError("Queue clone must be clean and on main")
    git(root, "pull", "--ff-only", "origin", "main")
    return root, core.load(root / "queue.json"), git(root, "rev-parse", "HEAD")


def publish(root, data, base, message):
    if git(root, "rev-parse", "HEAD") != base:
        raise RelayError("Queue HEAD changed before publish")
    core.save(root / "queue.json", data)
    git(root, "add", "--", "queue.json")
    git(root, "commit", "-m", message)
    # If this fails, no agent is launched and its local commit is retained.
    git(root, "push", "origin", "HEAD:main")


def candidate(data, config):
    for role in ROLES:
        if role not in config["workers"] or not config["workers"][role].get("enabled"):
            continue
        # Do not overlap active manual or automatic sessions of this role.
        if any(t["role"] == role and t["state"] == "running" for t in data["tasks"]):
            continue
        for task in core.ready(data, role):
            policy = config["approved_tasks"].get(task["id"])
            if policy and re.fullmatch(r"[A-Za-z0-9_-]{1,80}",task["id"]) and policy.get("fingerprint") == fingerprint(task):
                return task, policy
    return None


def check_session(role, env, executable=None):
    exe = shutil.which(executable or ("codex" if role == "gpt" else "agy"))
    if not exe:
        raise RelayError(f"{role}: CLI missing")
    if os.name == "nt" and Path(exe).suffix.lower() in {".cmd", ".bat"}:
        raise RelayError(f"{role}: configure the native executable, not a Windows shell shim")
    args = [exe, "login", "status"] if role == "gpt" else [exe, "login", "--status"]
    p = run(args, env=env, timeout=30)
    output = (p.stdout + p.stderr).lower()
    if p.returncode or (role == "gpt" and "chatgpt" not in output):
        raise RelayError(f"{role}: eligible account session not verified")
    if "api key" in output or "api-key" in output:
        raise RelayError(f"{role}: API-key authentication refused")
    return exe


def agent_args(role, exe, prompt, minutes, model=None):
    if role == "gpt":
        args = [exe, "-a", "never", "exec", "--sandbox", "workspace-write",
                "--ephemeral", "-c", 'model_provider="openai"']
        if model:
            args += ["--model", model]
        return args + [prompt]
    args = [exe, "-p", prompt, "--mode", "auto", "--output-format", "json",
            "--print-timeout", f"{minutes}m"]
    if model:
        args += ["--model", model]
    return args


def parse_result(role, stdout, stderr, code):
    if QUOTA.search(stderr) or QUOTA.search(stdout if code else ""):
        return "quota"
    if code or DENIED.search(stderr):
        return "blocked"
    try:
        data = json.loads(stdout.strip())
        if role == "antigravity":
            if data.get("status") != "SUCCESS":
                return "quota" if QUOTA.search(str(data.get("error"))) else "blocked"
            data = json.loads(data["response"])
        if data.get("status") == "blocked" and QUOTA.search(str(data.get("evidence",""))):
            return "quota"
        if data.get("status") == "done" and isinstance(data.get("evidence"), str) and data["evidence"].strip():
            return "done"
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    return "blocked"


def execute_agent(config, task, policy, exe, env, state):
    role = task["role"]
    work = Path(config["workers"][role]["workspace"]).resolve()
    queue = Path(config["queue_clone"]).resolve()
    if not work.is_dir() or work == queue or queue in work.parents or work in queue.parents:
        raise RelayError("Worker workspace must be separate from queue clone")
    minutes = config["timeout_minutes"]
    jobdir = state / "runs" / (task["id"] + "-" + task["lease"])
    jobdir.mkdir(parents=True, exist_ok=False)
    prompt = ("ATLAS APPROVED TASK. Work only in the configured project workspace. "
              "No paid services, API keys, destructive changes, outside-workspace writes, "
              "or publication of private material. Respect sandbox, account quotas and permissions. "
              "Do not modify the shared task queue. Never claim unperformed tests. "
              "Return only JSON with status (done or blocked) and evidence (concise actual results). "
              "If unable to verify acceptance, return blocked.\n"
              + json.dumps({k: task[k] for k in ("id", "title", "acceptance")}, ensure_ascii=False))
    args = agent_args(role,exe,prompt,minutes,config["workers"][role].get("model"))
    try:
        with (jobdir/"stdout.log").open("wb") as out, (jobdir/"stderr.log").open("wb") as err:
            p = subprocess.run(args, cwd=work, env=env, stdout=out, stderr=err,
                               stdin=subprocess.DEVNULL, timeout=minutes*60+15)
        def tail(path):
            with path.open("rb") as f:
                f.seek(max(0,path.stat().st_size-2_000_000))
                return f.read().decode("utf-8","replace")
        result=parse_result(role,tail(jobdir/"stdout.log"),tail(jobdir/"stderr.log"),p.returncode)
    except subprocess.TimeoutExpired:
        return "blocked", "Agent exceeded the configured time limit; private log retained."
    if result != "done":
        return result, "Account quota or launch limit reached." if result=="quota" else "Agent result not verified; private log retained."
    checks = policy.get("verify", [])
    if not checks:
        return "blocked", "Agent reported completion; no independent acceptance check configured."
    for i, check in enumerate(checks):
        if not isinstance(check,list) or not check or not all(isinstance(x,str) for x in check):
            return "blocked", "Invalid local verification policy."
        try:
            p=run(check,cwd=work,env=env,timeout=120)
        except (OSError,subprocess.TimeoutExpired):
            return "blocked", "Independent verification could not run."
        (jobdir/f"check-{i}.log").write_text(p.stdout+p.stderr,encoding="utf-8")
        if p.returncode:
            return "blocked", "Independent acceptance check failed; log retained."
    # Only fixed generic evidence leaves the private machine.
    return "done", f"Account-session relay completed; {len(checks)} locally approved verification command(s) passed. Detailed evidence stored privately."


def tick(config,state):
    root,data,base=sync(config)
    cooldown=state/"quota.json"
    retry_count=0
    if cooldown.exists():
        retry=json.loads(cooldown.read_text(encoding="utf-8"))
        task=core.get_task(data,retry["task"])
        if task["state"]=="done":
            cooldown.unlink()
        elif time.time()<retry["until"]:
            return "cooldown"
        else:
            policy=config["approved_tasks"].get(task["id"],{})
            if policy.get("fingerprint")!=fingerprint(task) or task["state"] not in {"pending","blocked"}:
                raise RelayError("Quota retry needs reconciliation")
            if retry["attempts"]>=3:
                return "blocked"
            retry_count=retry["attempts"]
            if task["state"]=="blocked":
                if task.get("reason")!="Account quota or launch limit reached.":
                    raise RelayError("Blocked reason changed; no automatic retry")
                check_session(task["role"],account_env(),config["workers"][task["role"]].get("executable"))
                core.retry(data,task["id"],task["role"],core.utcnow(),"Scheduled bounded quota retry")
                publish(root,data,base,f"atlas relay: retry {task['id']}")
                root,data,base=sync(config)
    selection_config=config
    if cooldown.exists():
        selection_config={**config,"approved_tasks":{retry["task"]:config["approved_tasks"][retry["task"]]}}
    selected=candidate(data,selection_config)
    if not selected:
        return "idle"
    task,policy=selected
    if cooldown.exists() and task["id"]!=retry["task"]:
        return "idle"
    env=account_env()
    exe=check_session(task["role"],env,config["workers"][task["role"]].get("executable"))
    work=Path(config["workers"][task["role"]]["workspace"]).resolve()
    if not work.is_dir() or work==root or root in work.parents or work in root.parents:
        raise RelayError("Worker workspace is invalid or overlaps queue")
    if not policy.get("verify"):
        raise RelayError("Task lacks a locally approved independent acceptance check")
    # Lease exceeds maximum agent runtime + bounded verification and push buffer.
    lease_minutes=config["timeout_minutes"]+max(15,3*len(policy["verify"])+5)
    # Claim only this pending task; do not expire another manually active role.
    from datetime import timedelta
    from uuid import uuid4
    claimed=core.get_task(data,task["id"])
    now=core.utcnow()
    claimed.update(state="running",lease=uuid4().hex,lease_until=core.stamp(now+timedelta(minutes=lease_minutes)))
    core.record(data,claimed,"claimed",now,"automatic account-session relay")
    publish(root,data,base,f"atlas relay: claim {task['id']}")
    try:
        outcome,detail=execute_agent(config,claimed,policy,exe,env,state)
    except (RelayError,OSError,subprocess.SubprocessError):
        outcome,detail="blocked","Local runner failed after claim; inspect private state."
    root,data,base=sync(config)
    core.finish(data,claimed["id"],claimed["role"],claimed["lease"],core.utcnow(),
                detail,blocked=outcome!="done")
    publish(root,data,base,f"atlas relay: {outcome} {claimed['id']}")
    if outcome=="quota":
        retry_count+=1
        if retry_count>=3:
            return "blocked"
        pending={"task":claimed["id"],"attempts":retry_count,"until":time.time()+max(3600,config.get("quota_retry_seconds",21600))}
        temp=cooldown.with_suffix(".tmp")
        temp.write_text(json.dumps(pending),encoding="utf-8")
        os.replace(temp,cooldown)
    elif outcome=="done" and cooldown.exists():
        cooldown.unlink()
    return outcome


def load_config(path):
    c=json.loads(Path(path).read_text(encoding="utf-8"))
    if not 1<=c["timeout_minutes"]<=60 or not 30<=c["poll_seconds"]<=3600:
        raise RelayError("Invalid timeout or polling interval")
    if not c.get("account_overages_disabled"):
        raise RelayError("Verify account overages are disabled before launching agents")
    return c


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config",required=True)
    p.add_argument("command",choices=["doctor","plan","run"])
    p.add_argument("--watch",action="store_true")
    p.add_argument("--max-jobs",type=int,default=4)
    p.add_argument("--max-idle-polls",type=int,default=12)
    args=p.parse_args()
    try:
        config=load_config(args.config)
        state=Path(config["state_dir"]).expanduser().resolve()
        queue=Path(config["queue_clone"]).resolve()
        if state==queue or queue in state.parents:
            raise RelayError("Private state must be outside queue clone")
        for worker in config["workers"].values():
            workspace=Path(worker["workspace"]).resolve()
            if state==workspace or workspace in state.parents:
                raise RelayError("Private state must be outside worker workspaces")
        if args.command=="doctor":
            for role in ROLES:
                if config["workers"].get(role,{}).get("enabled"):
                    check_session(role,account_env(),config["workers"][role].get("executable"))
                    print(f"{role}: account session verified")
            return
        if args.command=="plan":
            _,data,_=sync(config)
            next_task=candidate(data,config)
            print(next_task[0]["id"] if next_task else "No approved ready task")
            return
        if not 1<=args.max_idle_polls<=120:
            raise RelayError("max-idle-polls must be 1..120")
        if not 1<=args.max_jobs<=20:
            raise RelayError("max-jobs must be 1..20")
        state.mkdir(parents=True,exist_ok=True)
        lock=state/"relay.lock"
        try:
            lock.mkdir()
        except FileExistsError:
            raise RelayError("Relay already running or interrupted; inspect lock")
        try:
            completed=idle=0
            while completed<args.max_jobs and idle<args.max_idle_polls:
                if (state/"PAUSE").exists():
                    print("Paused");break
                result=tick(config,state)
                print(result,flush=True)
                if result=="blocked":
                    (state/"PAUSE").touch()
                    break
                if result in {"quota","cooldown"}:
                    break
                if not args.watch:
                    break
                if result=="idle":
                    idle+=1
                    time.sleep(config["poll_seconds"])
                else:
                    completed+=1
                    idle=0
        finally:
            lock.rmdir()
    except (RelayError,core.QueueError,ValueError,OSError,subprocess.SubprocessError) as exc:
        print(f"Relay stopped: {exc}",file=sys.stderr)
        sys.exit(1)


if __name__=="__main__":
    main()
