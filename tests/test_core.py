import copy
import json
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from atlas_orchestrator import core


def sample():
    return {"schema": 1, "tasks": [
        {"id": "A", "title": "Research", "role": "gpt", "state": "pending", "depends_on": []},
        {"id": "B", "title": "Implement", "role": "antigravity", "state": "pending",
         "depends_on": ["A"]}
    ], "events": []}


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.q = sample()
        self.now = core.utcnow()

    def test_dependency_handoff(self):
        self.assertEqual(core.ready(self.q, "antigravity"), [])
        a = core.claim(self.q, "gpt", self.now)
        with self.assertRaises(core.QueueError):
            core.claim(self.q, "gpt", self.now)
        core.finish(self.q, "A", "gpt", a["lease"], self.now, "test passed")
        self.assertEqual(core.ready(self.q, "antigravity")[0]["id"], "B")
        core.validate(self.q)

    def test_wrong_token_and_role(self):
        a = core.claim(self.q, "gpt", self.now)
        with self.assertRaises(core.QueueError):
            core.finish(self.q, "A", "antigravity", a["lease"], self.now, "x")
        with self.assertRaises(core.QueueError):
            core.finish(self.q, "A", "gpt", "fake", self.now, "x")

    def test_expired_claim(self):
        a = core.claim(self.q, "gpt", self.now, minutes=1)
        old = a["lease"]
        later = self.now + timedelta(minutes=2)
        with self.assertRaises(core.QueueError):
            core.finish(self.q, "A", "gpt", old, later, "x")
        new = core.claim(self.q, "gpt", later)
        self.assertNotEqual(new["lease"], old)
        self.assertEqual(new["state"], "running")

    def test_heartbeat_and_block_retry(self):
        a = core.claim(self.q, "gpt", self.now, minutes=1)
        token = a["lease"]
        core.heartbeat(self.q, "A", "gpt", token, self.now, minutes=10)
        core.finish(self.q, "A", "gpt", token, self.now + timedelta(minutes=2),
                    "missing authorization", blocked=True)
        self.assertFalse(core.ready(self.q, "antigravity"))
        core.retry(self.q, "A", "gpt", self.now, "authorization granted")
        self.assertEqual(core.ready(self.q, "gpt")[0]["id"], "A")

    def test_cycle_rejected(self):
        self.q["tasks"][0]["depends_on"] = ["B"]
        with self.assertRaises(core.QueueError):
            core.validate(self.q)

    def test_submit_rejects_duplicate(self):
        with self.assertRaises(core.QueueError):
            core.submit(self.q, "A", "gpt", "duplicate", [], "x", self.now)
        self.assertEqual(len(self.q["tasks"]), 2)

    def test_atomic_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "queue.json"
            core.save(path, self.q)
            self.assertEqual(core.load(path), self.q)
            self.assertEqual(list(Path(temp).iterdir()), [path])

    def test_evidence_required(self):
        a = core.claim(self.q, "gpt", self.now)
        with self.assertRaises(core.QueueError):
            core.finish(self.q, "A", "gpt", a["lease"], self.now, " ")


if __name__ == "__main__":
    unittest.main()
