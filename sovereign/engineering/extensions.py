"""Local extension registry. Generated code is never imported into the host."""
import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from sovereign.engineering.engine import EngineeringEngine
from sovereign.engineering.verification import BehavioralVerifier

class ExtensionRegistry:
    def __init__(self, verifier=None):
        self.verifier = verifier or BehavioralVerifier()
        self.path = EngineeringEngine.workspace() / "extensions.sqlite3"
        if self.path.is_symlink() or self.path.is_junction():
            raise PermissionError("Redirected registry")
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS versions (name TEXT, version INTEGER, source TEXT, digest TEXT, PRIMARY KEY(name,version))")
            db.execute("CREATE TABLE IF NOT EXISTS active (name TEXT PRIMARY KEY, version INTEGER)")

    @contextmanager
    def connect(self):
        if self.path.is_symlink() or self.path.is_junction():
            raise PermissionError("Redirected registry")
        db = sqlite3.connect(self.path)
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def name(value):
        if not isinstance(value,str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}",value):
            raise ValueError("Invalid extension name")
        return value

    @staticmethod
    def integrity(source,digest):
        if hashlib.sha256(source.encode()).hexdigest()!=digest:
            raise PermissionError("Source integrity mismatch")
        EngineeringEngine.inspect_code(source)

    def register(self,name,candidate,cases,*,authorize):
        name=self.name(name)
        if candidate.get("status")!="candidate_ready_for_review":
            raise ValueError("Candidate not ready")
        filename=candidate["candidate"]
        artifact=self.verifier.inspect(filename)
        source,digest=artifact["source"],artifact["sha256"]
        self.integrity(source,digest)
        if digest!=candidate["sha256"]: raise PermissionError("Candidate changed")
        if authorize(["Retest and register inactive extension",name,digest]) is not True:
            return None
        report=self.verifier.verify(filename,cases)
        if report["all_tests_passed"] is not True or report["sha256"]!=digest:
            raise ValueError("Candidate tests failed")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            version=db.execute("SELECT COALESCE(MAX(version),0)+1 FROM versions WHERE name=?",(name,)).fetchone()[0]
            db.execute("INSERT INTO versions VALUES (?,?,?,?)",(name,version,source,digest))
        return version

    def read(self,db,name,version):
        row=db.execute("SELECT source,digest FROM versions WHERE name=? AND version=?",(name,version)).fetchone()
        if row is None: raise ValueError("Unknown version")
        self.integrity(*row)
        return row

    def activate(self,name,version,*,authorize):
        name=self.name(name)
        if type(version) is not int or version<1: raise ValueError("Invalid version")
        with self.connect() as db:
            source,digest=self.read(db,name,version)
        if authorize(["Activate isolated extension",name,str(version),digest]) is not True: return False
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if self.read(db,name,version)!=(source,digest): raise PermissionError("Version changed")
            db.execute("INSERT OR REPLACE INTO active VALUES (?,?)",(name,version))
        return True

    def deactivate(self,name):
        with self.connect() as db:
            db.execute("DELETE FROM active WHERE name=?",(self.name(name),))

    def execute(self,name,function,arguments,*,authorize):
        name=self.name(name)
        if not isinstance(arguments,list) or len(json.dumps(arguments,allow_nan=False))>12000: raise ValueError("Invalid arguments")
        with self.connect() as db:
            row=db.execute("SELECT version FROM active WHERE name=?",(name,)).fetchone()
            if row is None: raise PermissionError("Inactive extension")
            version=row[0]; source,digest=self.read(db,name,version)
        program=BehavioralVerifier.build_program(source,function,arguments)
        if authorize(["Execute isolated extension",name,str(version),digest,function]) is not True: return {"status":"denied"}
        with self.connect() as db:
            if db.execute("SELECT version FROM active WHERE name=?",(name,)).fetchone()!=(version,) or self.read(db,name,version)!=(source,digest): raise PermissionError("Activation changed")
        return self.verifier.broker.execute(program)
