"""Opt-in human-operated modern browser. No automated credential handling."""
import hashlib
from pathlib import Path
from sovereign.browser.policy import BrowserPolicy
from sovereign.browser.modern_broker import NetworkBroker, HostScope
from sovereign.config import settings

class ModernEngine:
    def __init__(self,url,hosts,*,approved):
        if approved is not True: raise PermissionError()
        self.hosts = HostScope(hosts).hosts
        self.host = BrowserPolicy.validate(url).hostname
        if self.host not in self.hosts: raise PermissionError()
        self.url=url
        self.autonomous=False
        self.stop=lambda:False
        self.broker=self.context=self.playwright=self.page=None
    def guard(self,route):
        try:
            parsed=BrowserPolicy.validate(route.request.url)
            if self.broker.active() and not self.stop() and parsed.hostname in self.hosts and route.request.method in (('GET','HEAD') if self.autonomous else ('GET','HEAD','POST','OPTIONS')):
                route.continue_(); return
        except Exception: pass
        route.abort()
    def start(self):
        from playwright.sync_api import sync_playwright
        if self.context is not None: raise RuntimeError()
        root=Path(settings.data_directory)/'modern_profiles'
        profile=root/hashlib.sha256(self.host.encode()).hexdigest()
        for path in (root,profile):
            if path.is_symlink() or getattr(path,'is_junction',lambda:False)(): raise PermissionError()
        try:
            self.broker=NetworkBroker(tuple(self.hosts))
            self.playwright=sync_playwright().start()
            self.context=self.playwright.chromium.launch_persistent_context(profile,headless=False,chromium_sandbox=True,accept_downloads=False,service_workers='block',ignore_https_errors=False,proxy={'server':self.broker.proxy,'bypass':'<-loopback>'},args=['--disable-quic','--disable-background-networking','--disable-extensions','--force-webrtc-ip-handling-policy=disable_non_proxied_udp'])
            self.context.route('**/*',self.guard)
            self.context.route_web_socket('**/*',lambda ws:ws.close())
            self.page=self.context.pages[0] if self.context.pages else self.context.new_page()
            response=self.page.goto(self.url,wait_until='domcontentloaded',timeout=30000)
            return bool(response and 200<=response.status<300 and BrowserPolicy.validate(self.page.url).hostname in self.hosts)
        except BaseException:
            self.close(); raise
    def manual(self,stop,seconds=90):
        from time import monotonic
        end=monotonic()+seconds
        while not stop() and self.broker.active() and not self.page.is_closed() and monotonic()<end:
            self.page.wait_for_timeout(200)
        return not stop() and self.broker.active() and not self.page.is_closed()
    def close(self):
        try:
            if self.broker: self.broker.close()
        finally:
            try:
                if self.context: self.context.close()
            finally:
                if self.playwright: self.playwright.stop()
                self.broker=self.context=self.playwright=self.page=None
