import unittest
from unittest.mock import Mock
from sovereign.browser.modern_intelligence import rank_candidates, follow

class RelevanceTests(unittest.TestCase):
    def test_downloads(self):
        links={'https://www.python.org/blogs/':'Python News','https://www.python.org/downloads/':'Downloads'}
        self.assertEqual(rank_candidates(links,'Python software downloads','www.python.org'),['https://www.python.org/downloads/'])
    def test_no_relevant_link(self):
        self.assertEqual(rank_candidates({'https://example.com/news':'News'},'downloads','example.com'),[])
    def test_multiple_terms(self):
        self.assertEqual(rank_candidates({'https://example.com/linux':'Linux','https://example.com/linux/lab-1':'Linux Lab 1'},'Linux Lab 1','example.com'),['https://example.com/linux/lab-1'])
    def test_alias(self):
        self.assertEqual(rank_candidates({'https://example.com/a':'About'},'Company information','example.com'),['https://example.com/a'])
    def test_generic_only(self):
        self.assertEqual(rank_candidates({'https://example.com/a':'About'},'example website','example.com'),[])
    def test_reject_before_model(self):
        e=Mock(); e.host='example.com'; e.page.url='https://example.com/'; e.page.is_closed.return_value=False; e.broker.active.return_value=True
        e.page.locator.return_value.evaluate_all.return_value=[['https://example.com/news','News']]
        m=Mock(return_value={'id':'0'})
        self.assertEqual(follow(e,'downloads',lambda _:True,lambda:False,m)['status'],'incomplete')
        m.assert_not_called(); e.page.goto.assert_not_called(); e.close.assert_called_once()
