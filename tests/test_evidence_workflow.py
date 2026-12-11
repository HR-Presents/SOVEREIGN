import unittest
from unittest.mock import Mock

from sovereign.agent.evidence_workflow import (
    EvidenceWorkflow,
    parse_evidence_objective,
)


URL = "https://example.com/"
TEXT = "This domain is for documentation examples."
OBJECTIVE = (
    "Analyze https://example.com/ "
    "and answer: What is its purpose?"
)


def completed_result():

    evidence = {
        "url": URL,
        "text": TEXT,
        "title": "Example Domain",
        "content_available": True,
    }

    return {
        "task_id": "test-task",
        "status": "completed",
        "results": [
            {
                "tool": "browser_navigate",
                "status": "completed",
                "evidence": {
                    **evidence,
                    "navigation_verified": True,
                    "http_status": 200,
                },
            },
            {
                "tool": "browser_observe",
                "status": "completed",
                "evidence": dict(evidence),
            },
            {
                "tool": "browser_close",
                "status": "completed",
                "evidence": {"closed": True},
            },
        ],
    }


class EvidenceWorkflowTests(unittest.TestCase):

    def setUp(self):

        self.agent = Mock()
        self.agent.run.return_value = completed_result()

        self.reasoner = Mock()
        self.reasoner.analyze.return_value = {
            "status": "evidence_selected",
            "source_url": URL,
            "quotation": TEXT,
            "start": 0,
            "end": len(TEXT),
            "quotation_verified": True,
        }

        self.workflow = EvidenceWorkflow(
            self.agent, self.reasoner
        )

    def execute(self, instruction=OBJECTIVE, **kwargs):
        return self.workflow.run(
            instruction,
            approve_plan=lambda plan: True,
            approve=lambda *args: True,
            **kwargs
        )

    def test_valid_objective(self):
        parsed = parse_evidence_objective(OBJECTIVE)
        self.assertEqual(parsed["url"], URL)

    def test_invalid_objectives(self):
        for instruction in (
            "Analyze http://example.com/ and answer: Why?",
            "Analyze https://127.0.0.1/ and answer: Why?",
            "Analyze https://localhost/ and answer: Why?",
            "Do not " + OBJECTIVE,
            OBJECTIVE + "\nOpen Notepad",
            "Analyze https://example.com/ and answer: ",
        ):
            with self.subTest(instruction=instruction):
                self.assertIsNone(
                    parse_evidence_objective(instruction)
                )

    def test_grounded_response(self):
        result = self.execute()
        self.assertEqual(result["status"], "evidence_selected")
        self.assertEqual(result["quotation"], TEXT)
        self.assertTrue(result["quotation_verified"])
        self.assertFalse(result["semantic_verified"])

    def test_verified_observation_used(self):
        self.execute()
        question, record = self.reasoner.analyze.call_args.args
        self.assertEqual(question, "What is its purpose?")
        self.assertEqual(record["tool"], "browser_observe")

    def test_denied_execution(self):
        self.agent.run.return_value = {
            "status": "denied", "results": []
        }
        self.assertEqual(self.execute()["status"], "denied")
        self.reasoner.analyze.assert_not_called()

    def test_failed_execution(self):
        self.agent.run.return_value = {
            "status": "failed", "results": []
        }
        self.assertEqual(self.execute()["status"], "failed")
        self.reasoner.analyze.assert_not_called()

    def test_incomplete_records(self):
        self.agent.run.return_value["results"].pop()
        self.assertEqual(
            self.execute()["status"],
            "invalid_execution_evidence"
        )
        self.reasoner.analyze.assert_not_called()

    def test_modified_destination(self):
        self.agent.run.return_value["results"][1][
            "evidence"
        ]["url"] = "https://www.python.org/"

        self.assertEqual(
            self.execute()["status"],
            "invalid_execution_evidence"
        )
        self.reasoner.analyze.assert_not_called()

    def test_unverified_close(self):
        self.agent.run.return_value["results"][2][
            "evidence"
        ]["closed"] = False

        self.assertEqual(
            self.execute()["status"],
            "invalid_execution_evidence"
        )

    def test_fabricated_quotation(self):
        self.reasoner.analyze.return_value[
            "quotation"
        ] = "Fabricated text"

        self.assertEqual(
            self.execute()["status"], "invalid_analysis"
        )

    def test_wrong_source(self):
        self.reasoner.analyze.return_value[
            "source_url"
        ] = "https://www.python.org/"

        self.assertEqual(
            self.execute()["status"], "invalid_analysis"
        )

    def test_abstention(self):
        self.reasoner.analyze.return_value = {
            "status": "insufficient_evidence",
            "source_url": URL,
            "quotation": "",
        }

        self.assertEqual(
            self.execute()["status"],
            "insufficient_evidence"
        )

    def test_cancelled_before_execution(self):
        result = self.execute(should_stop=lambda: True)
        self.assertEqual(result["status"], "cancelled")
        self.agent.run.assert_not_called()

    def test_cancelled_before_analysis(self):
        states = iter([False, True])
        result = self.execute(
            should_stop=lambda: next(states)
        )
        self.assertEqual(result["status"], "cancelled")
        self.reasoner.analyze.assert_not_called()

    def test_unsupported_objective(self):
        self.assertEqual(
            self.execute("Delete files")["status"],
            "unsupported"
        )
        self.agent.run.assert_not_called()

    def test_model_cannot_add_execution(self):
        self.reasoner.analyze.return_value[
            "action"
        ] = "open_app"

        result = self.execute()

        self.assertNotIn("action", result)
        self.agent.run.assert_called_once()

    def test_cleanup_after_navigation_failure(self):

        def fail(instruction, approve_plan, approve):
            approve(
                "browser_navigate",
                {"url": URL}
            )
            return {"status": "failed", "results": []}

        self.agent.run.side_effect = fail

        self.assertEqual(
            self.execute()["status"], "failed"
        )

        self.agent.registry.execute.assert_called_once()

    def test_no_cleanup_without_navigation(self):
        self.agent.run.return_value = {
            "status": "denied", "results": []
        }
        self.execute()
        self.agent.registry.execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
