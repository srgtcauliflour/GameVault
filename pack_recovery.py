"""Resumable verified salvage into experimental packed index."""
import hashlib,re
from locking import storage_lock
from packed_store import HEADER,MAX_SEGMENT
def recover(store,stop,budget=256):
    if type(budget) is not int or not 1<=budget<=4096:raise ValueError('recovery budget')
    result=dict(checked=0,recovered=0,corrupt=0,blocked=0)
    with storage_lock(store.v.root/'packs.lock'):
        with store.v.conn() as c:
            c.execute('CREATE TABLE IF NOT EXISTS pack_recovery(pack INTEGER PRIMARY KEY,offset INTEGER NOT NULL,size INTEGER NOT NULL,mtime INTEGER NOT NULL,status TEXT NOT NULL)')
        for p in sorted(store.root.glob('*.pack')):
            if stop.is_set() or result['checked']>=budget:break
            if not re.fullmatch('[0-9a-f]{16}\\.pack',p.name):continue
            n=int(p.stem,16)
            if n>=2**63:continue
            s=p.stat()
            with store.v.conn() as c:
                row=c.execute('SELECT offset,size,mtime,status FROM pack_recovery WHERE pack=?',(n,)).fetchone()
                offset=row[0] if row and row[1:3]==(s.st_size,s.st_mtime_ns) else 0
                if row and row[1:3]==(s.st_size,s.st_mtime_ns) and row[3] in ('complete','blocked'):continue
                with p.open('rb') as f:
                    f.seek(offset)
                    status='pending'
                    while not stop.is_set() and result['checked']<budget:
                        start=f.tell()
                        header=f.read(HEADER.size)
                        if not header:status='complete';break
                        result['checked']+=1
                        if len(header)!=HEADER.size:
                            status='blocked';result['blocked']+=1;break
                        raw,size=HEADER.unpack(header)
                        if not 0<size<=MAX_SEGMENT:
                            status='blocked';result['blocked']+=1;break
                        b=f.read(size)
                        if len(b)!=size:
                            status='blocked';result['blocked']+=1;break
                        h=raw.hex()
                        if hashlib.sha256(b).digest()==raw:
                            try:store._get_locked(h)
                            except (FileNotFoundError,ValueError):
                                c.execute('INSERT OR REPLACE INTO packed_segments VALUES (?,?,?,?)',(h,n,start+HEADER.size,size))
                                result['recovered']+=1
                        else:result['corrupt']+=1
                        offset=f.tell()
                    if p.stat().st_size!=s.st_size or p.stat().st_mtime_ns!=s.st_mtime_ns:raise ValueError('pack changed during recovery')
                    c.execute('INSERT OR REPLACE INTO pack_recovery VALUES (?,?,?,?,?)',(n,offset,s.st_size,s.st_mtime_ns,status))
    return result

def reset_checkpoints(store):
    with storage_lock(store.v.root/'packs.lock'):
        with store.v.conn() as c:
            c.execute('DROP TABLE IF EXISTS pack_recovery')
