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

def reconcile(store,budget=128,after=None):
    """Explicit verified recovery; preserve incomplete frames and existing valid copies."""
    import os
    from packed_store import sync_directory
    if type(budget) is not int or not 1<=budget<=4096:raise ValueError('budget')
    automatic=after is None
    if not automatic and (type(after) is not int or not -1<=after<2**63):raise ValueError('cursor')
    result=dict(recovered=0,already_present=0,blocked=0,after=after)
    with storage_lock(store.v.root/'packs.lock'):
        with store.v.conn() as c:
            c.execute('CREATE TABLE IF NOT EXISTS pack_append_intent(pack INTEGER PRIMARY KEY,offset INTEGER NOT NULL,hash TEXT NOT NULL,size INTEGER NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS pack_append_cursor(slot INTEGER PRIMARY KEY,pack INTEGER NOT NULL)')
            if automatic:
                row=c.execute('SELECT pack FROM pack_append_cursor WHERE slot=1').fetchone()
                after=row[0] if row else -1
            rows=c.execute('SELECT pack,offset,hash,size FROM pack_append_intent WHERE pack>? ORDER BY pack LIMIT ?',(after,budget)).fetchall()
            if automatic and not rows:
                rows=c.execute('SELECT pack,offset,hash,size FROM pack_append_intent ORDER BY pack LIMIT ?',(budget,)).fetchall()
            result['after']=after
            for n,offset,h,size in rows:
                result['after']=n
                try:
                    if store.reserved(n) or store.path(n).with_suffix('.retired').exists():raise ValueError('retired pack')
                    if store.path(n).stat().st_size!=offset+HEADER.size+size:raise ValueError('unexpected tail')
                    store.read_indexed(h,n,offset+HEADER.size,size)
                    with store.path(n).open('r+b') as f:os.fsync(f.fileno())
                    sync_directory(store.root)
                except (OSError,ValueError):
                    result['blocked']+=1;continue
                try:store._get_locked(h);present=True
                except (OSError,ValueError):present=False
                if not present:
                    c.execute('INSERT OR REPLACE INTO packed_segments VALUES (?,?,?,?)',(h,n,offset+HEADER.size,size))
                c.execute('DELETE FROM pack_append_intent WHERE pack=?',(n,))
                result['already_present' if present else 'recovered']+=1
            if automatic:
                c.execute('INSERT OR REPLACE INTO pack_append_cursor VALUES (1,?)',(result['after'] if rows else -1,))
    return result
