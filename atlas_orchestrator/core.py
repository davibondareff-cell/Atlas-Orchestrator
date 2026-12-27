"""Queue transitions. All mutations are explicit and validated."""
import json
import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

ROLES = {"gpt", "antigravity"}
STATES = {"pending", "running", "done", "blocked"}


class QueueError(ValueError):
    pass


def utcnow():
    return datetime.now(timezone.utc)


def stamp(now):
    return now.isoformat(timespec="seconds")


def parse_stamp(value):
    return datetime.fromisoformat(value)


def load(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise QueueError(f"Cannot read queue: {exc}") from exc
    validate(data)
    return data


def validate(data):
    if not isinstance(data, dict) or data.get("schema") != 1:
        raise QueueError("Unsupported queue schema")
    if not isinstance(data.get("tasks"), list):
        raise QueueError("Queue tasks must be a list")
    ids = set()
    for t in data["tasks"]:
        if not isinstance(t, dict):
            raise QueueError("Invalid task record")
        if not isinstance(t.get("id"), str) or not t["id"] or t["id"] in ids:
            raise QueueError("Task IDs must be unique, nonempty strings")
        ids.add(t["id"])
        if t.get("role") not in ROLES or t.get("state") not in STATES:
            raise QueueError(f"Invalid role/state: {t['id']}")
        if not isinstance(t.get("title"), str) or not t["title"].strip():
            raise QueueError(f"Missing task title: {t['id']}")
        if not isinstance(t.get("depends_on"), list):
            raise QueueError(f"Missing dependencies: {t['id']}")
        if t["state"] == "running":
            try:
                if not isinstance(t.get("lease"), str) or not t["lease"]:
                    raise ValueError("empty lease")
                if parse_stamp(t["lease_until"]).tzinfo is None:
                    raise ValueError("naive time")
            except (ValueError, TypeError, KeyError) as exc:
                raise QueueError(f"Invalid lease: {t['id']}") from exc
        if t["state"] == "done" and not t.get("evidence"):
            raise QueueError(f"Done task requires evidence: {t['id']}")
        if t["state"] == "blocked" and not t.get("reason"):
            raise QueueError(f"Blocked task requires reason: {t['id']}")
    for t in data["tasks"]:
        if any(not isinstance(d, str) or d not in ids for d in t["depends_on"]):
            raise QueueError(f"Unknown dependency: {t['id']}")
    by_id = {t["id"]: t for t in data["tasks"]}
    def visit(task_id, chain, visited):
        if task_id in chain:
            raise QueueError(f"Dependency cycle: {task_id}")
        if task_id in visited:
            return
        for d in by_id[task_id]["depends_on"]:
            visit(d, chain | {task_id}, visited)
        visited.add(task_id)
    visited = set()
    for task_id in ids:
        visit(task_id, set(), visited)
    for t in data["tasks"]:
        if t["state"] in {"running", "done"} and any(
            by_id[d]["state"] != "done" for d in t["depends_on"]
        ):
            raise QueueError(f"Unfinished dependency: {t['id']}")
    if not isinstance(data.get("events"), list):
        raise QueueError("Missing audit events")


def save(path, data):
    validate(data)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".atlas-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def get_task(data, task_id):
    for task in data["tasks"]:
        if task["id"] == task_id:
            return task
    raise QueueError(f"Task not found: {task_id}")


def record(data, task, action, now, detail=""):
    data["events"].append({
        "time": stamp(now), "task": task["id"], "role": task["role"],
        "action": action, "detail": detail
    })


def ready(data, role):
    done = {t["id"] for t in data["tasks"] if t["state"] == "done"}
    return [t for t in data["tasks"] if t["role"] == role
            and t["state"] == "pending" and set(t["depends_on"]) <= done]


def expire(data, now):
    for t in data["tasks"]:
        if t["state"] == "running" and parse_stamp(t["lease_until"]) <= now:
            t["state"] = "pending"
            t.pop("lease", None)
            t.pop("lease_until", None)
            record(data, t, "lease_expired", now)


def claim(data, role, now, task_id=None, minutes=60):
    if role not in ROLES or not 1 <= minutes <= 1440:
        raise QueueError("Invalid role or lease duration")
    expire(data, now)
    tasks = ready(data, role)
    if task_id:
        tasks = [t for t in tasks if t["id"] == task_id]
    if not tasks:
        raise QueueError(f"No ready task for {role}")
    task = tasks[0]
    task["state"] = "running"
    task["lease"] = uuid4().hex
    task["lease_until"] = stamp(now + timedelta(minutes=minutes))
    record(data, task, "claimed", now)
    return task


def verify_lease(task, role, lease, now):
    if task["role"] != role or task["state"] != "running":
        raise QueueError("Task is not running for this role")
    if task.get("lease") != lease or parse_stamp(task["lease_until"]) <= now:
        raise QueueError("Lease invalid or expired; do not continue the task")


def heartbeat(data, task_id, role, lease, now, minutes=60):
    if not 1 <= minutes <= 1440:
        raise QueueError("Invalid lease duration")
    t = get_task(data, task_id)
    verify_lease(t, role, lease, now)
    t["lease_until"] = stamp(now + timedelta(minutes=minutes))
    record(data, t, "heartbeat", now)
    return t


def finish(data, task_id, role, lease, now, detail, blocked=False):
    if not detail.strip():
        raise QueueError("Evidence or blocking reason is required")
    t = get_task(data, task_id)
    verify_lease(t, role, lease, now)
    t["state"] = "blocked" if blocked else "done"
    t["reason" if blocked else "evidence"] = detail
    t.pop("lease", None)
    t.pop("lease_until", None)
    record(data, t, t["state"], now, detail)
    return t


def retry(data, task_id, role, now, reason):
    t = get_task(data, task_id)
    if t["role"] != role or t["state"] != "blocked" or not reason.strip():
        raise QueueError("Retry requires a blocked task, its assigned role, and a reason")
    t["state"] = "pending"
    t.pop("reason", None)
    record(data, t, "retry", now, reason)
    return t


def submit(data, task_id, role, title, dependencies, acceptance, now):
    t = {"id": task_id, "role": role, "title": title, "state": "pending",
         "depends_on": dependencies, "acceptance": acceptance}
    data["tasks"].append(t)
    try:
        validate(data)
    except QueueError:
        data["tasks"].pop()
        raise
    record(data, t, "submitted", now)
    return t
