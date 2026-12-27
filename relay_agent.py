"""Outbound relay agent. Only exposes allowlisted GameVault data."""
import argparse,base64,json,time,urllib.request
from urllib.parse import urlsplit
from vault import Vault,canonical
from relay import allowed,MAX
from peer import NoRedirect
def respond(v,path):
    if not allowed(path):raise ValueError('path')
    if path.startswith('/chunks/'):return v.get(path[8:])
    if path=='/api/records':return canonical(v.records())
    if path=='/api/peers':
        from directory import entries
        return canonical(entries(v))
    if path=='/api/inventory':
        from placement import inventory
        return canonical(inventory(v))
    from auth import sign_inventory
    return canonical(sign_inventory(v,path.split('=',1)[1]))
def run(v,urls,token):
    opener=urllib.request.build_opener(NoRedirect())
    def call(url,path,data=None):
        req=urllib.request.Request(url.rstrip('/')+path,data=data,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
        with opener.open(req,timeout=10) as r:
            raw=r.read(4097)
            if len(raw)>4096:raise ValueError('relay control response too large')
            return raw
    while True:
        for url in urls:
            try:
                job=json.loads(call(url,'/poll'))
                if job is None:continue
                try:
                    data=respond(v,job['path'])
                    if len(data)>MAX:raise ValueError('response too large')
                    status=200
                except (OSError,ValueError):status=404;data=b''
                call(url,'/complete',canonical(dict(id=job['id'],status=status,data=base64.b64encode(data).decode())))
            except (OSError,ValueError,TypeError,KeyError):continue
        time.sleep(.25)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',default='data');p.add_argument('--quota',type=int,default=10*1024**3);p.add_argument('--token-file',required=True);p.add_argument('urls',nargs='+');a=p.parse_args()
    from pathlib import Path
    from vault import valid_hash
    for url in a.urls:
        u=urlsplit(url)
        if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment or not u.path.startswith('/node/') or not valid_hash(u.path[6:].rstrip('/')):p.error('HTTPS relay node URL required')
    token=Path(a.token_file).read_text().strip()
    if len(token)<32 or not token.isascii():p.error('invalid token')
    run(Vault(a.root,a.quota),a.urls,token)
