import argparse,json,time,urllib.request
from urllib.parse import urlsplit
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        raise ValueError('peer redirects disabled')

from vault import Vault,CHUNK
def fetch(peer,path,limit,tls_context=None):
    u=urlsplit(peer)
    if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or u.query or u.fragment:raise ValueError('invalid peer URL')
    with urllib.request.build_opener(NoRedirect(),urllib.request.HTTPSHandler(context=tls_context)).open(peer.rstrip('/')+path,timeout=10) as r:
        data=r.read(limit+1)
    if len(data)>limit:raise ValueError('response too large')
    return data
def reconcile(vault,peers):
    known={r['id'] for r in vault.records()}
    pending,errors={},[]
    for peer in peers:
        try:
            for r in json.loads(fetch(peer,'/api/records',16*1024**2)):
                if r['id'] not in known:pending[r['id']]=r
        except (OSError,ValueError,TypeError,KeyError) as e:errors.append(str(e))
    while pending:
        progress=False
        for key,r in list(pending.items()):
            try:
                if not all(p in known for p in r['parents']):continue
                vault.accept(r);known.add(key)
            except (ValueError,TypeError,KeyError) as e:errors.append(str(e))
            del pending[key];progress=True
        if not progress:break
    missing=[]
    for h in sorted({h for r in vault.records() for h in r['file']['chunks']}):
        try:vault.get(h);continue
        except (OSError,ValueError):pass
        for peer in peers:
            try:vault.put(h,fetch(peer,'/chunks/'+h,CHUNK));break
            except (OSError,ValueError):continue
        else:missing.append(h)
    return dict(missing=missing,unresolved=list(pending),errors=errors)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',default='data');p.add_argument('--quota',type=int,default=10*1024**3);p.add_argument('--interval',type=float,default=30);p.add_argument('--once',action='store_true');p.add_argument('peers',nargs='+')
    a=p.parse_args()
    if a.interval<=0:p.error('interval must be positive')
    v=Vault(a.root,a.quota)
    while True:
        print(json.dumps(reconcile(v,a.peers)),flush=True)
        if a.once:break
        time.sleep(a.interval)
