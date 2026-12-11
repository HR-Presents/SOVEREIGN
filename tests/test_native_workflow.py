import unittest
from sovereign.desktop.native_workflow import route_desktop, execute_desktop, COMMANDS

class Turn:
    reason = None
    def stop_reason(self): return self.reason
    def state(self, *args, **kwargs): pass
    def emit(self, *args, **kwargs): pass

class NativeWorkflowTests(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(route_desktop("Create a new Notepad tab."), "create a new notepad tab")
        self.assertEqual(route_desktop("desktop: open notepad"), "open notepad")
    def test_preserve_old(self):
        self.assertIsNone(route_desktop("open notepad"))
        self.assertIsNone(route_desktop("maximize notepad"))
    def test_no_fuzzy(self):
        self.assertIsNone(route_desktop("do not create a new notepad tab"))
    def test_denial(self):
        self.assertEqual(execute_desktop(Turn(), "x", "open notepad", lambda *a: False, lambda: self.fail("launched"))["status"], "denied")
    def test_cancel(self):
        t=Turn(); t.reason="cancelled"
        self.assertEqual(execute_desktop(t,"x","open notepad",lambda *a:self.fail("asked"))["status"],"cancelled")
    def test_cancel_after_approval(self):
        t=Turn()
        def allow(*a): t.reason="cancelled"; return True
        self.assertEqual(execute_desktop(t,"x","open notepad",allow,lambda:self.fail("launched"))["status"],"cancelled")
    def test_success(self):
        class Engine:
            def run(self, command, *, authorize, should_stop):
                assert authorize(COMMANDS[command])
                assert not authorize((("paint","launch"),))
                return {"task_id":"test", "status":"completed", "steps":[{"operation":"ensure_open","verified":True}]}
        self.assertEqual(execute_desktop(Turn(),"x","open notepad",lambda *a:True,Engine)["status"],"completed")
    def test_missing_evidence(self):
        class Engine:
            def run(self,*a,**k): return {"task_id":"test","status":"completed","steps":[]}
        self.assertEqual(execute_desktop(Turn(),"x","open notepad",lambda *a:True,Engine)["status"],"outcome_unknown")
