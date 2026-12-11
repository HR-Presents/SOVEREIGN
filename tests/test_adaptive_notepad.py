import unittest
from types import SimpleNamespace as N
from unittest.mock import patch
from sovereign.desktop.adaptive_notepad import AdaptiveNotepadWorkflow, PLAN

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.target=N(handle=1,pid=2,maximized=True,minimized=False)
        self.calls=[]
        self.controller=N(resolve=lambda a:self.target,same_identity=lambda a,b:a is b,desktop=N(inspect=lambda h:self.target))
        self.launcher=N(launch=lambda a:self.calls.append("launch"))
        self.interaction=N(target=self.target,observe=lambda:N(token="t"),create_tab=self.create)
        self.engine=AdaptiveNotepadWorkflow(self.controller,self.launcher,self.interaction)
    def create(self,token,**kw):
        self.calls.append("create")
        assert kw["authorize"]("notepad","create_tab")
        return dict(status="completed",action_verified=True)
    def run_task(self,**kw):
        with patch.dict("sys.modules", {"win32gui":N(),"win32con":N()}):
            return self.engine.run(kw.pop("instruction", "create a new notepad tab and maximize notepad"), authorize=kw.pop("authorize",lambda p:p==PLAN),**kw)
    def test_success(self): self.assertEqual(self.run_task()["status"],"completed")
    def test_denied(self):
        self.assertEqual(self.run_task(authorize=lambda p:False)["status"],"denied"); self.assertEqual(self.calls,[])
    def test_cancel(self): self.assertEqual(self.run_task(should_stop=lambda:True)["status"],"cancelled")
    def test_unknown(self):
        self.interaction.create_tab=lambda *a,**k:dict(status="outcome_unknown")
        self.assertEqual(self.run_task()["status"],"outcome_unknown")
    def test_changed(self):
        self.interaction.target=N()
        self.assertEqual(self.run_task()["status"],"identity_changed"); self.assertEqual(self.calls,[])
    def test_ambiguous(self):
        def fail(a): raise RuntimeError("Multiple matching windows")
        self.controller.resolve=fail
        self.assertEqual(self.run_task()["status"],"failed"); self.assertEqual(self.calls,[])
    def test_launch(self):
        def missing(a): raise RuntimeError("No matching application window found.")
        self.controller.resolve=missing
        def launch(a):
            self.controller.resolve=lambda a:self.target
            return dict(window_verified=True,window_handle=1,window_pid=2)
        self.launcher.launch=launch
        self.assertEqual(self.run_task()["status"],"completed")
    def test_launch_unknown(self):
        def missing(a): raise RuntimeError("No matching application window found.")
        self.controller.resolve=missing
        self.launcher.launch=lambda a:dict(window_verified=False)
        self.assertEqual(self.run_task()["status"],"outcome_unknown"); self.assertEqual(self.calls,[])
    def test_open_only(self):
        r=self.run_task(instruction="open notepad",authorize=lambda p:p==PLAN[:1])
        self.assertEqual(r["status"],"completed"); self.assertEqual(self.calls,[])
    def test_max_only(self):
        r=self.run_task(instruction="maximize notepad",authorize=lambda p:p==(PLAN[0],PLAN[2]))
        self.assertEqual(r["status"],"completed"); self.assertEqual(self.calls,[]); self.assertTrue(r["steps"][-1]["skipped"])
    def test_tab_only(self):
        r=self.run_task(instruction="create a new notepad tab",authorize=lambda p:p==PLAN[:2])
        self.assertEqual(r["status"],"completed"); self.assertEqual(self.calls,["create"]); self.assertEqual(len(r["steps"]),2)
    def test_unsupported(self):
        self.assertEqual(self.run_task(instruction="delete files")["status"],"unsupported"); self.assertEqual(self.calls,[])
