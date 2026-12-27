"""Bounded retry scheduling for explicitly trusted endpoints."""
import time
from vault import valid_hash
from directory import endpoint,entries,verify
class RetryPool:
    def __init__(self,base=5,maximum=300,clock=time.monotonic):
        if not 0<base<=maximum:raise ValueError('invalid retry bounds')
        self.base=base;self.maximum=maximum;self.clock=clock;self.state={}
    def ready(self,urls):
        urls=list(dict.fromkeys(urls))
        self.state={u:s for u,s in self.state.items() if u in urls}
        return [u for u in urls if self.state.get(u,(0,0))[1]<=self.clock()]
    def update(self,attempted,reachable):
        reachable=set(reachable)
        for u in attempted:
            if u in reachable:self.state.pop(u,None)
            else:
                n=min(20,self.state.get(u,(0,0))[0]+1)
                self.state[u]=(n,self.clock()+min(self.maximum,self.base*2**(n-1)))
def trusted_endpoints(v,pins,follow=False):
    result=dict(pins)
    if not follow:return result
    allowed={p for p in pins.values() if valid_hash(p)}
    for ad in entries(v):
        try:
            fp=verify(ad);url=endpoint(ad['url'])
            if fp in allowed and url not in result:result[url]=fp
        except (ValueError,TypeError,KeyError,AttributeError):continue
    return result
