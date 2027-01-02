"""Isolated experimental packed-only Vault for local integration tests."""
from vault import Vault,valid_hash
from packed_backend import PackedBackend
from packed_store import HEADER
from locking import storage_lock
from pack_capacity import measure

class PackedVault(Vault):
    storage_mode='packed'
    def __init__(self,root,quota=10*1024**3):
        super().__init__(root,quota)
        if any(self.chunks.iterdir()):raise ValueError('packed-only root must not contain loose data')
        self.backend=PackedBackend(self)
    def get(self,h):
        if not valid_hash(h):raise ValueError('invalid hash')
        return self.backend.get(h)
    def put(self,h,b):
        with storage_lock(self.root/'storage.lock'):
            self._put_locked(h,b)
    def _put_locked(self,h,b):
        self.backend.put(h,b)
    def _admit_staged(self,staged):
        from pack_capacity import inspect
        used=inspect(self.backend.store)['physical']
        extra=sum(p.stat().st_size+HEADER.size for p in staged.iterdir())
        if used+extra>self.quota:raise ValueError('packed batch quota exceeded')
    def inventory(self):
        store=self.backend.store
        with storage_lock(self.root/'packs.lock'):
            with self.conn() as c:
                stats=measure(store,c)
                rows=c.execute('SELECT hash,pack,offset,size FROM packed_segments ORDER BY pack,offset').fetchall()
            held={}
            for h,n,offset,size in rows:
                try:
                    if len(store.read_indexed(h,n,offset,size))==size:held[h]=size
                except (OSError,ValueError):pass
            return dict(held=held,free=max(0,self.quota-stats['physical']),physical=stats['physical'])
