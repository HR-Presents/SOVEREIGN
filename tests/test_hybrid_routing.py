import unittest
from sovereign.intelligence.hybrid import route

class HybridRoutingTests(unittest.TestCase):
    def test_arithmetic(self):
        self.assertEqual(route("Calculate 19/16"), ("calculation", "19/16"))
    def test_zero(self):
        self.assertEqual(route("Calculate 1/0"), ("calculation_error", None))
    def test_no_execution(self):
        self.assertIsNone(route("Calculate __import__('os')"))
    def test_research(self):
        self.assertEqual(route("Analyze https://example.com/ and answer: What is this?"), ("research", ("https://example.com/", "What is this?", False)))
    def test_deep(self):
        self.assertTrue(route("Deep analyze https://example.com/ and answer: Why?")[1][2])
    def test_private(self):
        self.assertEqual(route("Analyze https://127.0.0.1/ and answer: Why?"), ("research_error", None))
    def test_conversation(self):
        self.assertIsNone(route("What is Python?"))
