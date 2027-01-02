"""Bounded indexed-segment audit for the experimental packed backend."""
import time
from locking import storage_lock

def step(store,stop,budget=64):
    if type(budget) is not int or not 1<=budget<=4096:raise ValueError('budget')
    with store.v.conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS pack_audit_cursor(slot INTEGER PRIMARY KEY,hash TEXT NOT NULL)')
        c.execute('CREATE TABLE IF NOT EXISTS pack_audit(hash TEXT PRIMARY KEY,verified INTEGER NOT NULL,status TEXT NOT NULL)')
        row=c.execute('SELECT hash FROM pack_audit_cursor WHERE slot=1').fetchone()
        rows=c.execute('SELECT hash FROM packed_segments WHERE hash>? ORDER BY hash LIMIT ?',(row[0] if row else '',budget)).fetchall()
        if not rows:
            c.execute("INSERT OR REPLACE INTO pack_audit_cursor VALUES (1,'')")
    result=dict(checked=0,corrupt=0,busy=False)
    deadline=time.monotonic()+1.0
    for (h,) in rows:
        if stop.is_set() or time.monotonic()>=deadline:break
        try:
            with storage_lock(store.v.root/'packs.lock',timeout=.1):
                try:store._get_locked(h);status='verified'
                except (OSError,ValueError):status='corrupt'
                with store.v.conn() as c:
                    c.execute('INSERT OR REPLACE INTO pack_audit VALUES (?,?,?)',(h,int(time.time()),status))
                    c.execute('INSERT OR REPLACE INTO pack_audit_cursor VALUES (1,?)',(h,))
                result['checked']+=1
                result['corrupt']+=int(status=='corrupt')
        except TimeoutError:
            result['busy']=True;break
    return result
