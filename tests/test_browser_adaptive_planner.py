
import unittest
from sovereign.browser.local_planner import (
    direct_plan, canonicalize, validate
)

class AdaptivePlannerTests(unittest.TestCase):

    def setUp(self):
        self.elements = [
            {"operation":"fill","label":"Search topic"},
            {"operation":"check","label":"Enable preview"},
            {"operation":"select","label":"Display mode",
             "options":[{"value":"advanced","disabled":False}]}
        ]

    def test_complete_workflow(self):
        objective = (
            "Enter Python automation into Search topic, "
            "check Enable preview, select advanced in Display mode, "
            "and scroll down 600 pixels."
        )
        plan = direct_plan(objective,self.elements)
        self.assertEqual(len(validate(plan,self.elements,objective)),4)

    def test_unknown_instruction(self):
        self.assertIsNone(direct_plan("Do something",self.elements))

    def test_unknown_target(self):
        self.assertIsNone(direct_plan("Enter text into Unknown",self.elements))

    def test_ambiguous_target(self):
        self.assertIsNone(direct_plan(
            "check Enable preview",self.elements*2
        ))

    def test_uncheck(self):
        plan = direct_plan("uncheck Enable preview",self.elements)
        self.assertIs(plan["steps"][0]["value"],False)

    def test_scroll_up(self):
        plan = direct_plan("scroll up 500 pixels",self.elements)
        self.assertEqual(plan["steps"][0]["value"],-500)

    def test_scroll_limit(self):
        objective = "scroll down 2000 pixels"
        with self.assertRaises(ValueError):
            validate(direct_plan(objective,self.elements),
                     self.elements,objective)

    def test_canonical_scroll(self):
        plan = {"steps":[{"operation":"scroll",
                          "label":"Scroll down","value":600}]}
        fixed = canonicalize(plan)
        self.assertEqual(fixed["steps"][0]["label"],"")
        self.assertEqual(plan["steps"][0]["label"],"Scroll down")

    def test_conflicting_direction(self):
        plan = {"steps":[{"operation":"scroll",
                          "label":"Scroll up","value":600}]}
        with self.assertRaises(ValueError):
            validate(canonicalize(plan),self.elements,"scroll up")

    def test_unknown_scroll_label(self):
        plan = {"steps":[{"operation":"scroll",
                          "label":"Unknown","value":600}]}
        with self.assertRaises(ValueError):
            validate(canonicalize(plan),self.elements,"scroll down")
