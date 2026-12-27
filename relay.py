"""Bounded, opt-in reverse polling relay for preservation GET requests."""
import argparse,base64,hmac,json,re,secrets,ssl,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
from vault import valid_hash,canonical
class RateLimit:
    """Fixed-memory token bucket shared by all connections."""
    def __init__(self,rate,burst,clock=time.monotonic):
        self.rate=rate;self.burst=burst;self.clock=clock
        self.tokens=burst;self.last=clock();self.lock=threading.Lock()
    def take(self,cost=1):
        with self.lock:
            now=self.clock()
            self.tokens=min(self.burst,self.tokens+max(0,now-self.last)*self.rate);self.last=now
            if cost>self.tokens:return False
            self.tokens-=cost;return True

class BoundedServer(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,address,handler,context,workers=32):
        self.slots=threading.BoundedSemaphore(workers);self.context=context
        super().__init__(address,handler)
    def process_request(self,request,address):
        if not self.slots.acquire(False):
            self.shutdown_request(request);return
        try:super().process_request(request,address)
        except BaseException:self.slots.release();raise
    def process_request_thread(self,request,address):
        try:
            request.settimeout(10)
            with self.context.wrap_socket(request,server_side=True) as tls:
                self.finish_request(tls,address)
        except (OSError,ValueError):pass
        finally:
            self.shutdown_request(request);self.slots.release()

MAX=16*1024**2
WIRE=24*1024**2
def allowed(path):
    return path in ('/api/records','/api/peers','/api/inventory') or bool(re.fullmatch(r'/api/signed-inventory\?nonce=[0-9a-f]{64}',path)) or (path.startswith('/chunks/') and valid_hash(path[8:]))
class Broker:
    def __init__(self,limit=8,timeout=8):
        self.limit=limit;self.timeout=timeout;self.cv=threading.Condition();self.jobs={}
    def request(self,node,path):
        if not allowed(path):raise ValueError('path')
        with self.cv:
            if len(self.jobs)>=self.limit:raise ValueError('busy')
            rid=secrets.token_hex(16);job=dict(node=node,path=path,claimed=False,result=None);self.jobs[rid]=job
            try:
                self.cv.wait_for(lambda:job['result'] is not None,self.timeout)
                return job['result']
            finally:self.jobs.pop(rid,None)
    def poll(self,node):
        with self.cv:
            for rid,j in self.jobs.items():
                if j['node']==node and not j['claimed']:
                    j['claimed']=True;return dict(id=rid,path=j['path'])
        return None
    def complete(self,node,rid,status,data):
        if status not in (200,404) or len(data)>MAX:raise ValueError('response')
        with self.cv:
            j=self.jobs.get(rid)
            if not j or j['node']!=node or not j['claimed'] or j['result'] is not None:return False
            j['result']=(status,data);self.cv.notify_all();return True
def serve(tokens,host,port,cert,key):
    broker=Broker()
    requests=RateLimit(100,200)
    traffic=RateLimit(8*1024**2,32*1024**2)
    public=RateLimit(20,40)
    class Handler(BaseHTTPRequestHandler):
        def reply(self,status,data=b''):
            if data and not traffic.take(len(data)):status=429;data=b''
            self.send_response(status);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        def route(self):
            parts=self.path.split('/',3)
            if len(parts)!=4 or parts[1]!='node' or parts[2] not in tokens:raise ValueError('route')
            return parts[2],'/'+parts[3]
        def do_GET(self):
            if not requests.take():self.reply(429);return
            try:
                node,path=self.route()
                if path=='/poll':
                    if not self.authorized(node):self.reply(403);return
                    self.reply(200,canonical(broker.poll(node)));return
                if not public.take():self.reply(429);return
                result=broker.request(node,path)
                self.reply(*(result or (503,b'')))
            except ValueError:self.reply(400)
        def authorized(self,node):
            return hmac.compare_digest(self.headers.get('Authorization','').encode('utf-8'),('Bearer '+tokens[node]).encode('ascii'))
        def do_POST(self):
            if not requests.take():self.reply(429);return
            try:
                node,path=self.route()
                if path!='/complete' or not self.authorized(node):self.reply(403);return
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=WIRE:raise ValueError('length')
                if not traffic.take(n):self.reply(429);return
                obj=json.loads(self.rfile.read(n));data=base64.b64decode(obj['data'],validate=True)
                self.reply(200 if broker.complete(node,obj['id'],obj['status'],data) else 404)
            except (ValueError,KeyError,TypeError):self.reply(400)
        def setup(self):
            super().setup();self.connection.settimeout(10)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_2;ctx.load_cert_chain(cert,key)
    with BoundedServer((host,port),Handler,ctx) as s:s.serve_forever()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--tokens',required=True);p.add_argument('--cert',required=True);p.add_argument('--key',required=True);p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=8443);a=p.parse_args()
    with open(a.tokens) as fp:tokens=json.load(fp)
    if not isinstance(tokens,dict) or not tokens or not all(valid_hash(k) and isinstance(v,str) and len(v)>=32 and v.isascii() for k,v in tokens.items()):p.error('invalid tokens')
    serve(tokens,a.host,a.port,a.cert,a.key)
