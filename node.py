"""Run a serving node and selective replication worker together."""
import argparse,json,threading,ssl
from contextlib import ExitStack
from vault import Vault,server
from placement import identity
from network import cycle
from discovery import Discovery
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',default='data');p.add_argument('--quota',type=int,default=10*1024**3)
    p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=8080)
    p.add_argument('--replicas',type=int,default=5);p.add_argument('--interval',type=float,default=30)
    p.add_argument('--discover-lan',action='store_true',help='Trust unauthenticated LAN advertisements')
    p.add_argument('--pins',help='JSON file mapping trusted peer URLs to SHA256 public key fingerprints')
    p.add_argument('--tls-cert');p.add_argument('--tls-key');p.add_argument('--secure',action='store_true')
    p.add_argument('peers',nargs='*');a=p.parse_args()
    pins=None
    if a.pins:
        with open(a.pins) as fp:pins=json.load(fp)
        if not isinstance(pins,dict) or not all(isinstance(k,str) and isinstance(v,str) and len(v)==64 for k,v in pins.items()):p.error('invalid pins')
    if a.quota<0 or a.replicas<1 or a.interval<=0 or not 1<=a.port<=65535:p.error('invalid settings')
    if a.discover_lan and a.host!='0.0.0.0':p.error('LAN discovery requires explicit --host 0.0.0.0')
    if bool(a.tls_cert)!=bool(a.tls_key):p.error('TLS requires certificate and key')
    if a.secure and (not a.tls_cert or pins is None or a.discover_lan or any(not u.startswith('https://') or u not in pins for u in a.peers)):p.error('secure mode requires TLS, pinned HTTPS peers and no unsigned discovery')
    v=Vault(a.root,a.quota)
    with ExitStack() as stack:
        s=stack.enter_context(server(v,a.host,a.port))
        if a.tls_cert:
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_2
            ctx.load_cert_chain(a.tls_cert,a.tls_key);s.socket=ctx.wrap_socket(s.socket,server_side=True)
        t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
        stack.callback(t.join);stack.callback(s.shutdown)
        d=stack.enter_context(Discovery(identity(v),a.port)) if a.discover_lan else None
        try:
            while True:
                peers=sorted(set(a.peers+(d.registry.urls() if d else [])))
                print(json.dumps(cycle(v,peers,a.replicas,pins=pins)),flush=True)
                threading.Event().wait(a.interval)
        except KeyboardInterrupt:pass
if __name__=='__main__':main()
