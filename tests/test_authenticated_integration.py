import unittest
from sovereign.browser.authenticated_intelligence import select
from sovereign.browser.runtime_bridge import route_browser

class AuthIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.e = {"label":"Course", "href":"https://example.com/course/"}
        self.data = {"elements":[self.e]}
    def test_exact(self):
        self.assertEqual(select(self.data,"course",should_stop=lambda:False),self.e)
    def test_model(self):
        self.assertEqual(select(self.data,"learning",should_stop=lambda:False,chooser=lambda *a,**k:self.e),self.e)
    def test_unobserved(self):
        with self.assertRaises(PermissionError):
            select(self.data,"learning",should_stop=lambda:False,chooser=lambda *a,**k:{"href":"bad"})
    def test_cancel(self):
        with self.assertRaises(InterruptedError):
            select(self.data,"course",should_stop=lambda:True)
    def test_routes(self):
        for op in ("auth-open","auth-login","auth-follow"):
            self.assertEqual(route_browser("browser: "+op+" value"),(op,"value"))
        for op in ("auth-handover","auth-close","auth-status"):
            self.assertEqual(route_browser("browser: "+op),(op,""))
        self.assertEqual(route_browser("browser: read"),("read",""))
