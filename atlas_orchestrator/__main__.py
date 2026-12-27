"""Usage: python -m atlas_orchestrator help."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from . import core


def git(*args):
    try:
        return subprocess.run(["git", *args], check=True, text=True,
                              capture_output=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise core.QueueError(f"Git command failed: {args[0]}: {getattr(exc, 'stderr', '') or exc}") from exc


def prepare_publish(path):
    if path != Path("queue.json"):
        raise core.QueueError("--publish only supports the repository-root queue.json")
    if Path(git("rev-parse", "--show-toplevel")).resolve() != Path.cwd().resolve():
        raise core.QueueError("Run --publish at the root of a dedicated clone")
    if git("status", "--porcelain"):
        raise core.QueueError("Dedicated queue clone must be clean; no files were changed")
    if git("branch", "--show-current") != "main":
        raise core.QueueError("Use the main branch in your dedicated queue clone")
    git("pull", "--ff-only", "origin", "main")
    return git("rev-parse", "HEAD")


def publish(message, base):
    if git("rev-parse", "HEAD") != base:
        raise core.QueueError("HEAD changed; queue edit retained locally for inspection")
    git("add", "--", "queue.json")
    git("commit", "-m", message)
    try:
        git("push", "origin", "HEAD:main")
    except core.QueueError as exc:
        raise core.QueueError(
            "Push rejected or unavailable. Local commit retained. Do not execute "
            "a claimed task until the server accepts its claim; use a fresh clone "
            "or manually reconcile the queue without overwriting others' updates."
        ) from exc


def parser():
    p = argparse.ArgumentParser(description="Atlas dependency-aware shared work queue")
    p.add_argument("--queue", default="queue.json")
    p.add_argument("--publish", action="store_true",
                   help="Pull, update and push queue.json using Git; clean dedicated clone required")
    sub = p.add_subparsers(dest="command", required=True)
    status = sub.add_parser("status")
    status.add_argument("--json", action="store_true")
    for name in ("next", "claim", "heartbeat", "complete", "block", "retry", "submit"):
        c = sub.add_parser(name)
        c.add_argument("--role", choices=sorted(core.ROLES), required=True)
        if name in {"heartbeat", "complete", "block", "retry", "submit"}:
            c.add_argument("--task", required=True)
        if name == "claim":
            c.add_argument("--task")
        if name in {"claim", "heartbeat"}:
            c.add_argument("--minutes", type=int, default=60)
        if name in {"heartbeat", "complete", "block"}:
            c.add_argument("--lease", required=True)
        if name in {"complete", "block", "retry"}:
            c.add_argument("--detail", required=True)
        if name == "submit":
            c.add_argument("--title", required=True)
            c.add_argument("--depends", nargs="*", default=[])
            c.add_argument("--acceptance", required=True)
    sub.add_parser("validate")
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    path = Path(args.queue)
    write = args.command in {"claim", "heartbeat", "complete", "block", "retry", "submit"}
    try:
        if args.publish and not write:
            raise core.QueueError("--publish is only for mutation commands")
        base = prepare_publish(path) if args.publish else None
        data = core.load(path)
        now = core.utcnow()
        cmd = args.command
        if cmd == "validate":
            print("Queue valid.")
            return 0
        if cmd == "status":
            if args.json:
                print(json.dumps(data, indent=2, ensure_ascii=False))
            else:
                for t in data["tasks"]:
                    print(f"{t['state']:8} {t['role']:12} {t['id']:10} {t['title']}")
            return 0
        if cmd == "next":
            core.expire(data, now)
            print(json.dumps(core.ready(data, args.role), indent=2, ensure_ascii=False))
            return 0
        if cmd == "claim":
            result = core.claim(data, args.role, now, args.task, args.minutes)
        elif cmd == "heartbeat":
            result = core.heartbeat(data, args.task, args.role, args.lease, now, args.minutes)
        elif cmd in {"complete", "block"}:
            result = core.finish(data, args.task, args.role, args.lease, now,
                                 args.detail, blocked=cmd == "block")
        elif cmd == "retry":
            result = core.retry(data, args.task, args.role, now, args.detail)
        else:
            result = core.submit(data, args.task, args.role, args.title, args.depends,
                                 args.acceptance, now)
        core.save(path, data)
        if args.publish:
            publish(f"atlas: {cmd} {result['id']}", base)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except core.QueueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
