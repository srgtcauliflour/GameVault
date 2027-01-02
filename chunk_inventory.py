"""Verified inventory snapshots and bounded change journal."""
import secrets
from vault import valid_hash,CHUNK
MAX_ROWS=256
COMPACT_MIN_OBSOLETE=4096
def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS chunk_inventory(hash TEXT PRIMARY KEY,size INTEGER NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS chunk_changes(seq INTEGER PRIMARY KEY AUTOINCREMENT,hash TEXT NOT NULL,size INTEGER NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS chunk_inventory_epoch(slot INTEGER PRIMARY KEY,epoch TEXT NOT NULL)')
    c.execute('INSERT OR IGNORE INTO chunk_inventory_epoch VALUES (1,?)',(secrets.token_hex(32),))
def refresh(v,budget=None):
    from locking import storage_lock
    from placement import identity
    from storage_audit import scan
    with storage_lock(v.root/'storage.lock'):
        packed=getattr(v,'storage_mode','loose')=='packed'
        if packed:
            inv=v.inventory();held,used=inv['held'],inv['physical']
        else:held,used=scan(v,budget=budget)
        snapshot=dict(id=identity(v),free=max(0,v.quota-used),held=held)
        with v.conn() as c:
            c.execute('BEGIN IMMEDIATE');init(c)
            old=dict(c.execute('SELECT hash,size FROM chunk_inventory'))
            new=snapshot['held']
            for h in sorted(old.keys()-new.keys()):
                c.execute('DELETE FROM chunk_inventory WHERE hash=?',(h,))
                c.execute('INSERT INTO chunk_changes(hash,size) VALUES (?,0)',(h,))
            for h,n in sorted(new.items()):
                if old.get(h)==n:continue
                c.execute('INSERT OR REPLACE INTO chunk_inventory VALUES (?,?)',(h,n))
                c.execute('INSERT INTO chunk_changes(hash,size) VALUES (?,?)',(h,n))
            compact(c)
            from capacity import init as capacity_init
            capacity_init(c)
            import time
            c.execute('INSERT OR REPLACE INTO capacity_state VALUES (1,?,?,0)',(used,int(time.time())))
            c.execute('CREATE TABLE IF NOT EXISTS inventory_freshness(slot INTEGER PRIMARY KEY,scanned INTEGER NOT NULL,oldest INTEGER NOT NULL,verified INTEGER NOT NULL)')
            if packed:oldest,count=int(time.time()),len(held)
            else:oldest,count=c.execute('SELECT coalesce(min(verified),0),count(*) FROM storage_audit').fetchone()
            import time
            c.execute('INSERT OR REPLACE INTO inventory_freshness VALUES (1,?,?,?)',(int(time.time()),oldest,count))
        return snapshot
def page(v,epoch='',after=0):
    if type(after) is not int or not 0<=after<=2**63-1 or (epoch and not valid_hash(epoch)):raise ValueError('cursor')
    with v.conn() as c:
        c.execute('BEGIN IMMEDIATE');init(c)
        current=c.execute('SELECT epoch FROM chunk_inventory_epoch WHERE slot=1').fetchone()[0]
        tip=c.execute('SELECT coalesce(max(seq),0) FROM chunk_changes').fetchone()[0]
        if epoch!=current or after>tip:after=0
        rows=[list(r) for r in c.execute('SELECT seq,hash,size FROM chunk_changes WHERE seq>? ORDER BY seq LIMIT ?',(after,MAX_ROWS))]
        return dict(epoch=current,after=after,tip=tip,rows=rows,more=bool(rows and rows[-1][0]<tip))
def validate(p,epoch,after):
    if not isinstance(p,dict) or set(p)!={'epoch','after','tip','rows','more'} or not valid_hash(p['epoch']):raise ValueError('page')
    if type(p['after']) is not int or type(p['tip']) is not int or not 0<=p['after']<=p['tip']<=2**63-1:raise ValueError('bounds')
    if p['after']!=(after if epoch==p['epoch'] and after<=p['tip'] else 0):raise ValueError('cursor')
    if not isinstance(p['rows'],list) or len(p['rows'])>MAX_ROWS or type(p['more']) is not bool:raise ValueError('rows')
    last=p['after']
    for row in p['rows']:
        if not isinstance(row,list) or len(row)!=3:raise ValueError('row')
        seq,h,n=row
        if type(seq) is not int or seq!=last+1 or seq>p['tip'] or not valid_hash(h) or type(n) is not int or not 0<=n<=CHUNK:raise ValueError('change')
        last=seq
    if p['more']!=(last<p['tip']) or (p['more'] and not p['rows']):raise ValueError('continuation')
    return last

def compact(c,min_obsolete=COMPACT_MIN_OBSOLETE):
    """Caller holds write transaction. Rotate epoch and reseed contiguous journal."""
    if type(min_obsolete) is not int or min_obsolete<1:raise ValueError('threshold')
    live=c.execute('SELECT count(*) FROM chunk_inventory').fetchone()[0]
    history=c.execute('SELECT count(*) FROM chunk_changes').fetchone()[0]
    if history-live<max(min_obsolete,live):return False
    c.execute('DELETE FROM chunk_changes')
    c.execute("DELETE FROM sqlite_sequence WHERE name='chunk_changes'")
    c.execute('INSERT INTO chunk_changes(hash,size) SELECT hash,size FROM chunk_inventory ORDER BY hash')
    c.execute('UPDATE chunk_inventory_epoch SET epoch=? WHERE slot=1',(secrets.token_hex(32),))
    return True

def record_put(v,h,p,size,finish_reservation=False):
    """Called under storage lock after verified publication; reconciliation repairs crash gaps."""
    import time
    from storage_audit import stamp
    s=p.stat()
    if s.st_size!=size:raise ValueError('published size changed')
    with v.conn() as c:
        c.execute('BEGIN IMMEDIATE');init(c)
        c.execute('CREATE TABLE IF NOT EXISTS storage_audit(hash TEXT PRIMARY KEY,size INTEGER,mtime INTEGER,ctime INTEGER,inode TEXT,device TEXT,verified INTEGER)')
        c.execute('INSERT OR REPLACE INTO storage_audit VALUES (?,?,?,?,?,?,?)',(h,size,s.st_mtime_ns,s.st_ctime_ns,str(s.st_ino),str(s.st_dev),int(time.time())))
        old=c.execute('SELECT size FROM chunk_inventory WHERE hash=?',(h,)).fetchone()
        if old!=(size,):
            c.execute('INSERT OR REPLACE INTO chunk_inventory VALUES (?,?)',(h,size))
            c.execute('INSERT INTO chunk_changes(hash,size) VALUES (?,?)',(h,size))

        if finish_reservation:
            from capacity import finish
            finish(c)

def snapshot(v,max_age=60):
    """Use write-through index between bounded-age full reconciliations."""
    if getattr(v,'storage_mode','loose')=='packed':return refresh(v,budget=0)
    import time
    from placement import identity
    from locking import storage_lock
    from capacity import init as capacity_init
    if type(max_age) is not int or not 0<=max_age<=60:raise ValueError('snapshot age')
    with storage_lock(v.root/'storage.lock'):
        with v.conn() as c:
            c.execute('BEGIN IMMEDIATE');init(c);capacity_init(c)
            c.execute('CREATE TABLE IF NOT EXISTS inventory_freshness(slot INTEGER PRIMARY KEY,scanned INTEGER NOT NULL,oldest INTEGER NOT NULL,verified INTEGER NOT NULL)')
            fresh=c.execute('SELECT scanned FROM inventory_freshness WHERE slot=1').fetchone()
            capacity=c.execute('SELECT used,scanned,dirty FROM capacity_state WHERE slot=1').fetchone()
            now=int(time.time())
            if fresh and capacity and not capacity[2] and 0<=now-fresh[0]<max_age and 0<=now-capacity[1]<max_age:
                held=dict(c.execute('SELECT hash,size FROM chunk_inventory'))
                used=capacity[0]
            else:held=None
    if held is None:return refresh(v,budget=0)
    return dict(id=identity(v),free=max(0,v.quota-used),held=held)
