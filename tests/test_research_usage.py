import unittest
from sovereign.agent.client_research import definition_supported, ClientResearch
class ResearchUsageTests(unittest.TestCase):
    def test_usage(self):
        self.assertTrue(definition_supported("What is Python used for?", "Python is used for web development."))
    def test_definition_still_checked(self):
        self.assertFalse(definition_supported("What is Python?", "Python supports web development."))
    def test_usage_exact(self):
        quote="Python is used for web development."
        def reader(url, **kw):
            return {"status":"completed","evidence":{"url":url,"text":quote,"http_status":200,"content_available":True,"retrieval_mode":"static_html"}}
        r=ClientResearch(reader,lambda *a,**kw:{"quotation":quote}).run("https://example.org/","What is Python used for?",authorize_origin=lambda h,n:True)
        self.assertEqual(r["status"],"evidence_selected")
        self.assertTrue(r["quotation_verified"])
        self.assertFalse(r["semantic_verified"])
