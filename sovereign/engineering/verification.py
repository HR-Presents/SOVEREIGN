import ast
import hashlib
import json

from sovereign.engineering.engine import EngineeringEngine
from sovereign.engineering.sandbox import ExecutionBroker


class BehavioralVerifier:

    MAX_CASES = 20

    def __init__(self, broker=None):

        self.broker = broker or ExecutionBroker()

    def inspect(self, filename):

        filename = EngineeringEngine.validate_filename(filename)

        path = EngineeringEngine.workspace() / filename

        if path.is_symlink() or path.is_junction():
            raise PermissionError("Redirected source denied.")

        if not path.is_file():
            raise FileNotFoundError(filename)

        payload = path.read_bytes()

        if len(payload) > 60000:
            raise ValueError("Source exceeds limit.")

        source = payload.decode("utf-8")

        inspection = EngineeringEngine.inspect_code(source)

        tree = ast.parse(source)

        signatures = []

        for node in tree.body:

            if isinstance(node, ast.FunctionDef):

                signatures.append({
                    "name": node.name,
                    "arguments": ast.unparse(node.args)
                })

        return {
            "filename": filename,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "source": source,
            "signatures": signatures,
            "inspection": inspection
        }

    @staticmethod
    def build_program(source, function, arguments):

        if not isinstance(function, str):
            raise ValueError("Invalid function.")

        if not function.isidentifier():
            raise ValueError("Invalid function name.")

        if not isinstance(arguments, list):
            raise ValueError("Arguments must be a list.")

        serialized = json.dumps(
            arguments,
            allow_nan=False
        )

        program = f"""
import json

namespace = {{"__name__": "candidate"}}

exec(
    compile({source!r}, "candidate.py", "exec"),
    namespace
)

try:

    result = namespace[{function!r}](
        *json.loads({serialized!r})
    )

    response = {{
        "kind": "return",
        "value": result
    }}

except Exception as error:

    response = {{
        "kind": "exception",
        "type": type(error).__name__
    }}

print(
    "SOVEREIGN_RESULT:" +
    json.dumps(response, allow_nan=False)
)
"""

        return program

    @staticmethod
    def compare(actual, expected):

        if actual.get("kind") != expected.get("kind"):
            return False

        if expected["kind"] == "exception":

            return actual.get("type") in expected["types"]

        observed = actual.get("value")
        target = expected.get("value")

        if type(target) is bool:
            return type(observed) is bool and observed == target

        if type(target) in (int, float):

            if type(observed) not in (int, float):
                return False

            return abs(observed - target) <= 1e-9

        return type(observed) is type(target) and observed == target

    def verify(self, filename, cases):

        if not isinstance(cases, list):
            raise ValueError("Invalid test cases.")

        if not 1 <= len(cases) <= self.MAX_CASES:
            raise ValueError("Invalid test count.")

        artifact = self.inspect(filename)

        functions = {
            item["name"]
            for item in artifact["signatures"]
        }

        results = []

        for case in cases:

            function = case["function"]

            if function not in functions:

                results.append({
                    "name": case["name"],
                    "passed": False,
                    "reason": "Function unavailable."
                })

                continue

            program = self.build_program(
                artifact["source"],
                function,
                case["arguments"]
            )

            execution = self.broker.execute(program)

            actual = None

            if execution["status"] == "completed":

                records = [
                    line.removeprefix("SOVEREIGN_RESULT:")
                    for line in execution["stdout"].splitlines()
                    if line.startswith("SOVEREIGN_RESULT:")
                ]

                if len(records) == 1:

                    try:
                        actual = json.loads(records[0])
                    except ValueError:
                        actual = None

            passed = (
                isinstance(actual, dict)
                and self.compare(actual, case["expected"])
            )

            results.append({
                "name": case["name"],
                "passed": passed,
                "expected": case["expected"],
                "actual": actual,
                "execution_status": execution["status"],
                "elapsed_seconds": execution["elapsed_seconds"]
            })

        passed = sum(
            item["passed"] for item in results
        )

        return {
            "filename": filename,
            "sha256": artifact["sha256"],
            "passed": passed,
            "failed": len(results) - passed,
            "total": len(results),
            "all_tests_passed": passed == len(results),
            "security_verified": False,
            "results": results
        }
