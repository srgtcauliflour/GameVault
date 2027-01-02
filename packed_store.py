"""Experimental append-only pack backend; not yet wired into Vault."""
import hashlib,os,struct
from pathlib import Path
from locking import storage_lock
HEADER=struct.Struct('>32sI')
MAX_SEGMENT=1024**2
def sync_directory(path):
    """Flush directory entries on POSIX; Windows lacks portable directory fsync."""
    if os.name=='nt':return False
    fd=os.open(path,os.O_RDONLY|getattr(os,'O_DIRECTORY',0))
    try:os.fsync(fd)
    finally:os.close(fd)
    return True
class PackedStore:
    def __init__(self,v,limit=1024**3):
        if type(limit) is not int or not HEADER.size+MAX_SEGMENT<=limit<=2**40:raise ValueError('pack limit')
        self.v=v;self.limit=limit;self.root=v.root/'packs';self.root.mkdir(exist_ok=True)
        with v.conn() as c:
            c.execute('CREATE TABLE IF NOT EXISTS packed_segments(hash TEXT PRIMARY KEY,pack INTEGER NOT NULL,offset INTEGER NOT NULL,size INTEGER NOT NULL)')
            c.execute('CREATE INDEX IF NOT EXISTS packed_segments_pack_end ON packed_segments(pack,offset+size)')
        from pack_retirement import reconcile
        self.recovery=reconcile(self)
        from pack_reclamation import reconcile_intents
        self.purge_recovery=reconcile_intents(self)
        from pack_append_recovery import reconcile as reconcile_appends
        self.append_recovery=reconcile_appends(self,budget=128)
    def allocate(self,c,start=0):
        c.execute('CREATE TABLE IF NOT EXISTS pack_sequence(slot INTEGER PRIMARY KEY,next INTEGER NOT NULL)')
        row=c.execute('SELECT next FROM pack_sequence WHERE slot=1').fetchone()
        n=max(start,row[0] if row else 0)
        c.execute('CREATE TABLE IF NOT EXISTS pack_append_intent(pack INTEGER PRIMARY KEY,offset INTEGER NOT NULL,hash TEXT NOT NULL,size INTEGER NOT NULL)')
        while self.occupied(n) or c.execute('SELECT 1 FROM pack_append_intent WHERE pack=?',(n,)).fetchone():n+=1
        if n>=2**63-1:raise ValueError('pack identifiers exhausted')
        c.execute('INSERT OR REPLACE INTO pack_sequence VALUES (1,?)',(n+1,))
        return n
    def path(self,n):return self.root/('%016x.pack'%n)
    def tombstone(self,n):
        return self.path(n).with_suffix('.reserved')
    def reserved(self,n):
        p=self.tombstone(n)
        return p.exists() or p.is_symlink()
    def occupied(self,n):
        return self.reserved(n) or self.path(n).exists() or self.path(n).with_suffix('.retired').exists()
    def reserve_id(self,n):
        """Caller holds packs.lock. Marker presence alone reserves the ID."""
        if type(n) is not int or not 0<=n<2**63-1:raise ValueError('pack id')
        p=self.tombstone(n)
        if not self.reserved(n):
            with p.open('xb') as f:
                f.write(b'GameVault reserved pack v1\n');f.flush();os.fsync(f.fileno())
        sync_directory(self.root)
        return p
    def get(self,h):
        with storage_lock(self.v.root/'packs.lock'):
            return self._get_locked(h)
    def _get_locked(self,h):
        with self.v.conn() as c:row=c.execute('SELECT pack,offset,size FROM packed_segments WHERE hash=?',(h,)).fetchone()
        if row is None:raise FileNotFoundError(h)
        return self.read_indexed(h,*row)
    def read_indexed(self,h,n,offset,size):
        # Caller holds packs.lock and supplies a current index row.
        if not 0<size<=MAX_SEGMENT or offset<HEADER.size:raise ValueError('index')
        with self.path(n).open('rb') as f:
            return self.read_frame(f,h,offset,size)
    @staticmethod
    def read_frame(f,h,offset,size):
        if not 0<size<=MAX_SEGMENT or offset<HEADER.size:raise ValueError('index')
        f.seek(offset-HEADER.size)
        frame=f.read(HEADER.size+size)
        if len(frame)!=HEADER.size+size or frame[:HEADER.size]!=HEADER.pack(bytes.fromhex(h),size):raise ValueError('corrupt packed frame')
        b=frame[HEADER.size:]
        if hashlib.sha256(b).hexdigest()!=h:raise ValueError('corrupt packed segment')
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
                reserved=c.execute('SELECT 1 FROM pack_purge_intent WHERE pack=?',(n,)).fetchone()
                c.execute('CREATE TABLE IF NOT EXISTS pack_append_intent(pack INTEGER PRIMARY KEY,offset INTEGER NOT NULL,hash TEXT NOT NULL,size INTEGER NOT NULL)')
                pending=c.execute('SELECT 1 FROM pack_append_intent WHERE pack=?',(n,)).fetchone()
                if pending or reserved or self.reserved(n) or p.with_suffix('.retired').exists() or actual!=end or actual+HEADER.size+len(b)>self.limit:
                    n=self.allocate(c,n+1)
                    p=self.path(n);actual=0
                c.execute('CREATE TABLE IF NOT EXISTS pack_append_intent(pack INTEGER PRIMARY KEY,offset INTEGER NOT NULL,hash TEXT NOT NULL,size INTEGER NOT NULL)')
                c.execute('INSERT OR REPLACE INTO pack_append_intent VALUES (?,?,?,?)',(n,actual,h,len(b)))
                c.commit()
                with p.open('ab') as f:
                    f.write(HEADER.pack(bytes.fromhex(h),len(b)));f.write(b);f.flush();os.fsync(f.fileno())
                sync_directory(self.root)
                c.execute('INSERT OR REPLACE INTO packed_segments VALUES (?,?,?,?)',(h,n,actual+HEADER.size,len(b)))
                c.execute('DELETE FROM pack_append_intent WHERE pack=?',(n,))
