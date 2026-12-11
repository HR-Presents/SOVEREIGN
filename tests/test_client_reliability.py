import unittest
from sovereign.agent.client_research import ClientResearch, definition_supported

class ClientReliabilityTests(unittest.TestCase):
    def test_feature_not_definition(self):
        self.assertFalse(definition_supported('What is Git?', 'Git is fast'))
    def test_definition(self):
        self.assertTrue(definition_supported('What is Git?', 'Git is a distributed version control system.'))
    def test_mission(self):
        self.assertTrue(definition_supported('What is the mission of the foundation?', 'To support research.'))
    def test_usage(self):
        self.assertTrue(definition_supported('What can Python be used for?', 'Web development'))
    def test_reject_in_engine(self):
        def reader(url, **kw):
            return {'status':'completed','evidence':{'url':url,'text':'Git is fast','http_status':200,'content_available':True,'retrieval_mode':'static_html'}}
        engine=ClientResearch(reader, lambda *a,**kw: {'quotation':'Git is fast'})
        result=engine.run('https://example.org/', 'What is Git?', authorize_origin=lambda h,n:True)
        self.assertEqual(result['status'],'insufficient_evidence')
