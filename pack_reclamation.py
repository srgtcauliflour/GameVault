"""Experimental explicit reclamation; never scheduled automatically."""
import hashlib,time
from packed_store import HEADER,MAX_SEGMENT,sync_directory
from locking import storage_lock

def preflight(store,n,stop):
    if type(n) is not int or not 0<=n<2**63-1:raise ValueError('pack id')
    with storage_lock(store.v.root/'packs.lock'):
        return _preflight_locked(store,n,stop)

def _preflight_locked(store,n,stop):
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

def prepare(store,n,stop):
    """Persist a reservation and verified intent, but never unlink data."""
    if type(n) is not int or not 0<=n<2**63-1:raise ValueError('pack id')
    with storage_lock(store.v.root/'packs.lock'):
        result=_preflight_locked(store,n,stop)
        if stop.is_set():raise InterruptedError('prepare cancelled')
        store.reserve_id(n)
        with store.v.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('CREATE TABLE IF NOT EXISTS pack_purge_intent(pack INTEGER PRIMARY KEY,bytes INTEGER NOT NULL,created INTEGER NOT NULL,status TEXT NOT NULL)')
            c.execute("INSERT OR REPLACE INTO pack_purge_intent VALUES (?,?,?,'prepared')",(n,result['reclaimable_bytes'],int(time.time())))
            c.execute('CREATE TABLE IF NOT EXISTS pack_sequence(slot INTEGER PRIMARY KEY,next INTEGER NOT NULL)')
            c.execute('INSERT INTO pack_sequence VALUES (1,?) ON CONFLICT(slot) DO UPDATE SET next=max(next,excluded.next)',(n+1,))
        return dict(result,prepared=True)

def reconcile_intents(store,budget=256):
    """Invalidate interrupted approvals; never resume deletion automatically."""
    if type(budget) is not int or not 1<=budget<=4096:raise ValueError('budget')
    with storage_lock(store.v.root/'packs.lock'):
        with store.v.conn() as c:
            c.execute('CREATE TABLE IF NOT EXISTS pack_purge_intent(pack INTEGER PRIMARY KEY,bytes INTEGER NOT NULL,created INTEGER NOT NULL,status TEXT NOT NULL)')
            rows=c.execute("SELECT pack FROM pack_purge_intent WHERE status IN ('prepared','deleting') ORDER BY pack LIMIT ?",(budget,)).fetchall()
            for (n,) in rows:
                status='recheck' if store.path(n).with_suffix('.retired').is_file() and not store.path(n).exists() else 'blocked'
                c.execute('UPDATE pack_purge_intent SET status=? WHERE pack=?',(status,n))
            return len(rows)

def purge(store,n,stop,*,confirm=False):
    """Explicit experimental deletion; reverify under the same lock as unlink."""
    if confirm is not True:raise ValueError('explicit confirmation required')
    if type(n) is not int or not 0<=n<2**63-1:raise ValueError('pack id')
    with storage_lock(store.v.root/'packs.lock'):
        result=_preflight_locked(store,n,stop)
        q=store.path(n).with_suffix('.retired')
        with store.v.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT bytes,status FROM pack_purge_intent WHERE pack=?',(n,)).fetchone()
            if row!=(result['reclaimable_bytes'],'prepared'):raise ValueError('fresh preparation required')
            if not store.tombstone(n).is_file() or store.tombstone(n).is_symlink():raise ValueError('reservation missing')
            if stop.is_set():raise InterruptedError('purge cancelled')
            c.execute("UPDATE pack_purge_intent SET status='deleting' WHERE pack=?",(n,))
        q.unlink()
        durable=sync_directory(store.root)
        with store.v.conn() as c:
            c.execute("UPDATE pack_purge_intent SET status='deleted' WHERE pack=?",(n,))
            c.execute("UPDATE pack_retirement SET status='deleted' WHERE pack=?",(n,))
            from pack_capacity import measure
            capacity=measure(store,c)
        return dict(result,deleted=True,directory_synced=durable,capacity=capacity)
