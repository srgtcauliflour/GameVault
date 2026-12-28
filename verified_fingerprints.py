"""Locally reconstructed binary fingerprints, independent of reference claims."""
import json
from vault import canonical
from identification import fingerprint_blocks
from manifests import segments
def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS verified_fingerprints(sha256 TEXT PRIMARY KEY, body TEXT NOT NULL)')
def verify(v,record):
    def blocks():
        for h,n in segments(record):
            b=v.get(h)
            if len(b)!=n:raise ValueError('segment size')
            yield b
    f=fingerprint_blocks(blocks())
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
