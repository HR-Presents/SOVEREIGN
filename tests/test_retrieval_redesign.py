import unittest
from sovereign.browser.document_reader import DocumentParser
from sovereign.agent.adaptive import candidates, link_score

class RetrievalTests(unittest.TestCase):
    def test_main(self):
        p=DocumentParser(); p.feed('<header>Menu</header><div>Noise</div><main><p>'+ 'A turbine converts moving fluid into mechanical energy. '*4+'</p></main>'); self.assertIn('turbine',p.text()); self.assertNotIn('Noise',p.text())
    def test_fallback(self):
        p=DocumentParser(); p.feed('<div>Useful text</div>'); self.assertEqual(p.text(),'Useful text')
    def test_paragraph(self):
        text='Menu\nA turbine converts moving fluid into mechanical energy.\nContact'; rows=candidates('What is a turbine?',text); self.assertTrue(rows[0]['text'].startswith('A turbine')); self.assertEqual(text[rows[0]['start']:rows[0]['start']+len(rows[0]['text'])],rows[0]['text'])
    def test_link(self):
        self.assertGreater(link_score('What is a turbine?','Turbine','https://example.org/turbine'),link_score('What is a turbine?','Turbine event','https://example.org/events/turbine/123/'))
    def test_unrelated(self):
        self.assertEqual(link_score('What is a turbine?','Contact','https://example.org/contact'),0)
