"""Verified retirement eligibility and reversible quarantine; no destructive deletion."""
import hashlib,os
from packed_store import HEADER,MAX_SEGMENT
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
        with store.v.conn() as c:c.execute("UPDATE pack_retirement SET status='quarantined' WHERE pack=?",(n,))
        return quarantine
