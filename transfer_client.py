"""Pinned HTTPS session client. Verified chunks remain in the vault across retries."""
import json,urllib.request
from urllib.parse import urlsplit
from peer import NoRedirect,fetch
from auth import challenge
from version_negotiation import check
from transfer_transport import sign
from vault import canonical,CHUNK,H,valid_hash
class TransferClient:
    def __init__(self,v,url,pin,record,tls_context=None):
        u=urlsplit(url)
        if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ('','/'):raise ValueError('HTTPS origin required')
        self.v=v;self.url=url.rstrip('/');self.pin=pin;self.record=record;self.token=None;self.tls_context=tls_context
    def request(self,action,chunk='',limit=8192):
        body=sign(self.v,action,self.record,self.token or '',chunk)
        req=urllib.request.Request(self.url+'/api/transfer',data=canonical(body),headers={'Content-Type':'application/json'})
        with urllib.request.build_opener(NoRedirect(),urllib.request.HTTPSHandler(context=self.tls_context)).open(req,timeout=15) as response:data=response.read(limit+1)
        if len(data)>limit:raise ValueError('transfer response too large')
        return data
    def __enter__(self):
        nonce=challenge()
        check(json.loads(fetch(self.url,'/api/version?nonce='+nonce,65536,tls_context=self.tls_context)),nonce,self.pin)
        token=json.loads(self.request('begin'))['token']
        if not valid_hash(token):raise ValueError('session token')
        self.token=token
        return self
    def chunk(self,h,size):
        if self.token is None:raise ValueError('session not open')
        data=self.request('chunk',h,CHUNK)
        if len(data)!=size or H(data)!=h:raise ValueError('invalid segment')
        return data
    def __exit__(self,*args):
        if self.token is not None:
            try:self.request('close')
            except (OSError,ValueError,TypeError,KeyError):pass
            finally:self.token=None

class SegmentPool:
    """Reuse record-scoped sessions within one replication or audit cycle."""
    def __init__(self,v,pins,max_sessions=16):
        from collections import OrderedDict
        if type(max_sessions) is not int or not 1<=max_sessions<=64:raise ValueError('session pool capacity')
        self.v=v;self.pins=pins;self.max_sessions=max_sessions;self.clients=OrderedDict();self.records={}
        from manifests import segments
        for r in v.records():
            for h,size in segments(r):self.records.setdefault(h,[]).append((r['id'],size))
    def get(self,url,h,size):
        for rid,n in self.records.get(h,[]):
            if n!=size:continue
            try:
                k=(url,rid)
                if k not in self.clients:
                    if len(self.clients)>=self.max_sessions:
                        _,old=self.clients.popitem(last=False);old.__exit__(None,None,None)
                    self.clients[k]=TransferClient(self.v,url,self.pins[url],rid).__enter__()
                self.clients.move_to_end(k)
                return self.clients[k].chunk(h,size)
            except (OSError,ValueError,TypeError,KeyError):
                old=self.clients.pop((url,rid),None)
                if old:old.__exit__(None,None,None)
                continue
        raise ValueError('no authorized segment source')
    def close(self):
        while self.clients:
            _,client=self.clients.popitem();client.__exit__(None,None,None)
