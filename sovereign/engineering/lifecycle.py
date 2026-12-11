"""Candidate preparation only; never imports or activates generated code."""
import json
from uuid import uuid4
from sovereign.engineering.engine import EngineeringEngine
from sovereign.engineering.verification import BehavioralVerifier
from sovereign.engineering.repair import RepairEngine

class CapabilityLifecycle:
    def __init__(self, engineer=None, verifier=None):
        self.engineer = engineer or EngineeringEngine()
        self.verifier = verifier or BehavioralVerifier()

    def prepare(self, requirements, cases, *, authorize, should_stop=lambda: False):
        if not isinstance(requirements, str) or not requirements.strip() or len(requirements)>2000:
            raise ValueError("Invalid requirements")
        if not isinstance(cases,list) or not 1<=len(cases)<=20:
            raise ValueError("Invalid cases")
        frozen=json.dumps(cases,allow_nan=False)
        if len(frozen)>12000: raise ValueError("Cases too large")
        for case in json.loads(frozen):
            if set(case)!={"name","function","arguments","expected"} or not isinstance(case["function"],str) or not case["function"].isidentifier() or not isinstance(case["arguments"],list):
                raise ValueError("Invalid case")
            expected=case["expected"]
            if not isinstance(expected,dict) or expected.get("kind") not in ("return","exception") or (expected["kind"]=="return" and "value" not in expected) or (expected["kind"]=="exception" and not isinstance(expected.get("types"),list)):
                raise ValueError("Invalid expectation")
        result={"status":"incomplete","activated":False,"security_verified":False}
        if should_stop() or authorize(["Generate and sandbox-test a candidate; up to two repairs; no activation",requirements]) is not True or should_stop():
            result["status"]="denied"; return result
        name="capability_"+uuid4().hex+".py"
        try:
            artifact=self.engineer.create(requirements,name)
            if should_stop(): result["status"]="cancelled"; return result
            if artifact["file_verified"] is not True: return result
            report=self.verifier.verify(name,json.loads(frozen))
            if report["sha256"]!=artifact["sha256"]: return result
            if should_stop(): result["status"]="cancelled"; return result
            digest=artifact["sha256"]
            if report["all_tests_passed"] is not True:
                repair=RepairEngine(self.engineer,self.verifier).repair(name,requirements,json.loads(frozen))
                if should_stop(): result["status"]="cancelled"; return result
                if repair["status"]!="candidate_tests_passed": return result
                name=repair["candidate"]; digest=repair["candidate_sha256"]
                report=self.verifier.verify(name,json.loads(frozen))
            if should_stop(): result["status"]="cancelled"; return result
            if report["all_tests_passed"] is True and report["sha256"]==digest and self.verifier.inspect(name)["sha256"]==digest:
                result.update(status="candidate_ready_for_review",candidate=name,sha256=digest,passed=report["passed"],total=report["total"])
            return result
        except Exception as error:
            result["error_type"]=type(error).__name__; return result
