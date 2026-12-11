import unittest
from sovereign.intelligence.natural_workflow import natural_plan
class Turn:
    def stop_reason(self): return None
class DirectWorkflowTests(unittest.TestCase):
    def test_acceptance(self):
        self.assertEqual(natural_plan("Task: Calculate 250 * 18 and write the result in Notepad.",Turn(),lambda *a,**k:self.fail()),["calculate 250 * 18","write previous result in notepad"])
    def test_other_expression(self):
        self.assertEqual(natural_plan("task: calculate (2+3)*4 and write result in notepad",Turn(),lambda *a,**k:self.fail())[0],"calculate (2+3)*4")
    def test_extra_action(self):
        self.assertEqual(natural_plan("task: calculate 2+2 and write result in notepad and delete files",Turn(),lambda *a,**k:{"steps":[]}),[])
