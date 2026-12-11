import unittest
from sovereign.agent.adaptive import AdaptiveResearch, candidates, same_origin
from sovereign.intelligence.calculation import calculate

class UnifiedTests(unittest.TestCase):
    def test_math(self): self.assertEqual(calculate('32-4*3-5'),'15')
    def test_fraction(self): self.assertEqual(calculate('1/3+2/3'),'1')
    def test_no_execution(self):
        for value in ['__import__("os")','2**100','True','[1]']:
            with self.assertRaises(ValueError): calculate(value)
    def test_origin(self):
        self.assertTrue(same_origin('https://example.org/','https://example.org/docs'))
        for url in ['https://other.org/','https://example.org/?x=1','http://example.org/']:
            self.assertFalse(same_origin('https://example.org/',url))
    def test_offsets(self):
        text='  '+('Example text. '*100)
        for row in candidates('Example?',text): self.assertEqual(text[row['start']:row['start']+len(row['text'])],row['text'])
    def test_denied(self):
        def forbidden(*a,**k): self.fail('Unexpected action')
        self.assertEqual(AdaptiveResearch(forbidden,forbidden).run('https://example.org/','What is a widget?',authorize_origin=lambda *a:False)['status'],'denied')
    def test_follow(self):
        calls=[]
        def reader(url,**kw):
            calls.append(url)
            return {'status':'completed','evidence':{'url':url,'text':'A widget is a reusable component.' if url.endswith('/widget') else 'Welcome to our documentation.', 'http_status':200,'content_available':True,'retrieval_mode':'static_html','links':[{'url':'https://example.org/widget','text':'Widget'},{'url':'https://other.org/widget','text':'Widget'}]}}
        answers=iter([{'passage_id':0},{'link_id':1},{'passage_id':1},{'supported':True}])
        result=AdaptiveResearch(reader,lambda *a,**k:next(answers)).run('https://example.org/','What is a widget?',authorize_origin=lambda host,n:host=='example.org' and n==3)
        self.assertEqual(result['status'],'evidence_selected'); self.assertEqual(len(calls),2); self.assertFalse(result['semantic_verified'])
    def test_cancel(self):
        self.assertEqual(AdaptiveResearch().run('https://example.org/','Widget?',authorize_origin=lambda *a:True,should_stop=lambda:True)['status'],'cancelled')
