"""Bounded repair of audited packed segments using caller-supplied transport."""
import hashlib,time
from packed_store import MAX_SEGMENT

def repair(store,peers,fetch_segment,stop,budget=64):
    if type(budget) is not int or not 1<=budget<=4096:raise ValueError('budget')
    with store.v.conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS pack_audit(hash TEXT PRIMARY KEY,verified INTEGER NOT NULL,status TEXT NOT NULL)')
        rows=c.execute("SELECT a.hash,p.size FROM pack_audit a JOIN packed_segments p ON p.hash=a.hash WHERE a.status='corrupt' ORDER BY a.verified,a.hash LIMIT ?",(budget,)).fetchall()
    result=dict(repaired=0,failed=0)
    for h,size in rows:
        if stop.is_set():break
        ok=False
        try:ok=len(store.get(h))==size
        except (OSError,ValueError):pass
        if not ok and 0<size<=MAX_SEGMENT:
            for peer in peers:
                if stop.is_set():break
                try:
                    b=fetch_segment(peer,h,size)
                    if len(b)!=size or hashlib.sha256(b).hexdigest()!=h:raise ValueError('replacement')
                    store.put(h,b)
                    ok=store.get(h)==b
                    if ok:break
                except (OSError,ValueError):continue
        with store.v.conn() as c:
            c.execute('UPDATE pack_audit SET status=?,verified=? WHERE hash=?',('verified' if ok else 'corrupt',int(time.time()),h))
        result['repaired' if ok else 'failed']+=1
    return result
