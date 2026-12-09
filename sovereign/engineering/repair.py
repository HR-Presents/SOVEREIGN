import hashlib
import json
import os
import uuid

from sovereign.engineering.engine import EngineeringEngine
from sovereign.engineering.verification import BehavioralVerifier


class RepairEngine:

    MAX_ATTEMPTS = 2

    def __init__(self, engineer=None, verifier=None):

        self.engineer = engineer or EngineeringEngine()
        self.verifier = verifier or BehavioralVerifier()

    @staticmethod
    def build_instruction(requirements, source, report):

        failures = [
            result
            for result in report["results"]
            if not result["passed"]
        ]

        return (
            "Repair this Python program. "
            "Preserve its public function names and signatures. "
            "Preserve existing correct behavior. "
            "Do not modify or bypass the test harness. "
            "Return complete corrected Python source.\n\n"
            "REQUIREMENTS:\n"
            + requirements
            + "\n\nSOURCE:\n"
            + source
            + "\n\nFAILED TEST EVIDENCE:\n"
            + json.dumps(failures, ensure_ascii=True)
        )

    def repair(self, filename, requirements, cases):

        if not isinstance(requirements, str):
            raise ValueError("Invalid requirements.")

        if not requirements.strip() or len(requirements) > 2000:
            raise ValueError("Invalid requirements length.")

        original = self.verifier.inspect(filename)

        baseline = self.verifier.verify(filename, cases)

        if baseline["sha256"] != original["sha256"]:
            raise RuntimeError("Source changed during verification.")

        print(
            f"[REPAIR] Baseline: "
            f"{baseline['passed']}/{baseline['total']}",
            flush=True
        )

        if baseline["all_tests_passed"]:

            return {
                "status": "already_passing",
                "original": filename,
                "baseline": baseline,
                "attempts": [],
                "original_modified": False
            }

        source = original["source"]
        report = baseline
        attempts = []

        for attempt in range(1, self.MAX_ATTEMPTS + 1):

            print(
                f"[REPAIR] Attempt {attempt}/"
                f"{self.MAX_ATTEMPTS}",
                flush=True
            )

            instruction = self.build_instruction(
                requirements,
                source,
                report
            )

            candidate_name = (
                filename[:-3][:45]
                + "_repair_"
                + uuid.uuid4().hex[:12]
                + ".py"
            )

            try:

                candidate = self.engineer.create(
                    instruction,
                    candidate_name
                )

                if not candidate["file_verified"]:
                    raise RuntimeError(
                        "Candidate integrity verification failed."
                    )

                candidate_artifact = self.verifier.inspect(
                    candidate_name
                )

                original_signatures = {
                    (item["name"], item["arguments"])
                    for item in original["signatures"]
                }

                candidate_signatures = {
                    (item["name"], item["arguments"])
                    for item in candidate_artifact["signatures"]
                }

                if not original_signatures.issubset(
                    candidate_signatures
                ):
                    raise RuntimeError(
                        "Original function interfaces changed."
                    )

                candidate_report = self.verifier.verify(
                    candidate_name,
                    cases
                )

                if (
                    candidate_report["sha256"]
                    != candidate["sha256"]
                ):
                    raise RuntimeError(
                        "Candidate changed during verification."
                    )

                attempts.append({
                    "attempt": attempt,
                    "candidate": candidate_name,
                    "report": candidate_report
                })

                print(
                    f"[REPAIR] Candidate: "
                    f"{candidate_report['passed']}/"
                    f"{candidate_report['total']}",
                    flush=True
                )

                current = self.verifier.inspect(filename)

                if current["sha256"] != original["sha256"]:
                    raise RuntimeError(
                        "Original source changed unexpectedly."
                    )

                if candidate_report["all_tests_passed"]:

                    return {
                        "status": "candidate_tests_passed",
                        "original": filename,
                        "original_sha256": original["sha256"],
                        "candidate": candidate_name,
                        "candidate_sha256": candidate["sha256"],
                        "baseline": baseline,
                        "attempts": attempts,
                        "original_modified": False,
                        "security_verified": False
                    }

                if candidate_report["passed"] >= report["passed"]:
                    source = candidate_artifact["source"]
                    report = candidate_report

            except Exception as error:

                attempts.append({
                    "attempt": attempt,
                    "candidate": candidate_name,
                    "error": str(error)
                })

                current = self.verifier.inspect(filename)

                if current["sha256"] != original["sha256"]:
                    raise RuntimeError(
                        "Original source integrity lost."
                    ) from error

        return {
            "status": "repair_exhausted",
            "original": filename,
            "baseline": baseline,
            "attempts": attempts,
            "original_modified": False,
            "security_verified": False
        }
