"""Independent random replica loss model; no transport or repair."""
import random,json

def simulate(nodes=1000,segments=10000,trials=20,seed=28):
    if nodes<10 or segments<1 or trials<1:raise ValueError('invalid simulation size')
    rows=[]
    for rate in (10,25,50,75,90):
        losses={5:0,10:0};complete={5:0,10:0}
        for trial in range(trials):
            rng=random.Random(seed+trial)
            gone=set(rng.sample(range(nodes),nodes*rate//100));lost={5:0,10:0}
            for _ in range(segments):
                holders=rng.sample(range(nodes),10)
                for k in (5,10):lost[k]+=all(i in gone for i in holders[:k])
            for k in (5,10):losses[k]+=lost[k];complete[k]+=lost[k]==0
        rows.append(dict(departure_percent=rate,losses=losses,complete_trials=complete,segments_per_trial=segments,trials=trials))
    return dict(nodes=nodes,seed=seed,archive_used=False,rows=rows)
if __name__=='__main__':
    print(json.dumps(simulate(),indent=2))
