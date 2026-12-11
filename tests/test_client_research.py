import unittest
from sovereign.agent.client_research import ClientResearch

class ClientResearchTests(unittest.TestCase):
    def run_case(self, quote, allow=True, stop=None):
        calls=[]
        def reader(url, **kw):
            return {'status':'completed','evidence':{'url':url,'text':'Applications\nWeb development\nScientific computing','http_status':200,'content_available':True,'retrieval_mode':'static_html'}}
        def model(*args,**kw):
            calls.append(args)
            return {'quotation':quote}
        result=ClientResearch(reader,model).run('https://example.org/','What are the applications?',authorize_origin=lambda h,n:allow and n==1,should_stop=stop)
        return result,calls
    def test_exact_list(self):
        result,calls=self.run_case('Web development\nScientific computing')
        self.assertEqual(result['status'],'evidence_selected')
        self.assertEqual(len(calls),1)
        self.assertFalse(result['semantic_verified'])
    def test_invented(self):
        self.assertEqual(self.run_case('Space travel')[0]['status'],'unverified_evidence')
    def test_abstain(self):
        self.assertEqual(self.run_case('')[0]['status'],'insufficient_evidence')
    def test_denied(self):
        result,calls=self.run_case('',False)
        self.assertEqual(result['status'],'denied'); self.assertEqual(calls,[])
    def test_cancel(self):
        result,calls=self.run_case('',stop=lambda:True)
        self.assertEqual(result['status'],'cancelled'); self.assertEqual(calls,[])
