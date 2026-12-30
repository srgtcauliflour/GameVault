"""Local integrity audit and conservative repair without eviction."""
from vault import CHUNK
from peer import fetch

def manifest_sizes(v):
    sizes={}
    for r in v.records():
        from manifests import segments
        for h,size in segments(r):
            if h in sizes and sizes[h]!=size:raise ValueError('conflicting manifest sizes')
            sizes[h]=size
    return sizes

def audit(v):
    healthy=[];corrupt=[];absent=[]
    for h,size in manifest_sizes(v).items():
        try:
            if len(v.get(h))!=size:raise ValueError('size mismatch')
            healthy.append(h)
        except FileNotFoundError:absent.append(h)
        except (OSError,ValueError):corrupt.append(h)
    return dict(healthy=sorted(healthy),corrupt=sorted(corrupt),absent=sorted(absent))

def repair_corrupt(v,peers,pool=None,held=None,sizes=None):
    sizes=manifest_sizes(v) if sizes is None else sizes
    result=dict(repaired=[],failed=[])
    if held is None:
        candidates=audit(v)['corrupt']
    else:
        candidates=[]
        for h,size in sizes.items():
            if held.get(h)==size:continue
            try:
                if len(v.get(h))!=size:raise ValueError('size mismatch')
            except FileNotFoundError:continue
            except (OSError,ValueError):candidates.append(h)
    for h in candidates:
        for url in peers:
            try:
                b=pool.get(url,h,sizes[h]) if pool else fetch(url,'/chunks/'+h,CHUNK)
                if len(b)!=sizes[h]:raise ValueError('size mismatch')
                v.put(h,b);result['repaired'].append(h);break
            except (OSError,ValueError):continue
        else:result['failed'].append(h)
    return result
