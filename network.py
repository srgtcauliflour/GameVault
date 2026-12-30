"""Selective replication over explicitly configured trusted HTTP peers."""
import argparse,json,time
from vault import Vault,CHUNK,valid_hash
from placement import inventory,plan
from peer import fetch

LIMIT=16*1024**2
def validate_inventory(n):
    if not isinstance(n,dict) or not isinstance(n.get('id'),str) or not 1<=len(n['id'])<=128:raise ValueError('node id')
    if type(n.get('free')) is not int or not 0<=n['free']<=2**63-1:raise ValueError('capacity')
    if not isinstance(n.get('held'),dict) or not all(valid_hash(h) and type(s) is int and 0<s<=CHUNK for h,s in n['held'].items()):raise ValueError('inventory')
    return n

def cycle(v,peers,replicas=10,pins=None,populate=False,authenticated=False,background_audit=False):
    from chunk_inventory import refresh
    local=refresh(v,budget=0 if background_audit else None);nodes={local['id']:local};sources={};pending={};errors=[]
    reachable=[];fingerprints=set()
    for url in peers:
        try:
            if pins is not None:
                from inventory_exchange import remote_inventory
                if url not in pins:raise ValueError('untrusted peer URL')
                fp=pins[url]
                raw=remote_inventory(v,url,fp,fetch)
                if raw is None:
                    # Metadata synchronisation can progress while inventory catches up.
                    from ledger_sync import pull
                    pull(v,url,fp,fetch,pin=fp)
                    reachable.append(url);continue
                n=validate_inventory(raw)
            else:
                n=validate_inventory(json.loads(fetch(url,'/api/inventory',LIMIT)))
            if n['id'] in nodes or (pins is not None and fp in fingerprints):
                reachable.append(url);continue
            from ledger_sync import pull
            try:
                pull(v,url,fp if pins is not None else url,fetch,pin=fp if pins is not None else None)
            except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:errors.append('ledger pull: '+str(e))
            nodes[n['id']]=n;sources[n['id']]=url;reachable.append(url)
            if pins is not None:fingerprints.add(fp)
            try:
                from reconcile_scheduler import tick
                tick(v,url,fetch,pin=fp if pins is not None else None)
            except (OSError,ValueError,TypeError,KeyError) as e:errors.append('reconciliation: '+str(e))

        except (OSError,ValueError,TypeError,KeyError) as e:errors.append(str(e))
    from repair import repair_corrupt
    from transfer_client import SegmentPool
    pool=SegmentPool(v,pins) if authenticated else None
    try:
        return _replicate(v,nodes,sources,reachable,pending,errors,replicas,populate,pool)
    finally:
        if pool:pool.close()

def _replicate(v,nodes,sources,reachable,pending,errors,replicas,populate,pool):
    from repair import repair_corrupt,manifest_sizes
    from chunk_inventory import refresh
    chunks=manifest_sizes(v)
    local=refresh(v,budget=0);nodes[local['id']]=local
    repair=repair_corrupt(v,list(sources.values()),pool=pool,held=local['held'],sizes=chunks)
    if repair['repaired']:
        local=refresh(v,budget=0);nodes[local['id']]=local
    planned=plan(chunks,list(nodes.values()),replicas)
    fetched=[];failed=[]
    assigned=planned['assignments'][local['id']]
    if populate:
        from policy import contribution,population_candidates
        status=contribution(chunks,local['held'],v.quota)
        available={h:s for i in sources for h,s in nodes[i]['held'].items() if chunks.get(h)==s}
        remaining=max(0,min(v.quota,status['catalogue_bytes'])-status['populated']-sum(chunks[h] for h in assigned))
        free=planned['free'][local['id']]
        selected=set(assigned)
        for h in population_candidates(chunks,local['held'],available):
            if remaining<=0:break
            if h in selected or chunks[h]>free:continue
            assigned.append(h);selected.add(h);remaining-=chunks[h];free-=chunks[h]
    for h in assigned:
        for i,url in sorted(sources.items()):
            if nodes[i]['held'].get(h)!=chunks[h]:continue
            try:
                b=pool.get(url,h,chunks[h]) if pool else fetch(url,'/chunks/'+h,CHUNK)
                if len(b)!=chunks[h]:raise ValueError('size mismatch')
                v.put(h,b);fetched.append(h);break
            except (OSError,ValueError) as e:errors.append(str(e))
        else:failed.append(h)
    nodes[local['id']]=refresh(v,budget=0)
    actual={h:replicas-sum(n['held'].get(h)==size for n in nodes.values()) for h,size in chunks.items()}
    return dict(reachable=reachable,repaired=repair['repaired'],repair_failed=repair['failed'],fetched=fetched,failed=failed,deficits={h:d for h,d in actual.items() if d>0},unresolved=list(pending),errors=errors)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',default='data');p.add_argument('--quota',type=int,default=10*1024**3);p.add_argument('--replicas',type=int,default=10);p.add_argument('--interval',type=float,default=30);p.add_argument('--once',action='store_true');p.add_argument('peers',nargs='+')
    a=p.parse_args()
    if min(a.replicas,a.interval)<=0 or a.quota<0:p.error('invalid settings')
    v=Vault(a.root,a.quota)
    while True:
        print(json.dumps(cycle(v,a.peers,a.replicas)),flush=True)
        if a.once:break
        time.sleep(a.interval)
