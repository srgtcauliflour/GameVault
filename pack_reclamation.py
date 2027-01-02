"""Read-only reclamation preflight. Never removes preservation files."""
import hashlib
from packed_store import HEADER,MAX_SEGMENT
from locking import storage_lock

def preflight(store,n,stop):
    if type(n) is not int or not 0<=n<2**63-1:raise ValueError('pack id')
    with storage_lock(store.v.root/'packs.lock'):
        source=store.path(n);q=source.with_suffix('.retired')
        with store.v.conn() as c:
            row=c.execute('SELECT status FROM pack_retirement WHERE pack=?',(n,)).fetchone()
            if row!=('quarantined',) or source.exists() or not q.is_file() or q.is_symlink():raise ValueError('not exclusively quarantined')
            if c.execute('SELECT 1 FROM packed_segments WHERE pack=?',(n,)).fetchone():raise ValueError('live references')
        count=0;size=0
        with q.open('rb') as f:
            while True:
                if stop.is_set():raise InterruptedError('preflight cancelled')
                header=f.read(HEADER.size)
                if not header:break
                if len(header)!=HEADER.size:raise ValueError('framing')
                raw,length=HEADER.unpack(header)
                if not 0<length<=MAX_SEGMENT:raise ValueError('framing')
                b=f.read(length)
                if len(b)!=length or hashlib.sha256(b).digest()!=raw:raise ValueError('corrupt quarantine')
                if store._get_locked(raw.hex())!=b:raise ValueError('replacement mismatch')
                count+=1;size+=HEADER.size+length
        return dict(pack=n,records=count,reclaimable_bytes=size,deleted=False)
