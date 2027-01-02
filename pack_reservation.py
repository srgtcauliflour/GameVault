"""Conservative batch admission calculator; no cached physical quota authority."""
from packed_store import HEADER,MAX_SEGMENT
from pack_capacity import physical_usage

def required_bytes(sizes):
    total=0
    for size in sizes:
        if type(size) is not int or not 0<size<=MAX_SEGMENT:raise ValueError('segment size')
        total+=HEADER.size+size
    return total

def preflight(store,sizes):
    """Caller holds packs.lock. Does not reserve across lock release."""
    physical,_=physical_usage(store)
    required=required_bytes(sizes)
    if physical+required>store.v.quota:raise ValueError('packed batch quota exceeded')
    return dict(physical=physical,required=required,remaining=store.v.quota-physical-required)
