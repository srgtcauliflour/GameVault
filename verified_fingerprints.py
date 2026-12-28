"""Locally reconstructed binary fingerprints, independent of reference claims."""
import json,tempfile
from pathlib import Path
from vault import canonical
from identification import identify
def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS verified_fingerprints(sha256 TEXT PRIMARY KEY, body TEXT NOT NULL)')
def verify(v,record):
    with tempfile.TemporaryDirectory(dir=v.root) as d:
        path=Path(d)/'binary'
        v.restore(record,path)
        f=identify(path)
    if f['sha256']!=record['file']['sha256'] or f['size']!=record['file']['size']:raise ValueError('binary mismatch')
    with v.conn() as c:
        init(c)
        c.execute('INSERT OR REPLACE INTO verified_fingerprints VALUES (?,?)',(f['sha256'],canonical(f).decode()))
    return f
def cached(v,h,size):
    with v.conn() as c:
        init(c)
        row=c.execute('SELECT body FROM verified_fingerprints WHERE sha256=?',(h,)).fetchone()
    if row:
        f=json.loads(row[0])
        if f['sha256']==h and f['size']==size:return f
    return None
