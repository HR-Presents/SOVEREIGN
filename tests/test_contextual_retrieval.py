import unittest
from sovereign.agent.adaptive import candidates, AdaptiveResearch

class ContextualRetrievalTests(unittest.TestCase):
    def test_list_context(self):
        text = "Introduction\nApplications\nWeb development\nScientific computing\nDatabase access\nContact"
        rows = candidates("What can this tool be used for?", text)
        self.assertTrue(any("Applications\nWeb development\nScientific computing" in r["text"] for r in rows))
        for r in rows:
            self.assertEqual(text[r['start']:r['start']+len(r['text'])],r['text'])
    def test_alternative(self):
        url='https://example.org/about'
        text='A turbine is a machine that converts fluid energy.\nA turbine can drive a generator.'
        def reader(*a,**k):
            return {'status':'completed','evidence':{'url':url,'text':text,'http_status':200,'content_available':True,'retrieval_mode':'static_html'}}
        responses=iter([{'passage_id':1},{'supported':False},{'passage_id':2},{'supported':True}])
        result=AdaptiveResearch(reader=reader,model=lambda *a,**k:next(responses)).run(url,'What is a turbine?',authorize_origin=lambda *a:True)
        self.assertEqual(result['status'],'evidence_selected')
        self.assertTrue(result['quotation_verified'])
        self.assertFalse(result['semantic_verified'])
