import unittest
from unittest.mock import patch, Mock
from sovereign.browser.document_reader import DocumentParser, retrieve, read_document
from sovereign.browser.transport import TransportResponse
from sovereign.agent.static_research import StaticResearch

URL = "https://www.python.org/about/"
TEXT = "Python is a general-purpose programming language."
OBJECTIVE = f"Analyze {URL} and answer: What is Python?"

class StaticResearchTests(unittest.TestCase):
    def test_parser(self):
        p = DocumentParser()
        p.feed("<head>ignore</head><nav>menu</nav><p>Python is <b>useful</b>.</p><script>bad</script>")
        self.assertEqual(p.text(), "Python is useful.")

    @patch("sovereign.browser.document_reader.SecureTransport")
    def test_retrieve(self, transport):
        transport.return_value.fetch.return_value = TransportResponse(200, (("Content-Type", "text/html"),), f"<p>{TEXT}</p>".encode(), "93.184.216.34")
        self.assertEqual(retrieve(URL)["text"], TEXT)

    @patch("sovereign.browser.document_reader.SecureTransport")
    def test_non_html(self, transport):
        transport.return_value.fetch.return_value = TransportResponse(200, (("Content-Type", "application/pdf"),), b"test", "93.184.216.34")
        with self.assertRaises(ValueError):
            retrieve(URL)

    def test_cancel_before_worker(self):
        with patch("sovereign.browser.document_reader.subprocess.Popen") as worker:
            self.assertEqual(read_document(URL, lambda: True)["status"], "cancelled")
            worker.assert_not_called()

    @patch("sovereign.agent.static_research.read_document")
    def test_denied(self, reader):
        result = StaticResearch().run(OBJECTIVE, lambda p: False, lambda *a: True)
        self.assertEqual(result["status"], "denied")
        reader.assert_not_called()

    @patch("sovereign.agent.static_research.read_document")
    def test_grounded(self, reader):
        reader.return_value = {"status": "completed", "evidence": {"url": URL, "text": TEXT, "http_status": 200, "content_available": True, "retrieval_mode": "static_html"}}
        reasoner = Mock()
        reasoner.analyze.return_value = {"status": "evidence_selected", "source_url": URL, "quotation": TEXT, "start": 0, "end": len(TEXT), "quotation_verified": True}
        result = StaticResearch(reasoner).run(OBJECTIVE, lambda p: True, lambda *a: True)
        self.assertEqual(result["status"], "evidence_selected")
        self.assertFalse(result["semantic_verified"])
        reasoner.analyze.return_value["quotation"] = "Fabricated evidence is not acceptable here."
        self.assertEqual(StaticResearch(reasoner).run(OBJECTIVE, lambda p: True, lambda *a: True)["status"], "invalid_analysis")

    @patch("sovereign.agent.static_research.read_document")
    def test_failure_details(self, reader):
        reader.return_value = {"status": "failed", "error_type": "DeadlineExceeded"}
        result = StaticResearch().run(OBJECTIVE, lambda p: True, lambda *a: True)
        self.assertEqual(result["error_type"], "DeadlineExceeded")
        self.assertTrue(result["task_id"])
