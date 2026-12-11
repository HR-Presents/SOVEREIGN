import unittest
from unittest.mock import Mock
from sovereign.engineering.lifecycle import CapabilityLifecycle
class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.e=Mock(); self.v=Mock(); self.l=CapabilityLifecycle(self.e,self.v)
        self.c=[dict(name="one",function="f",arguments=[],expected=dict(kind="return",value=1))]
        self.e.create.return_value=dict(file_verified=True,sha256="abc")
        self.v.verify.return_value=dict(sha256="abc",all_tests_passed=True,passed=1,total=1)
        self.v.inspect.return_value=dict(sha256="abc")
    def run_case(self,allow=True,stop=lambda:False):
        return self.l.prepare("Return one",self.c,authorize=lambda _:allow,should_stop=stop)
    def test_ready(self):
        r=self.run_case(); self.assertEqual(r["status"],"candidate_ready_for_review"); self.assertFalse(r["activated"]); self.assertFalse(r["security_verified"])
    def test_denied(self):
        self.assertEqual(self.run_case(False)["status"],"denied"); self.e.create.assert_not_called()
    def test_cancel(self):
        self.assertEqual(self.run_case(stop=lambda:True)["status"],"denied"); self.e.create.assert_not_called()
    def test_hash(self):
        self.v.inspect.return_value=dict(sha256="changed"); self.assertEqual(self.run_case()["status"],"incomplete")
    def test_invalid(self):
        self.c=[]
        with self.assertRaises(ValueError): self.run_case()
    def test_failure(self):
        self.e.create.side_effect=RuntimeError(); self.assertEqual(self.run_case()["status"],"incomplete")
