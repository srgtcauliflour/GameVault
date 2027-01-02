"""Opt-in segment interface for integration experiments, not active Vault routing."""
from packed_store import PackedStore
from packed_worker import PackedWorker
from pack_repair import repair
class PackedBackend:
    def __init__(self,v,limit=1024**3):
        self.store=PackedStore(v,limit)
    def get(self,h):return self.store.get(h)
    def put(self,h,b):return self.store.put(h,b)
    def audit_worker(self,interval=30,budget=64):return PackedWorker(self.store,interval,budget)
    def repair(self,peers,fetch_segment,stop,budget=64):
        return repair(self.store,peers,fetch_segment,stop,budget)
