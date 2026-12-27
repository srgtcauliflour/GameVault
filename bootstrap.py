"""Bootstrap archive planning and conservative retirement readiness assessment."""
import argparse,json
from vault import Vault,valid_hash,canonical,H
from repair import manifest_sizes
def plan(sizes,capacity=500*1024**2):
    if type(capacity) is not int or capacity<1:raise ValueError('capacity')
    if any(not valid_hash(h) or type(s) is not int or not 0<s<=capacity for h,s in sizes.items()):raise ValueError('invalid segment or capacity')
    groups={}
    for h,s in sorted(sizes.items()):groups.setdefault(h[0],{})[h]=s
    result=[]
    def split(prefix,items):
        total=sum(items.values())
        if total<=capacity:
            result.append(dict(prefix=prefix,segments=len(items),bytes=total));return
        children={}
        for h,s in items.items():children.setdefault(h[len(prefix)],{})[h]=s
        for c,child in sorted(children.items()):split(prefix+c,child)
    for prefix,items in sorted(groups.items()):split(prefix,items)
    return result
def readiness(samples,ledger_hash,segments,now,target=1000,days=30,interval=300,replicas=10):
    """Evaluate externally collected observations; never delete or disable archives."""
    if not valid_hash(ledger_hash) or type(segments) is not int or segments<1 or min(target,days,interval,replicas)<1:raise ValueError('invalid policy')
    start=now-days*86400
    rows=sorted((s for s in samples if start-interval<=s['time']<=now),key=lambda s:s['time'])
    reasons=[]
    if any(s.get('eligible_evidence') is False for s in rows):reasons.append('local observations are not retirement evidence')
    if not rows or rows[0]['time']>start or now-rows[-1]['time']>interval or any(b['time']-a['time']>interval for a,b in zip(rows,rows[1:])):reasons.append('incomplete observation window')
    if any(type(s.get('active')) is not int or s['active']<target for s in rows):reasons.append('active identity threshold not sustained')
    if not rows or any(s.get('ledger')!=ledger_hash or s.get('segments')!=segments or s.get('verified_at_target')!=segments or s.get('replicas',0)<replicas or s.get('archive_used') is not False for s in rows):reasons.append('independent full coverage not demonstrated')
    return dict(eligible_for_review=not reasons,reasons=reasons,observations=len(rows),target=target,days=days,replicas=replicas,automatic_retirement=False,evidence='operator supplied; not independently authenticated')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',default='data');p.add_argument('--capacity',type=int,default=500*1024**2);a=p.parse_args()
    v=Vault(a.root);sizes=manifest_sizes(v)
    print(json.dumps(dict(ledger=H(canonical(v.records())),partitions=plan(sizes,a.capacity),segments=len(sizes),bytes=sum(sizes.values())),indent=2))
