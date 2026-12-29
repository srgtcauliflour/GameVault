"""Offline-capable loopback catalogue service, separate from peer transport."""
import threading
from vault import server
class LocalExplorer:
    def __init__(self,v):
        self.server=server(v,'127.0.0.1',0,catalogue_only=True)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
    @property
    def url(self):
        return 'http://127.0.0.1:'+str(self.server.server_port)+'/'
    def close(self):
        self.server.shutdown();self.server.server_close();self.thread.join()
