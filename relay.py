"""Bounded, opt-in reverse polling relay for preservation GET requests."""
import argparse,base64,hmac,json,re,secrets,ssl,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
from vault import valid_hash,canonical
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
    class Handler(BaseHTTPRequestHandler):
        def reply(self,status,data=b''):
            self.send_response(status);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        def route(self):
            parts=self.path.split('/',3)
            if len(parts)!=4 or parts[1]!='node' or parts[2] not in tokens:raise ValueError('route')
            return parts[2],'/'+parts[3]
        def do_GET(self):
            try:
                node,path=self.route()
                if path=='/poll':
                    if not self.authorized(node):self.reply(403);return
                    self.reply(200,canonical(broker.poll(node)));return
                result=broker.request(node,path)
                self.reply(*(result or (503,b'')))
            except ValueError:self.reply(400)
        def authorized(self,node):
            return hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+tokens[node])
        def do_POST(self):
            try:
                node,path=self.route()
                if path!='/complete' or not self.authorized(node):self.reply(403);return
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=WIRE:raise ValueError('length')
                obj=json.loads(self.rfile.read(n));data=base64.b64decode(obj['data'],validate=True)
                self.reply(200 if broker.complete(node,obj['id'],obj['status'],data) else 404)
            except (ValueError,KeyError,TypeError):self.reply(400)
        def setup(self):
            super().setup();self.connection.settimeout(10)
    with ThreadingHTTPServer((host,port),Handler) as s:
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_2;ctx.load_cert_chain(cert,key)
        s.socket=ctx.wrap_socket(s.socket,server_side=True);s.serve_forever()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--tokens',required=True);p.add_argument('--cert',required=True);p.add_argument('--key',required=True);p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=8443);a=p.parse_args()
    with open(a.tokens) as fp:tokens=json.load(fp)
    if not isinstance(tokens,dict) or not tokens or not all(valid_hash(k) and isinstance(v,str) and len(v)>=32 and v.isascii() for k,v in tokens.items()):p.error('invalid tokens')
    serve(tokens,a.host,a.port,a.cert,a.key)
