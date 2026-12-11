import unittest
from unittest.mock import patch
from sovereign.browser.document_reader import retrieve, redirect_target
from sovereign.browser.transport import TransportResponse
from sovereign.agent.client_research import ClientResearch

class RedirectTests(unittest.TestCase):
    def test_relative(self):
        self.assertEqual(redirect_target('https://example.org/a','https://example.org/a','/b'),'https://example.org/b')
    def test_denials(self):
        for target in ['https://other.org/','http://example.org/','https://127.0.0.1/','https://example.org:444/','/a\n','https://user@example.org/']:
            with self.subTest(target=target), self.assertRaises((PermissionError,ValueError)):
                redirect_target('https://example.org/a','https://example.org/a',target)
    @patch('sovereign.browser.document_reader.SecureTransport')
    def test_final_source(self, transport):
        transport.return_value.fetch.side_effect=[TransportResponse(302,(("Location","/b"),),b"","8.8.8.8"),TransportResponse(200,(("Content-Type","text/html"),),b"<p>Example is a demonstration.</p>","8.8.8.8")]
        evidence=retrieve('https://example.org/a',follow_redirects=True)
        self.assertEqual(evidence['url'],'https://example.org/b')
        self.assertEqual(len(evidence['redirect_chain']),2)
        result=ClientResearch(lambda *a,**k:dict(status='completed',evidence=evidence),lambda *a,**k:dict(quotation='Example is a demonstration.')).run('https://example.org/a','What is Example?',authorize_origin=lambda h,n:True)
        self.assertEqual(result['source_url'],'https://example.org/b')
    @patch('sovereign.browser.document_reader.SecureTransport')
    def test_loop(self, transport):
        transport.return_value.fetch.return_value=TransportResponse(302,(("Location","/a"),),b"","8.8.8.8")
        with self.assertRaises(PermissionError): retrieve('https://example.org/a',follow_redirects=True)
        self.assertEqual(transport.return_value.fetch.call_count,1)
    @patch('sovereign.browser.document_reader.SecureTransport')
    def test_cross_origin_no_fetch(self, transport):
        transport.return_value.fetch.return_value=TransportResponse(302,(("Location","https://other.org/"),),b"","8.8.8.8")
        with self.assertRaises(PermissionError): retrieve('https://example.org/a',follow_redirects=True)
        self.assertEqual(transport.return_value.fetch.call_count,1)
