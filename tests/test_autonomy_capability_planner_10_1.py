import unittest
from sovereign.intelligence.capabilities import validate
from sovereign.intelligence.natural_workflow import natural_plan
from sovereign.intelligence.orchestration import execute
class Turn:
    def stop_reason(self): return None
class CapabilityTests(unittest.TestCase):
    def test_browser(self): self.assertEqual(validate(["browser: open https://python.org/","browser: read","browser: close"]),["browser: open https://python.org/","browser: read","browser: close"])
    def test_single(self): self.assertEqual(natural_plan("task: list extensions",Turn(),lambda *a,**k:{"steps":["engineering: list"]}),["engineering: list"])
    def test_tab(self): self.assertEqual(validate(["create a new notepad tab"]),["desktop: create a new notepad tab"])
    def test_limit(self): self.assertEqual(validate(["open notepad"]*9),[])
    def test_no_shell(self): self.assertEqual(validate(["engineering: run {}"]),[])
    def test_no_transfer(self): self.assertEqual(validate(["browser: read","write previous result in notepad"]),[])
    def test_credentials(self): self.assertEqual(validate(["browser: open https://user:pass@python.org/"]),[])
    def test_invented_host(self): self.assertEqual(natural_plan("task: open browser",Turn(),lambda *a,**k:{"steps":["browser: open https://python.org/"]}),[])
    def test_denial(self): self.assertEqual(execute(Turn(),"task",["engineering: list"],lambda *a:False,lambda *a:self.fail())["status"],"denied")
    def test_fail_stop(self):
        calls=[]
        def dispatch(s): calls.append(s); return {"status":"failed"}
        self.assertEqual(execute(Turn(),"task",["browser: read","browser: close"],lambda *a:True,dispatch)["status"],"incomplete")
        self.assertEqual(calls,["browser: read"])
