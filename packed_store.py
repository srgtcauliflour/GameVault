"""Experimental append-only pack backend; not yet wired into Vault."""
import hashlib,os,struct
from pathlib import Path
from locking import storage_lock
HEADER=struct.Struct('>32sI')
MAX_SEGMENT=1024**2
class PackedStore:
    def __init__(self,v,limit=1024**3):
        if type(limit) is not int or not HEADER.size+MAX_SEGMENT<=limit<=2**40:raise ValueError('pack limit')
        self.v=v;self.limit=limit;self.root=v.root/'packs';self.root.mkdir(exist_ok=True)
        with v.conn() as c:
            c.execute('CREATE TABLE IF NOT EXISTS packed_segments(hash TEXT PRIMARY KEY,pack INTEGER NOT NULL,offset INTEGER NOT NULL,size INTEGER NOT NULL)')
    def path(self,n):return self.root/('%016x.pack'%n)
    def occupied(self,n):
        return self.path(n).exists() or self.path(n).with_suffix('.retired').exists()
    def get(self,h):
        with storage_lock(self.v.root/'packs.lock'):
            return self._get_locked(h)
    def _get_locked(self,h):
        with self.v.conn() as c:row=c.execute('SELECT pack,offset,size FROM packed_segments WHERE hash=?',(h,)).fetchone()
        if row is None:raise FileNotFoundError(h)
        n,offset,size=row
        if not 0<size<=MAX_SEGMENT or offset<HEADER.size:raise ValueError('index')
        with self.path(n).open('rb') as f:
            f.seek(offset-HEADER.size)
            header=f.read(HEADER.size);b=f.read(size)
        if header!=HEADER.pack(bytes.fromhex(h),size) or len(b)!=size or hashlib.sha256(b).hexdigest()!=h:raise ValueError('corrupt packed segment')
        return b
    def put(self,h,b):
        if not 0<len(b)<=MAX_SEGMENT or hashlib.sha256(b).hexdigest()!=h:raise ValueError('segment')
        with storage_lock(self.v.root/'packs.lock'):
            try:
                self._get_locked(h);return
            except (FileNotFoundError,ValueError):pass
            with self.v.conn() as c:
                c.execute('BEGIN IMMEDIATE')
                from pack_capacity import admit
                admit(self,c,len(b))
                n=c.execute('SELECT coalesce(max(pack),0) FROM packed_segments').fetchone()[0]
                p=self.path(n)
                # Never append behind an unindexed tail after an interrupted write.
                end=c.execute('SELECT coalesce(max(offset+size),0) FROM packed_segments WHERE pack=?',(n,)).fetchone()[0]
                actual=p.stat().st_size if p.exists() else 0
                if p.with_suffix('.retired').exists() or actual!=end or actual+HEADER.size+len(b)>self.limit:
                    n+=1
                    while self.occupied(n):n+=1
                    p=self.path(n);actual=0
                with p.open('ab') as f:
                    f.write(HEADER.pack(bytes.fromhex(h),len(b)));f.write(b);f.flush();os.fsync(f.fileno())
                c.execute('INSERT OR REPLACE INTO packed_segments VALUES (?,?,?,?)',(h,n,actual+HEADER.size,len(b)))
