"""Conservative copy-forward prototype. Originals are retained."""
import hashlib,os
from packed_store import HEADER,MAX_SEGMENT,sync_directory
from locking import storage_lock
from pack_capacity import measure

def compact(store,n,stop):
    if type(n) is not int or not 0<=n<2**63-1:raise ValueError('pack id')
    with storage_lock(store.v.root/'packs.lock'):
        source=store.path(n)
        with store.v.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            stats=measure(store,c)
            if stats['physical']+source.stat().st_size>store.v.quota:raise ValueError('compaction headroom')
            target=store.allocate(c,n+1)
            dest=store.path(target)
            rows={}
            with source.open('rb') as f,dest.open('xb') as out:
                while True:
                    if stop.is_set():raise InterruptedError('compaction cancelled')
                    header=f.read(HEADER.size)
                    if not header:break
                    if len(header)!=HEADER.size:raise ValueError('incomplete framing')
                    raw,size=HEADER.unpack(header)
                    if not 0<size<=MAX_SEGMENT:raise ValueError('invalid framing')
                    b=f.read(size)
                    if len(b)!=size:raise ValueError('incomplete record')
                    if hashlib.sha256(b).digest()!=raw:continue
                    h=raw.hex()
                    if h in rows:continue
                    offset=out.tell()+HEADER.size
                    out.write(header);out.write(b)
                    rows[h]=(h,target,offset,size)
                out.flush();os.fsync(out.fileno())
            sync_directory(store.root)
            with dest.open('rb') as f:
                for h,_,offset,size in rows.values():
                    f.seek(offset-HEADER.size)
                    if f.read(HEADER.size)!=HEADER.pack(bytes.fromhex(h),size) or hashlib.sha256(f.read(size)).hexdigest()!=h:raise ValueError('copy verification')
            for h,_,offset,size in rows.values():
                old=c.execute('SELECT pack FROM packed_segments WHERE hash=?',(h,)).fetchone()
                if old is None or old[0]==n:
                    c.execute('INSERT OR REPLACE INTO packed_segments VALUES (?,?,?,?)',(h,target,offset,size))
            c.execute('CREATE TABLE IF NOT EXISTS pack_compaction(source INTEGER,target INTEGER PRIMARY KEY,records INTEGER NOT NULL)')
            c.execute('INSERT INTO pack_compaction VALUES (?,?,?)',(n,target,len(rows)))
        return dict(source=n,target=target,records=len(rows),retired=False)
