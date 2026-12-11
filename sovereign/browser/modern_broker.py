"""Experimental HTTPS CONNECT broker; not an OS network sandbox."""
import socket, socketserver, select, threading
from time import monotonic
from sovereign.browser.policy import BrowserPolicy
from sovereign.browser.transport import validate_address

class HostScope:
    def __init__(self, hosts):
        if not 1 <= len(hosts) <= 16:
            raise ValueError('Expected 1-16 exact hosts')
        self.hosts = frozenset(BrowserPolicy.validate('https://'+h+'/').hostname for h in hosts)
        if any(h not in self.hosts for h in hosts):
            raise ValueError('Canonical hosts required')
    def target(self, authority):
        if not authority.endswith(':443'):
            raise PermissionError('HTTPS only')
        host = authority[:-4]
        if host not in self.hosts:
            raise PermissionError('Host denied')
        return host
    def resolve(self, authority):
        host = self.target(authority)
        ips = [validate_address(ip) for ip in BrowserPolicy.resolve_public('https://'+host+'/')]
        return sorted(ips, key=lambda ip:(ip.version,int(ip)))[0]

class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        broker = self.server.broker
        if not broker.slots.acquire(False):
            return
        upstream = None
        try:
            self.request.settimeout(5)
            data = b''
            while not data.endswith(b'\r\n\r\n'):
                if len(data) >= 8192 or not broker.active(): return
                byte = self.request.recv(1)
                if not byte: return
                data += byte
            method, authority, version = data.split(b'\r\n',1)[0].decode('ascii').split(' ')
            if method != 'CONNECT' or version not in ('HTTP/1.1','HTTP/1.0'): raise PermissionError()
            ip = broker.scope.resolve(authority)
            if not broker.active(): return
            upstream = socket.socket(socket.AF_INET6 if ip.version == 6 else socket.AF_INET, socket.SOCK_STREAM)
            upstream.settimeout(5)
            upstream.connect((str(ip),443,0,0) if ip.version == 6 else (str(ip),443))
            if validate_address(upstream.getpeername()[0]) != ip or not broker.active(): return
            self.request.sendall(b'HTTP/1.1 200 Connection Established\r\n\r\n')
            while broker.active():
                readable,_,_ = select.select([self.request,upstream],[],[],.2)
                for src in readable:
                    chunk = src.recv(65536)
                    if not chunk or not broker.charge(len(chunk)): return
                    (upstream if src is self.request else self.request).sendall(chunk)
        except Exception:
            pass
        finally:
            if upstream is not None: upstream.close()
            broker.slots.release()

class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True
    def handle_error(self, request, client_address): pass

class NetworkBroker:
    def __init__(self, hosts):
        self.scope = HostScope(hosts)
        self.closed = threading.Event()
        self.slots = threading.BoundedSemaphore(16)
        self.lock = threading.Lock()
        self.remaining = 128*1024*1024
        self.deadline = monotonic()+900
        self.server = Server(('127.0.0.1',0),Handler)
        self.server.broker = self
        self.thread = threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
    def active(self): return not self.closed.is_set() and monotonic()<self.deadline
    def charge(self,n):
        with self.lock:
            self.remaining -= n
            if self.remaining < 0: self.closed.set()
            return self.active()
    @property
    def proxy(self): return 'http://127.0.0.1:'+str(self.server.server_address[1])
    def close(self):
        self.closed.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(2)
