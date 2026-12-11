import unittest
from sovereign.intelligence.natural_workflow import natural_plan
class Turn:
    reason=None
    def stop_reason(self): return self.reason
class NaturalWorkflowTests(unittest.TestCase):
    def run_plan(self,steps,text="task: calculate two plus two and open notepad"):
        return natural_plan(text,Turn(),lambda *a,**k:{"steps":steps})
    def test_valid(self): self.assertEqual(self.run_plan(["calculate 2+2","open notepad"]),["calculate 2+2","desktop: open notepad"])
    def test_chat(self): self.assertIsNone(natural_plan("hello",Turn(),lambda *a,**k:self.fail()))
    def test_unsupported(self): self.assertEqual(self.run_plan(["open notepad","delete files"]),[])
    def test_injection(self): self.assertEqual(self.run_plan(["open notepad then maximize notepad","calculate 2+2"]),[])
    def test_invented_url(self): self.assertEqual(self.run_plan(["open notepad","Analyze https://example.com/ and answer: What?"]),[])
    def test_supplied_url(self): self.assertEqual(len(self.run_plan(["open notepad","Analyze https://example.com/ and answer: What?"],"task: open notepad and Analyze https://example.com/ and answer: What?")),2)
    def test_cancel(self):
        t=Turn(); t.reason="cancelled"
        self.assertEqual(natural_plan("task: test",t,lambda *a,**k:self.fail()),[])
    def test_bad_schema(self): self.assertEqual(natural_plan("task: test",Turn(),lambda *a,**k:{"steps":[1,2]}),[])
    def test_model_error(self):
        def fail(*a,**k): raise RuntimeError()
        self.assertEqual(natural_plan("task: test",Turn(),fail),[])
