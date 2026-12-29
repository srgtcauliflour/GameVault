"""Stat-keyed verification cache with bounded periodic scrubbing.
Cache is advisory; actual reads still verify SHA-256.
"""
import time
from vault import valid_hash,CHUNK
SCRUB_AGE=86400
SCRUB_BUDGET=256
MAX_SCRUB_BUDGET=4096
def adaptive_budget(total,due):
    return min(due,MAX_SCRUB_BUDGET,max(SCRUB_BUDGET,(total+2879)//2880,(due+119)//120))
def stamp(s):
    return (s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_ino,s.st_dev)
def scan(v,now=None,budget=None):
    if budget is not None and (type(budget) is not int or budget<0):raise ValueError('budget')
    now=int(time.time()) if now is None else now
    with v.conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS storage_audit(hash TEXT PRIMARY KEY,size INTEGER,mtime INTEGER,ctime INTEGER,inode TEXT,device TEXT,verified INTEGER)')
        old={r[0]:r[1:] for r in c.execute('SELECT * FROM storage_audit')}
    held={};used=0;seen=set();updates=[];remove=set();due=[]
    def verify(p,s):
        h=p.name
        try:
            if not 0<s.st_size<=CHUNK:raise ValueError('size')
            b=v.get(h)
            if stamp(p.stat())!=stamp(s) or len(b)!=s.st_size:raise ValueError('changed during audit')
            held[h]=len(b)
            updates.append((h,s.st_size,s.st_mtime_ns,s.st_ctime_ns,str(s.st_ino),str(s.st_dev),now))
        except (OSError,ValueError):
            held.pop(h,None);remove.add(h)
    for p in v.chunks.iterdir():
        if not valid_hash(p.name):continue
        h=p.name;seen.add(h)
        try:s=p.stat()
        except OSError:remove.add(h);continue
        used+=s.st_size
        prev=old.get(h)
        signature=(s.st_size,s.st_mtime_ns,s.st_ctime_ns,str(s.st_ino),str(s.st_dev))
        if prev and prev[:5]==signature and 0<s.st_size<=CHUNK:
            held[h]=s.st_size
            if prev[5]>now or now-prev[5]>=SCRUB_AGE:due.append((prev[5],h,p,s))
        else:verify(p,s)
    if budget is None:budget=adaptive_budget(len(held),len(due))
    for _,h,p,s in sorted(due,key=lambda x:(x[0],x[1]))[:budget]:verify(p,s)
    remove.update(old.keys()-seen)
    with v.conn() as c:
        c.execute('BEGIN IMMEDIATE')
        c.executemany('DELETE FROM storage_audit WHERE hash=?',((h,) for h in remove))
        c.executemany('INSERT OR REPLACE INTO storage_audit VALUES (?,?,?,?,?,?,?)',updates)
    return held,used
