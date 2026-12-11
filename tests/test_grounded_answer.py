import unittest
from sovereign.agent.grounded_answer import GroundedAnswerReasoner, definition_subject, definition_candidate

class GroundedAnswerTests(unittest.TestCase):
    def test_subject(self):
        self.assertEqual(definition_subject("What is Python?"), "Python")
    def test_non_definition(self):
        self.assertIsNone(definition_subject("Who created Python?"))
    def test_slogan_rejected(self):
        self.assertFalse(definition_candidate("Python", "Python is powerful... and fast;"))
    def test_definition_retained(self):
        self.assertTrue(definition_candidate("Python", "Python is a general-purpose programming language."))
    def test_generic_subject(self):
        self.assertTrue(definition_candidate("Docker", "Docker is a platform for containerized applications."))
    def test_filter_before_rank(self):
        text = "\n".join([f"Python is powerful and fast in example {i}." for i in range(20)] + ["Python is a programming language used worldwide."])
        candidates = GroundedAnswerReasoner().candidates("What is Python?", text)
        self.assertEqual(len(candidates), 1)
        item = candidates[0]
        self.assertEqual(text[item["start"]:item["end"]], item["text"])
    def test_abstention_candidates(self):
        self.assertEqual(GroundedAnswerReasoner().candidates("What is Python?", "Python is powerful and fast;"), [])
    def test_other_questions_preserved(self):
        self.assertTrue(GroundedAnswerReasoner().candidates("Who created Python?", "Guido van Rossum created the Python programming language."))
