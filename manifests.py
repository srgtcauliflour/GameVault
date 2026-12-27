"""Shared manifest validation for immutable fixed and variable records."""
from vault import CHUNK,valid_hash
def segments(record):
    f=record['file'];version=record['version']
    if type(version) is not int or version not in (1,2):raise ValueError('version')
    if not isinstance(f,dict) or not valid_hash(f.get('sha256')) or type(f.get('size')) is not int or f['size']<1:raise ValueError('manifest')
    if version==1:
        if set(f)!={'sha256','size','chunks'} or not isinstance(f['chunks'],list) or len(f['chunks'])!=(f['size']+CHUNK-1)//CHUNK or not all(map(valid_hash,f['chunks'])):raise ValueError('fixed manifest')
        return [(h,min(CHUNK,f['size']-i*CHUNK)) for i,h in enumerate(f['chunks'])]
    if set(f)!={'sha256','size','chunks','lengths','algorithm'} or f['algorithm']!='gear-v1':raise ValueError('variable manifest')
    hs=f['chunks'];ls=f['lengths']
    if not isinstance(hs,list) or not isinstance(ls,list) or not hs or len(hs)!=len(ls) or not all(map(valid_hash,hs)) or not all(type(n) is int and 0<n<=CHUNK for n in ls) or sum(ls)!=f['size'] or any(n<65536 for n in ls[:-1]):raise ValueError('segment lengths')
    sizes={}
    for h,n in zip(hs,ls):
        if h in sizes and sizes[h]!=n:raise ValueError('conflicting sizes')
        sizes[h]=n
    return list(zip(hs,ls))
