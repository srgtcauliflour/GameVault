"""Bounded diagnostic scan; not an authoritative inventory snapshot."""
from locking import storage_lock

def page(store,after='',budget=128):
    if type(budget) is not int or not 1<=budget<=4096:raise ValueError('budget')
    if after and (len(after)!=64 or any(c not in '0123456789abcdef' for c in after)):raise ValueError('cursor')
    with storage_lock(store.v.root/'packs.lock'):
        with store.v.conn() as c:
            rows=c.execute('SELECT hash,pack,offset,size FROM packed_segments WHERE hash>? ORDER BY hash LIMIT ?',(after,budget+1)).fetchall()
        verified={};corrupt=[]
        for h,n,offset,size in rows[:budget]:
            try:
                store.read_indexed(h,n,offset,size);verified[h]=size
            except (OSError,ValueError):corrupt.append(h)
        return dict(verified=verified,corrupt=corrupt,after=rows[min(len(rows),budget)-1][0] if rows else after,more=len(rows)>budget)
