"""Recoverable logical chunk-byte accounting. Caller holds storage lock."""
import time
from vault import valid_hash
MAX_AGE=60
def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS capacity_state(slot INTEGER PRIMARY KEY,used INTEGER NOT NULL,scanned INTEGER NOT NULL,dirty INTEGER NOT NULL)')
def reconcile(v,c):
    init(c)
    used=sum(p.stat().st_size for p in v.chunks.iterdir() if valid_hash(p.name))
    c.execute('INSERT OR REPLACE INTO capacity_state VALUES (1,?,?,0)',(used,int(time.time())))
    return used
def reserve(v,old,new):
    with v.conn() as c:
        c.execute('BEGIN IMMEDIATE');init(c)
        row=c.execute('SELECT used,scanned,dirty FROM capacity_state WHERE slot=1').fetchone()
        now=int(time.time())
        used=reconcile(v,c) if not row or row[2] or not 0<=now-row[1]<MAX_AGE or row[0]<old else row[0]
        projected=used-old+new
        if projected>v.quota:raise ValueError('quota exceeded')
        c.execute('UPDATE capacity_state SET used=?,dirty=1 WHERE slot=1',(projected,))
def finish(c):
    c.execute('UPDATE capacity_state SET dirty=0 WHERE slot=1')
