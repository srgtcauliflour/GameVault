"""Opt-in IPv4 LAN broadcast discovery. Advertisements are untrusted."""
import json,socket,time,threading
from urllib.parse import urlsplit
MAGIC='gamevault-discovery-v1'
PORT=45871
class Registry:
    def __init__(self,local_id,ttl=90,clock=time.monotonic):
        self.local_id=local_id;self.ttl=ttl;self.clock=clock;self.entries={};self.lock=threading.Lock()
    def ingest(self,data,address):
        if len(data)>512:return False
        try:
            n=json.loads(data)
            if not isinstance(n,dict) or n.get('protocol')!=MAGIC:return False
            i,p=n.get('id'),n.get('port')
            if not isinstance(i,str) or len(i)!=32 or any(c not in '0123456789abcdef' for c in i) or i==self.local_id:return False
            if type(p) is not int or not 1<=p<=65535:return False
            ip=socket.inet_ntoa(socket.inet_aton(address))
            if ip!=address:return False
        except (ValueError,OSError,TypeError):return False
        with self.lock:
            self._expire()
            if i not in self.entries and len(self.entries)>=1024:return False
            self.entries[i]=(f'http://{ip}:{p}',self.clock())
        return True
    def _expire(self):
        now=self.clock()
        self.entries={i:(u,t) for i,(u,t) in self.entries.items() if now-t<self.ttl}
    def urls(self):
        with self.lock:
            self._expire()
            return sorted({u for u,t in self.entries.values()})

class Discovery:
    def __init__(self,node_id,http_port,port=PORT,interval=15,ttl=90):
        if not 1<=http_port<=65535 or interval<=0 or ttl<=interval:raise ValueError('discovery settings')
        self.registry=Registry(node_id,ttl);self.interval=interval;self.port=port
        self.payload=json.dumps(dict(protocol=MAGIC,id=node_id,port=http_port)).encode()
        self.stop=threading.Event();self.sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        try:
            self.sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            self.sock.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1)
            self.sock.bind(('',port));self.sock.settimeout(0.5)
        except OSError:self.sock.close();raise
        self.thread=threading.Thread(target=self.run,daemon=True)
    def run(self):
        next_send=0
        while not self.stop.is_set():
            if time.monotonic()>=next_send:
                try:self.sock.sendto(self.payload,('255.255.255.255',self.port))
                except OSError:pass
                next_send=time.monotonic()+self.interval
            try:
                data,addr=self.sock.recvfrom(513);self.registry.ingest(data,addr[0])
            except socket.timeout:pass
            except OSError:break
    def __enter__(self):
        self.thread.start();return self
    def __exit__(self,*args):
        self.stop.set();self.thread.join(2);self.sock.close()
