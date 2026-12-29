"""Bounded, independently verified replica sampling and per-game health."""
import argparse,json,secrets
from vault import Vault,CHUNK,H
from peer import fetch
from network import validate_inventory,LIMIT
from auth import challenge,verify_inventory
from repair import manifest_sizes

def inspect(v,pins,budget=32,replicas=10,authenticated=False):
    if not 0<=budget<=4096 or replicas<1:raise ValueError('invalid audit settings')
    sizes=manifest_sizes(v);local=set();claims={h:set() for h in sizes};verified={h:set() for h in sizes};failed=[];candidates=[];seen=set()
    for h,size in sizes.items():
        try:
            if len(v.get(h))==size:local.add(h)
        except (OSError,ValueError):pass
    for url,pin in sorted(pins.items()):
        try:
            nonce=challenge()
            fp,raw=verify_inventory(json.loads(fetch(url,'/api/signed-inventory?nonce='+nonce,LIMIT)),nonce,pin)
            n=validate_inventory(raw)
            if fp in seen:continue
            seen.add(fp)
            for h,size in sizes.items():
                if n['held'].get(h)==size:
                    claims[h].add(fp);candidates.append((url,fp,h))
        except (OSError,ValueError,TypeError,KeyError) as e:failed.append(dict(peer=url,error=str(e)))
    secrets.SystemRandom().shuffle(candidates)
    from transfer_client import SegmentPool
    pool=SegmentPool(v,pins) if authenticated else None
    try:
        _sample(candidates[:budget],sizes,claims,verified,failed,pool)
    finally:
        if pool:pool.close()
    from auth import key
    from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
    own=H(key(v).public_key().public_bytes(Encoding.Raw,PublicFormat.Raw))
    counts={h:dict(advertised=len(claims[h]|({own} if h in local else set())),checked=len(verified[h]|({own} if h in local else set()))) for h in sizes}
    games=[]
    for r in v.records():
        hs=set(r['file']['chunks'])
        games.append(dict(id=r['id'],game=r['game'],segments=len(hs),unavailable=sum(counts[h]['advertised']==0 for h in hs),under_replicated=sum(counts[h]['advertised']<replicas for h in hs),unchecked=sum(counts[h]['checked']==0 for h in hs),checked_below_target=sum(counts[h]['checked']<replicas for h in hs)))
    return dict(target=replicas,remote_checks=min(budget,len(candidates)),segments=counts,games=games,failures=failed)

def _sample(candidates,sizes,claims,verified,failed,pool):
    for url,fp,h in candidates:
        try:
            b=pool.get(url,h,sizes[h]) if pool else fetch(url,'/chunks/'+h,CHUNK)
            if len(b)!=sizes[h] or H(b)!=h:raise ValueError('chunk integrity failure')
            verified[h].add(fp)
        except (OSError,ValueError) as e:
            claims[h].discard(fp);failed.append(dict(peer=url,chunk=h,error=str(e)))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',default='data');p.add_argument('--pins',required=True);p.add_argument('--budget',type=int,default=32);p.add_argument('--replicas',type=int,default=10);a=p.parse_args()
    with open(a.pins) as f:pins=json.load(f)
    print(json.dumps(inspect(Vault(a.root),pins,a.budget,a.replicas),indent=2))
