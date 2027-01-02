"""Isolated experimental packed-only Vault for local integration tests."""
import time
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
    def inventory(self,cache_age=0):
        if type(cache_age) is not int or not 0<=cache_age<=60:raise ValueError('cache age')
        store=self.backend.store
        with storage_lock(self.root/'packs.lock'):
            with self.conn() as c:stats=measure(store,c)
            return self._inventory_locked(store,stats,cache_age)
    def _inventory_locked(self,store,stats,cache_age):
        with self.conn() as c:
            rows=c.execute('SELECT hash,pack,offset,size FROM packed_segments ORDER BY pack,offset')
            held={};now=time.monotonic();previous=getattr(self,'_verified_packs',{});current={}
            from itertools import groupby
            for n,group in groupby(rows,key=lambda row:row[1]):
                entries=tuple(group)
                try:
                    st=store.path(n).stat()
                    stamp=(st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_ino,st.st_dev)
                except OSError:continue
                old=previous.get(n)
                if cache_age and old and old[0]==stamp and old[1]==entries and now-old[2]<cache_age:
                    current[n]=old;held.update(old[3]);continue
                verified={}
                for h,_,offset,size in entries:
                    try:
                        if len(store.read_indexed(h,n,offset,size))==size:verified[h]=size
                    except (OSError,ValueError):pass
                try:
                    st=store.path(n).stat()
                    if stamp!=(st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_ino,st.st_dev):continue
                except OSError:continue
                if cache_age:current[n]=(stamp,entries,now,verified)
                held.update(verified)
            self._verified_packs=current
            return dict(held=held,free=max(0,self.quota-stats['physical']),physical=stats['physical'])
