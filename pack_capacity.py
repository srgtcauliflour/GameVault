"""Conservative physical accounting for experimental packed storage."""
import re,time
from packed_store import HEADER
from locking import storage_lock
def physical_usage(store):
    physical=0;files=0
    for p in store.root.iterdir():
        if re.fullmatch(r'[0-9a-f]{16}\.(pack|retired)',p.name):
            physical+=p.stat().st_size;files+=1
    return physical,files

def measure(store,c):
    physical,files=physical_usage(store)
    count,logical=c.execute('SELECT count(*),coalesce(sum(size),0) FROM packed_segments').fetchone()
    framed=logical+count*HEADER.size
    c.execute('CREATE TABLE IF NOT EXISTS pack_capacity(slot INTEGER PRIMARY KEY,physical INTEGER,logical INTEGER,records INTEGER,files INTEGER,checked INTEGER)')
    c.execute('INSERT OR REPLACE INTO pack_capacity VALUES (1,?,?,?,?,?)',(physical,logical,count,files,int(time.time())))
    return dict(physical=physical,logical=logical,records=count,files=files,unindexed_estimate=max(0,physical-framed),index_excess=max(0,framed-physical))
def inspect(store):
    with storage_lock(store.v.root/'packs.lock'):
        with store.v.conn() as c:return measure(store,c)
def admit_bytes(store,required):
    # All physical writers must hold packs.lock throughout admission and writing.
    if type(required) is not int or required<0:raise ValueError('required bytes')
    physical,_=physical_usage(store)
    if physical+required>store.v.quota:raise ValueError('packed quota exceeded')
    return physical

def admit(store,c,size):
    admit_bytes(store,HEADER.size+size)
def candidates(store):
    """Report only. Unindexed bytes may contain recoverable unique data."""
    with storage_lock(store.v.root/'packs.lock'):
        with store.v.conn() as c:
            live=dict(c.execute('SELECT pack,sum(size+?) FROM packed_segments GROUP BY pack',(HEADER.size,)))
            return [dict(pack=int(p.stem,16),physical=p.stat().st_size,indexed=live.get(int(p.stem,16),0)) for p in store.root.iterdir() if re.fullmatch(r'[0-9a-f]{16}\.pack',p.name) and int(p.stem,16)<2**63 and p.stat().st_size>live.get(int(p.stem,16),0)]
