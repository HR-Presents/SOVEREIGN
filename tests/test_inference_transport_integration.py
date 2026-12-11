import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

CLIENTS = (
    "sovereign/intelligence/engine.py",
    "sovereign/intelligence/structured.py",
    "sovereign/agent/evidence.py",
    "sovereign/agent/planner.py",
    "sovereign/browser/planner.py",
    "sovereign/browser/research.py",
    "sovereign/engineering/engine.py",
    "sovereign/intelligence/documents.py",
)


class InferenceTransportIntegrationTests(unittest.TestCase):

    def test_all_clients_use_shared_transport(self):
        for relative in CLIENTS:
            with self.subTest(client=relative):
                source = (ROOT / relative).read_text(
                    encoding="utf-8-sig"
                )

                tree = ast.parse(source)

                imports = [
                    node for node in ast.walk(tree)
                    if isinstance(node, ast.ImportFrom)
                    and node.module
                    == "sovereign.intelligence.transport"
                ]

                self.assertTrue(
                    any(
                        alias.name == "build_local_opener"
                        for node in imports
                        for alias in node.names
                    )
                )

                calls = [
                    ast.unparse(node.func)
                    for node in ast.walk(tree)
                    if isinstance(node, ast.Call)
                ]

                self.assertIn(
                    "build_local_opener",
                    calls,
                )

                self.assertNotIn(
                    "urllib.request.build_opener",
                    calls,
                )

    def test_no_direct_urlopen_in_clients(self):
        for relative in CLIENTS:
            with self.subTest(client=relative):
                source = (ROOT / relative).read_text(
                    encoding="utf-8-sig"
                )

                tree = ast.parse(source)

                calls = [
                    ast.unparse(node.func)
                    for node in ast.walk(tree)
                    if isinstance(node, ast.Call)
                ]

                self.assertNotIn(
                    "urllib.request.urlopen",
                    calls,
                )


if __name__ == "__main__":
    unittest.main()
