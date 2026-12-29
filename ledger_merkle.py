"""Persistent fixed-depth Merkle prefix summaries over immutable IDs."""
import hashlib
DEPTH=4
def hash_ids(ids):
    h=hashlib.sha256(b'GameVault/record-set/v1\x00')
    for rid in ids:h.update(bytes.fromhex(rid))
    return h.hexdigest()
def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS merkle_cache(prefix TEXT PRIMARY KEY,count INTEGER NOT NULL,digest TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS merkle_dirty(prefix TEXT PRIMARY KEY)')
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='merkle_insert'").fetchone():
        c.execute("CREATE TRIGGER merkle_insert AFTER INSERT ON records BEGIN INSERT OR IGNORE INTO merkle_dirty VALUES(substr(new.id,1,4)); END")
        c.execute("CREATE TRIGGER merkle_delete AFTER DELETE ON records BEGIN INSERT OR IGNORE INTO merkle_dirty VALUES(substr(old.id,1,4)); END")
        c.execute('INSERT OR IGNORE INTO merkle_dirty SELECT DISTINCT substr(id,1,4) FROM records')
def leaf(c,p):
    ids=[r[0] for r in c.execute('SELECT id FROM records WHERE id BETWEEN ? AND ? ORDER BY id',(p.ljust(64,'0'),p.ljust(64,'f')))]
    return len(ids),hash_ids(ids)
def branch(c,p):
    h=hashlib.sha256(b'GameVault/merkle-branch/v1\x00');count=0
    for child,n,d in c.execute('SELECT prefix,count,digest FROM merkle_cache WHERE length(prefix)=? AND prefix BETWEEN ? AND ? ORDER BY prefix',(len(p)+1,p+'0',p+'f')):
        if n:
            h.update(child[-1].encode());h.update(n.to_bytes(8,'big'));h.update(bytes.fromhex(d));count+=n
    return count,h.hexdigest()
def refresh(c):
    init(c)
    dirty=[r[0] for r in c.execute('SELECT prefix FROM merkle_dirty')]
    for p in dirty:
        c.execute('INSERT OR REPLACE INTO merkle_cache VALUES (?,?,?)',(p,*leaf(c,p)))
    for depth in range(DEPTH-1,-1,-1):
        for p in {x[:depth] for x in dirty} | ({''} if depth==0 and not c.execute("SELECT 1 FROM merkle_cache WHERE prefix=''").fetchone() else set()):
            c.execute('INSERT OR REPLACE INTO merkle_cache VALUES (?,?,?)',(p,*branch(c,p)))
    c.execute('DELETE FROM merkle_dirty')
def summary(v,prefix):
    from ledger_reconcile import bounds
    bounds(prefix)
    with v.conn() as c:
        c.execute('BEGIN IMMEDIATE');refresh(c)
        if len(prefix)>DEPTH:n,d=leaf(c,prefix)
        else:
            row=c.execute('SELECT count,digest FROM merkle_cache WHERE prefix=?',(prefix,)).fetchone()
            n,d=row if row else (leaf(c,prefix) if len(prefix)==DEPTH else branch(c,prefix))
    return dict(prefix=prefix,count=n,digest=d)
