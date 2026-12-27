"""Deterministic placement model, not a transport or ledger integration test."""
import argparse,hashlib,json,random
from placement import plan

def simulate(count,segments=64,seed=27):
    rng=random.Random(seed);sizes={hashlib.sha256(str(i).encode()).hexdigest():1 for i in range(segments)}
    nodes=[dict(id=str(i),free=rng.randint(segments//2,segments*2),held={}) for i in range(count)]
    nodes[0]['held']=dict(sizes);nodes[0]['free']=segments
    def repair(group):
        available={h for n in group for h in n['held']};p=plan({h:sizes[h] for h in available},group,5)
        for n in group:
            for h in p['assignments'][n['id']]:n['held'][h]=sizes[h]
            n['free']=p['free'][n['id']]
    def measure(group):
        copies=dict.fromkeys(sizes,0)
        for n in group:
            for h in n['held']:copies[h]+=1
        return dict(available=sum(c>0 for c in copies.values()),at_target=sum(c>=5 for c in copies.values()),minimum=min(copies.values()))
    repair(nodes);initial=measure(nodes)
    offline=set(rng.sample(range(count),count*3//10));online=[n for i,n in enumerate(nodes) if i not in offline]
    outage=measure(online);repair(online);repaired=measure(online)
    lost=rng.sample(nodes,count//5)
    for n in lost:n['free']+=sum(n['held'].values());n['held'].clear()
    erased=measure(nodes);repair(nodes);recovered=measure(nodes)
    halves=[nodes[::2],nodes[1::2]];split=[measure(g) for g in halves]
    for g in halves:repair(g)
    repair(nodes);merged=measure(nodes)
    return dict(nodes=count,segments=segments,seed=seed,initial=initial,outage=outage,outage_repaired=repaired,erased=erased,recovered=recovered,partition=split,rejoined=merged,archive_used=False)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--nodes',nargs='+',type=int,default=[10,100,1000,10000]);p.add_argument('--segments',type=int,default=64);p.add_argument('--seed',type=int,default=27);a=p.parse_args()
    if min(a.nodes)<2 or a.segments<2:p.error('minimum two nodes and segments')
    print(json.dumps([simulate(n,a.segments,a.seed) for n in a.nodes],indent=2))
