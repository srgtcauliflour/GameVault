"""Local, bounded authenticated participation observations; no global census."""
import argparse,json,time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from vault import Vault,valid_hash,H,canonical,CHUNK
from auth import challenge,verify_inventory,key
from network import validate_inventory,LIMIT
from peer import fetch
from repair import manifest_sizes
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat

def observe(v,pins,budget=32,workers=8,replicas=10):
    if not isinstance(pins,dict) or len(pins)>4096 or not 1<=workers<=16 or not 0<=budget<=4096 or replicas<1:raise ValueError('invalid observation limits')
    for url,fp in pins.items():
        u=urlsplit(url)
        if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment or not valid_hash(fp):raise ValueError('invalid pinned endpoint')
    started=int(time.time());records=v.records();ledger=H(canonical(records));sizes=manifest_sizes(v)
    own=H(key(v).public_key().public_bytes(Encoding.Raw,PublicFormat.Raw))
    def probe(item):
        url,pin=item
        try:
            nonce=challenge()
            fp,raw=verify_inventory(json.loads(fetch(url,'/api/signed-inventory?nonce='+nonce,LIMIT)),nonce,pin)
            return url,fp,validate_inventory(raw)
        except (OSError,ValueError,TypeError,KeyError,AttributeError):return None
    peers={};failed=0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for result in pool.map(probe,sorted(pins.items())):
            if result is None:failed+=1;continue
            url,fp,n=result
            if fp!=own:peers.setdefault(fp,(url,n))
    checked={h:set() for h in sizes}
    claims={h:0 for h in sizes}
    for h,size in sizes.items():
        for fp,(url,n) in peers.items():
            if n['held'].get(h)==size:claims[h]+=1
    # Prioritize least-replicated segments, then spread checks across identities.
    attempts=0
    for h in sorted(sizes,key=lambda h:(claims[h],h)):
        for fp,(url,n) in peers.items():
            if attempts>=budget:break
            if n['held'].get(h)!=sizes[h]:continue
            attempts+=1
            try:
                b=fetch(url,'/chunks/'+h,CHUNK)
                if len(b)==sizes[h] and H(b)==h:checked[h].add(fp)
            except (OSError,ValueError):pass
            if len(checked[h])>=replicas:break
        if attempts>=budget:break
    finished=int(time.time())
    stable=ledger==H(canonical(v.records()))
    return dict(started=started,time=finished,ledger=ledger,segments=len(sizes),active=len(peers),replicas=replicas,verified_at_target=sum(len(s)>=replicas for s in checked.values()),verified_any=sum(bool(s) for s in checked.values()),advertised_at_target=sum(n>=replicas for n in claims.values()),checks=attempts,failed_endpoints=failed,stable_snapshot=stable,archive_used=False,scope='local pinned remote identities; not simultaneous or global',eligible_evidence=False)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',default='data');p.add_argument('--pins',required=True);p.add_argument('--budget',type=int,default=32);p.add_argument('--workers',type=int,default=8);a=p.parse_args()
    with open(a.pins) as fp:pins=json.load(fp)
    print(json.dumps(observe(Vault(a.root),pins,a.budget,a.workers),indent=2))
