import unittest
from unittest.mock import Mock,patch
from tempfile import TemporaryDirectory
from pathlib import Path
import hashlib
from sovereign.engineering.extensions import ExtensionRegistry
class ExtensionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        p=patch("sovereign.engineering.extensions.EngineeringEngine.workspace",return_value=Path(self.tmp.name)); p.start(); self.addCleanup(p.stop)
        self.v=Mock(); self.r=ExtensionRegistry(self.v); self.allow=lambda _:True
        s="def f(): return 1\n"; d=hashlib.sha256(s.encode()).hexdigest()
        self.v.inspect.return_value=dict(source=s,sha256=d)
        self.v.verify.return_value=dict(all_tests_passed=True,sha256=d)
        self.c=dict(status="candidate_ready_for_review",candidate="a.py",sha256=d)
    def register(self): return self.r.register("demo",self.c,[],authorize=self.allow)
    def test_versions(self): self.assertEqual((self.register(),self.register()),(1,2))
    def test_inactive(self):
        self.register()
        with self.assertRaises(PermissionError): self.r.execute("demo","f",[],authorize=self.allow)
    def test_activation_denied(self): self.register(); self.assertFalse(self.r.activate("demo",1,authorize=lambda _:False))
    def test_execution(self):
        self.register(); self.r.activate("demo",1,authorize=self.allow); self.r.execute("demo","f",[],authorize=self.allow); self.v.broker.execute.assert_called_once()
    def test_rollback(self):
        self.register(); self.register(); self.r.activate("demo",2,authorize=self.allow); self.r.activate("demo",1,authorize=self.allow)
        with self.r.connect() as db: self.assertEqual(db.execute("SELECT version FROM active").fetchone(),(1,))
    def test_tampering(self):
        self.register()
        with self.r.connect() as db: db.execute("UPDATE versions SET source='bad'")
        with self.assertRaises(PermissionError): self.r.activate("demo",1,authorize=self.allow)
    def test_deactivate(self):
        self.register(); self.r.activate("demo",1,authorize=self.allow); self.r.deactivate("demo")
        with self.assertRaises(PermissionError): self.r.execute("demo","f",[],authorize=self.allow)
    def test_failed_retest(self):
        self.v.verify.return_value["all_tests_passed"]=False
        with self.assertRaises(ValueError): self.register()

    def test_connection_closed(self):
        import sqlite3
        with self.r.connect() as db:
            db.execute("SELECT 1")
        with self.assertRaises(sqlite3.ProgrammingError):
            db.execute("SELECT 1")
