"""Deterministic capacity-aware replica planning; no coordinator required.
All peers given the same inventory snapshot calculate the same plan.
No deletion or network trust is implied by a plan.
"""
import hashlib, sqlite3, uuid

def identity(vault):
    with vault.conn() as c:
        c.execute("CREATE TABLE IF NOT EXISTS identity (slot INTEGER PRIMARY KEY, id TEXT NOT NULL)")
        c.execute("INSERT OR IGNORE INTO identity VALUES (1,?)",(uuid.uuid4().hex,))
        return c.execute("SELECT id FROM identity WHERE slot=1").fetchone()[0]

def inventory(vault):
    if getattr(vault,'storage_mode','loose')=='packed':
        inv=vault.inventory()
        return dict(id=identity(vault),free=inv['free'],held=inv['held'])
    from vault import valid_hash
    held={}
    used=0
    for p in vault.chunks.iterdir():
        if not valid_hash(p.name):continue
        try:
            used+=p.stat().st_size
            held[p.name]=len(vault.get(p.name))
        except (OSError,ValueError):continue
    return dict(id=identity(vault),free=max(0,vault.quota-used),held=held)

def plan(chunks, nodes, replicas=10):
    if replicas<1:raise ValueError("replicas must be positive")
    by_id={n["id"]:n for n in nodes}
    if len(by_id)!=len(nodes):raise ValueError("duplicate node identity")
    free={i:max(0,n["free"]) for i,n in by_id.items()}
    assignments={i:[] for i in by_id}
    deficits={}
    for h,size in sorted(chunks.items()):
        if size<=0:raise ValueError("invalid chunk size")
        holders={i for i,n in by_id.items() if n["held"].get(h)==size}
        candidates=sorted((i for i in by_id if i not in holders),
            key=lambda i:hashlib.sha256((h+":"+i).encode()).digest(),reverse=True)
        for i in candidates:
            if len(holders)>=replicas:break
            if free[i]<size:continue
            free[i]-=size;assignments[i].append(h);holders.add(i)
        if len(holders)<replicas:deficits[h]=replicas-len(holders)
    return dict(assignments=assignments,deficits=deficits,free=free)
