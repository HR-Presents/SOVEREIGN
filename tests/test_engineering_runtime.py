import unittest
from unittest.mock import Mock
from sovereign.engineering.runtime import route_engineering, run_engineering

class EngineeringRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.turn=Mock(); self.turn.stop_reason.return_value=None
        self.registry=Mock(); self.lifecycle=Mock()
        self.allow=Mock(return_value=True)
    def run_command(self, cmd):
        return run_engineering(self.turn,cmd,cmd,self.allow,lifecycle_factory=lambda:self.lifecycle,registry_factory=lambda:self.registry)
    def test_route(self):
        self.assertEqual(route_engineering('Engineering: list'),'list'); self.assertIsNone(route_engineering('list'))
    def test_build(self):
        self.lifecycle.prepare.return_value={'status':'candidate_ready_for_review'}
        self.registry.register.return_value=1; self.registry.activate.return_value=True
        self.assertEqual(self.run_command('build {"name":"demo","requirements":"add","cases":[]}')['status'],'completed')
    def test_failed_build(self):
        self.lifecycle.prepare.return_value={'status':'incomplete'}
        self.assertEqual(self.run_command('build {"name":"demo","requirements":"add","cases":[]}')['status'],'incomplete'); self.registry.register.assert_not_called()
    def test_denied_deactivation(self):
        self.allow.return_value=False
        self.assertEqual(self.run_command('deactivate {"name":"demo"}')['status'],'denied'); self.registry.deactivate.assert_not_called()
    def test_run(self):
        self.registry.execute.return_value={'status':'completed','stdout':'example'}
        self.assertFalse(self.run_command('run {"name":"demo","function":"add","arguments":[1,2]}')['functional_outcome_verified'])
    def test_cancel(self):
        self.turn.stop_reason.return_value='cancelled'
        self.assertEqual(self.run_command('list')['status'],'cancelled')
    def test_invalid(self):
        self.assertEqual(self.run_command('run {}')['status'],'unsupported')
    def test_rollback(self):
        self.registry.activate.return_value=True
        self.assertEqual(self.run_command('rollback {"name":"demo","version":1}')['status'],'completed')
