import unittest
from sovereign.agent.client_research import ClientResearch, DiscoveryResearch

class AdaptiveClientTests(unittest.TestCase):
    def test_discovery(self):
        visited=[]; models=[]
        def reader(url, **kw):
            visited.append(url)
            return dict(status='completed',evidence=dict(url=url,text='Git is a version control system.' if url.endswith('/git') else 'Welcome',http_status=200,content_available=True,retrieval_mode='static_html',links=[dict(url='https://evil.org/git',text='Git'),dict(url='https://example.org/git',text='Git')]))
        def model(workload,system,data,schema,**kw):
            models.append(workload)
            return dict(quotation=data['document'] if 'Git is' in data['document'] else '')
        result=DiscoveryResearch(reader,model).run('https://example.org/','What is Git?',authorize_origin=lambda h,n:h=='example.org' and n==2)
        self.assertEqual(result['status'],'evidence_selected')
        self.assertEqual(visited,['https://example.org/','https://example.org/git'])
        self.assertEqual(models,['research_fast','research_fast'])
    def test_denied(self):
        def fail(*a,**kw): self.fail('Unexpected action')
        self.assertEqual(DiscoveryResearch(fail,fail).run('https://example.org/','What is Git?',authorize_origin=lambda h,n:False)['status'],'denied')
    def test_deep(self):
        def reader(url,**kw): return dict(status='completed',evidence=dict(url=url,text='Git is a tool.',http_status=200,content_available=True,retrieval_mode='static_html'))
        def model(workload,*a,**kw):
            self.assertEqual(workload,'research'); return dict(quotation='Git is a tool.')
        self.assertEqual(ClientResearch(reader,model).run('https://example.org/','What is Git?',authorize_origin=lambda h,n:True,deep=True)['status'],'evidence_selected')
