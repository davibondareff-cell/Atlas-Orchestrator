import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from atlas_orchestrator import core, relay

def example():
    return {"schema":1,"tasks":[{"id":"T-1","title":"Test first","acceptance":"Known test",
        "state":"pending","role":"gpt","depends_on":[]},
        {"id":"T-2","title":"Test second","acceptance":"Known test","state":"pending",
         "role":"antigravity","depends_on":["T-1"]}],"events":[]}

def git(path,*args):
    return subprocess.run(["git","-C",str(path),*args],check=True,capture_output=True,text=True).stdout.strip()

class RelayTests(unittest.TestCase):
    def test_scope_and_role(self):
        data=example()
        c={"workers":{"gpt":{"enabled":True},"antigravity":{"enabled":True}},
           "approved_tasks":{"T-1":{"fingerprint":relay.fingerprint(data["tasks"][0])}}}
        self.assertEqual(relay.candidate(data,c)[0]["id"],"T-1")
        data["tasks"][0]["acceptance"]="changed externally"
        self.assertIsNone(relay.candidate(data,c))
        data=example()
        core.claim(data,"gpt",core.utcnow())
        self.assertIsNone(relay.candidate(data,c))

    def test_auth_and_flags(self):
        with patch.dict(os.environ,{"OPENAI_API_KEY":"dummy","GEMINI_API_KEY":"dummy"}):
            e=relay.account_env()
            self.assertNotIn("OPENAI_API_KEY",e)
            self.assertNotIn("GEMINI_API_KEY",e)
        a=relay.agent_args("gpt","codex","sample",1)
        self.assertIn("workspace-write",a)
        self.assertNotIn("danger-full-access",a)
        a=relay.agent_args("antigravity","agy","sample",1)
        self.assertIn("auto",a)
        self.assertNotIn("--dangerously-skip-permissions",a)

    def test_result_validation(self):
        done=json.dumps({"status":"done","evidence":"test passed"})
        self.assertEqual(relay.parse_result("gpt",done,"",0),"done")
        self.assertEqual(relay.parse_result("antigravity",json.dumps({"status":"SUCCESS","response":done}),"",0),"done")
        self.assertEqual(relay.parse_result("antigravity",json.dumps({"status":"SUCCESS","response":done}),"permission denied",0),"blocked")
        self.assertEqual(relay.parse_result("gpt","","HTTP 429 quota",1),"quota")
        self.assertEqual(relay.parse_result("gpt","not a result","",0),"blocked")

    @unittest.skipUnless(relay.shutil.which("git"),"git unavailable")
    def test_real_git_relay_with_fake_agents(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);remote=root/"remote.git";clone=root/"queue";work=root/"work";state=root/"state"
            remote.mkdir();clone.mkdir();work.mkdir();state.mkdir()
            git(remote,"init","--bare","--initial-branch=main")
            git(clone,"init","--initial-branch=main")
            git(clone,"config","user.name","Atlas Test");git(clone,"config","user.email","test@example.invalid")
            core.save(clone/"queue.json",example());git(clone,"add","queue.json");git(clone,"commit","-m","seed")
            git(clone,"remote","add","origin",str(remote));git(clone,"push","-u","origin","main")
            c={"queue_clone":str(clone),"expected_origin":str(remote),
               "workers":{r:{"enabled":True,"workspace":str(work)} for r in relay.ROLES},
               "approved_tasks":{t["id"]:{"fingerprint":relay.fingerprint(t),"verify":[["test-command"]]} for t in example()["tasks"]},
               "timeout_minutes":1}
            seen=[]
            def fake(c,task,policy,exe,env,state):
                remote_data=json.loads(git(remote,"show","main:queue.json"))
                active=core.get_task(remote_data,task["id"])
                self.assertEqual(active["state"],"running")
                self.assertEqual(active["lease"],task["lease"])
                seen.append(task["role"])
                return "done","Simulated independently verified test"
            with patch.object(relay,"check_session",return_value="fake"),patch.object(relay,"execute_agent",side_effect=fake):
                self.assertEqual(relay.tick(c,state),"done")
                self.assertEqual(relay.tick(c,state),"done")
                self.assertEqual(relay.tick(c,state),"idle")
            self.assertEqual(seen,["gpt","antigravity"])
            self.assertTrue(all(t["state"]=="done" for t in json.loads(git(remote,"show","main:queue.json"))["tasks"]))
            # Reset the synthetic remote using an ordinary test commit and prove cooldown.
            core.save(clone/"queue.json",example());git(clone,"add","queue.json")
            git(clone,"commit","-m","quota scenario");git(clone,"push","origin","main")
            with patch.object(relay,"check_session",return_value="fake"),patch.object(relay,"execute_agent",return_value=("quota","Account quota or launch limit reached.")) as agent:
                self.assertEqual(relay.tick(c,state),"quota")
                self.assertEqual(relay.tick(c,state),"cooldown")
                self.assertEqual(agent.call_count,1)
                cooldown=state/"quota.json"
                data=json.loads(cooldown.read_text());data["until"]=0
                cooldown.write_text(json.dumps(data))
                self.assertEqual(relay.tick(c,state),"quota")
                self.assertEqual(agent.call_count,2)


if __name__=="__main__":
    unittest.main()
