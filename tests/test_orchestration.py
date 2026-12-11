import unittest
from sovereign.intelligence.orchestration import plan, execute

class Turn:
    reason=None
    def stop_reason(self): return self.reason

class OrchestrationTests(unittest.TestCase):
    def test_plan(self):
        self.assertEqual(plan("workflow: calculate 2+2 then open notepad"),["calculate 2+2","desktop: open notepad"])
    def test_normal(self): self.assertIsNone(plan("open notepad"))
    def test_invalid(self): self.assertEqual(plan("workflow: open notepad then delete files"),[])
    def test_nested(self): self.assertEqual(plan("workflow: open notepad then workflow: calculate 2+2"),[])
    def test_denied(self):
        self.assertEqual(execute(Turn(),"x",["a","b"],lambda *a:False,lambda *a:self.fail())["status"],"denied")
    def test_failure(self):
        calls=[]
        def dispatch(s): calls.append(s); return {"status":"failed"}
        self.assertEqual(execute(Turn(),"x",["a","b"],lambda *a:True,dispatch)["status"],"incomplete")
        self.assertEqual(calls,["a"])
    def test_cancel(self):
        t=Turn()
        def allow(*a): t.reason="cancelled"; return True
        self.assertEqual(execute(t,"x",["a","b"],allow,lambda *a:self.fail())["status"],"cancelled")
    def test_success(self):
        r=execute(Turn(),"x",["a","b"],lambda *a:True,lambda s:{"status":"completed","value":s})
        self.assertEqual(len(r["steps"]),2)
        self.assertEqual(r["status"],"completed")
        self.assertFalse(r["objective_semantically_verified"])
