"""Verified retirement eligibility and reversible quarantine; no destructive deletion."""
import hashlib,os
from packed_store import HEADER,MAX_SEGMENT,sync_directory
from locking import storage_lock
def retire(store,n,stop):
    with storage_lock(store.v.root/'packs.lock'):
        source=store.path(n)
        quarantine=source.with_suffix('.retired')
        with store.v.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT 1 FROM pack_compaction WHERE source=?',(n,)).fetchone():raise ValueError('not compacted')
            if c.execute('SELECT 1 FROM packed_segments WHERE pack=?',(n,)).fetchone():raise ValueError('live index references')
            if quarantine.exists():raise ValueError('already quarantined')
            with source.open('rb') as f:
                while True:
                    if stop.is_set():raise InterruptedError('retirement cancelled')
                    header=f.read(HEADER.size)
                    if not header:break
                    if len(header)!=HEADER.size:raise ValueError('framing')
                    raw,size=HEADER.unpack(header)
                    if not 0<size<=MAX_SEGMENT:raise ValueError('framing')
                    b=f.read(size)
                    if len(b)!=size:raise ValueError('framing')
                    if hashlib.sha256(b).digest()==raw and store._get_locked(raw.hex())!=b:raise ValueError('replacement')
            c.execute('CREATE TABLE IF NOT EXISTS pack_retirement(pack INTEGER PRIMARY KEY,status TEXT NOT NULL)')
            c.execute("INSERT OR REPLACE INTO pack_retirement VALUES (?,'prepared')",(n,))
        os.replace(source,quarantine)
        sync_directory(store.root)
        with store.v.conn() as c:c.execute("UPDATE pack_retirement SET status='quarantined' WHERE pack=?",(n,))
        return quarantine

def reconcile(store,budget=256):
    """Conservatively roll back interrupted renames; never delete a file."""
    if type(budget) is not int or not 1<=budget<=4096:raise ValueError('budget')
    result=dict(restored=0,reset=0,blocked=0)
    with storage_lock(store.v.root/'packs.lock'):
        with store.v.conn() as c:
            c.execute('CREATE TABLE IF NOT EXISTS pack_retirement(pack INTEGER PRIMARY KEY,status TEXT NOT NULL)')
            rows=c.execute("SELECT pack FROM pack_retirement WHERE status='prepared' ORDER BY pack LIMIT ?",(budget,)).fetchall()
            for (n,) in rows:
                source=store.path(n);q=source.with_suffix('.retired')
                if q.exists() and not source.exists():
                    os.replace(q,source);sync_directory(store.root);result['restored']+=1
                elif source.exists() and not q.exists():result['reset']+=1
                else:
                    result['blocked']+=1
                    c.execute("UPDATE pack_retirement SET status='blocked' WHERE pack=?",(n,))
                    continue
                c.execute("UPDATE pack_retirement SET status='rolled-back' WHERE pack=?",(n,))
    return result
