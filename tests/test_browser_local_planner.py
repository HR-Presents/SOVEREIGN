import unittest
from sovereign.browser.local_planner import validate
class LocalPlannerTests(unittest.TestCase):
    def setUp(self):
        self.elements=[{"operation":"fill","label":"Topic","options":[]},{"operation":"select","label":"Mode","options":[{"value":"basic","disabled":False}]}]
    def plan(self,op,label,value): return {"steps":[{"operation":op,"label":label,"value":value}]}
    def test_valid(self): self.assertEqual(validate(self.plan("fill","Topic","Python"),self.elements,"Enter Python")[0]["value"],"Python")
    def test_invented_text(self):
        with self.assertRaises(PermissionError): validate(self.plan("fill","Topic","secret"),self.elements,"Enter Python")
    def test_unknown_target(self):
        with self.assertRaises(PermissionError): validate(self.plan("fill","Other","Python"),self.elements,"Enter Python")
    def test_ambiguous(self):
        with self.assertRaises(PermissionError): validate(self.plan("fill","Topic","Python"),self.elements*2,"Enter Python")
    def test_option(self):
        with self.assertRaises(PermissionError): validate(self.plan("select","Mode","other"),self.elements,"Select other")
    def test_scroll(self):
        with self.assertRaises(ValueError): validate(self.plan("scroll","",True),self.elements,"Scroll")
    def test_empty(self):
        with self.assertRaises(ValueError): validate({"steps":[]},self.elements,"Stop")
