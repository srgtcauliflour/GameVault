"""Inspect interrupted append intents without deleting preservation bytes."""
from locking import storage_lock
from packed_store import HEADER

def inspect(store,budget=128):
    if type(budget) is not int or not 1<=budget<=4096:raise ValueError('budget')
    with storage_lock(store.v.root/'packs.lock'):
        with store.v.conn() as c:
            c.execute('CREATE TABLE IF NOT EXISTS pack_append_intent(pack INTEGER PRIMARY KEY,offset INTEGER NOT NULL,hash TEXT NOT NULL,size INTEGER NOT NULL)')
            rows=c.execute('SELECT pack,offset,hash,size FROM pack_append_intent ORDER BY pack LIMIT ?',(budget,)).fetchall()
        result=[]
        for n,offset,h,size in rows:
            try:
                store.read_indexed(h,n,offset+HEADER.size,size);status='recoverable'
            except (OSError,ValueError):status='incomplete-or-corrupt'
            result.append(dict(pack=n,offset=offset,hash=h,size=size,status=status))
        return result
