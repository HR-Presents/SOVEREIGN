import unittest
from types import SimpleNamespace as N
from sovereign.desktop.notepad_interaction import NotepadInteraction

class Control:
    def __init__(self, kind, aid="", name="", pid=1):
        self.element_info=N(control_type=kind, automation_id=aid, name=name, process_id=pid)
    def is_visible(self): return True
    def is_enabled(self): return True

class Tests(unittest.TestCase):
    def setUp(self):
        self.now=0
        self.target=N(handle=1,pid=1,process_created=1)
        self.current=self.target
        self.controls=[Control("TabItem"),Control("Button","AddButton","Add New Tab")]
        self.calls=0
        def invoke():
            self.calls+=1
            self.controls.append(Control("TabItem"))
        self.controls[1].invoke=invoke
        c=N(resolve=lambda app:self.target, desktop=N(inspect=lambda h:self.current),same_identity=lambda a,b:a==b)
        d=N(window=lambda **kw:N(descendants=lambda:self.controls))
        self.engine=NotepadInteraction(c,d,lambda:self.now,lambda n:None)
    def run_action(self, s, **kw):
        return self.engine.create_tab(s.token,authorize=kw.pop("authorize",lambda *a:True),**kw)
    def test_success(self):
        self.assertTrue(self.run_action(self.engine.observe())["action_verified"])
        self.assertEqual(self.calls,1)
    def test_replay(self):
        s=self.engine.observe(); self.run_action(s)
        with self.assertRaises(PermissionError): self.run_action(s)
    def test_denied(self):
        with self.assertRaises(PermissionError): self.run_action(self.engine.observe(),authorize=lambda *a:False)
        self.assertEqual(self.calls,0)
    def test_expired(self):
        s=self.engine.observe(); self.now=16
        with self.assertRaises(PermissionError): self.run_action(s)
    def test_cancelled(self):
        with self.assertRaises(PermissionError): self.run_action(self.engine.observe(),should_stop=lambda:True)
    def test_identity(self):
        s=self.engine.observe(); self.current=None
        with self.assertRaises(RuntimeError): self.run_action(s)
    def test_changed_tabs(self):
        s=self.engine.observe(); self.controls.append(Control("TabItem"))
        with self.assertRaises(RuntimeError): self.run_action(s)
    def test_ambiguous(self):
        self.controls.append(Control("Button","AddButton","Add New Tab"))
        with self.assertRaises(RuntimeError): self.engine.observe()
    def test_wrong_pid(self):
        self.controls[1].element_info.process_id=2
        with self.assertRaises(RuntimeError): self.engine.observe()
    def test_unknown_outcome(self):
        self.controls[1].invoke=lambda:None
        self.assertEqual(self.run_action(self.engine.observe())["status"],"outcome_unknown")
