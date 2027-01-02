"""Authenticated inventory deltas and transactional remote caches."""
import hashlib,json
from vault import canonical
from auth import key,challenge,valid_nonce
from chunk_inventory import page,validate
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
DOMAIN=b'GameVault/chunk-changes/v1\x00'
def sign(v,nonce,epoch,after):
    if not valid_nonce(nonce):raise ValueError('nonce')
    k=key(v)
    body=dict(nonce=nonce,epoch=epoch,after=after,public_key=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex(),page=page(v,epoch,after))
    return dict(body,signature=k.sign(DOMAIN+canonical(body)).hex())
def verify(p,nonce,epoch,after,pin):
    if not isinstance(p,dict) or set(p)!={'nonce','epoch','after','public_key','page','signature'} or not valid_nonce(nonce) or (p['nonce'],p['epoch'],p['after'])!=(nonce,epoch,after):raise ValueError('proof')
    pub=bytes.fromhex(p['public_key']);sig=bytes.fromhex(p['signature'])
    if len(pub)!=32 or len(sig)!=64 or hashlib.sha256(pub).hexdigest()!=pin:raise ValueError('identity')
    try:Ed25519PublicKey.from_public_bytes(pub).verify(sig,DOMAIN+canonical({k:v for k,v in p.items() if k!='signature'}))
    except InvalidSignature as e:raise ValueError('signature') from e
    validate(p['page'],epoch,after)
    return p['page']
def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS remote_chunk_state(peer TEXT PRIMARY KEY,epoch TEXT NOT NULL,cursor INTEGER NOT NULL,complete INTEGER NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS remote_chunks(peer TEXT NOT NULL,hash TEXT NOT NULL,size INTEGER NOT NULL,PRIMARY KEY(peer,hash))')
def checkpoint(v,pin):
    with v.conn() as c:
        init(c)
        row=c.execute('SELECT epoch,cursor FROM remote_chunk_state WHERE peer=?',(pin,)).fetchone()
    return row or ('',0)
def apply(v,pin,p,epoch,after):
    last=validate(p,epoch,after)
    with v.conn() as c:
        c.execute('BEGIN IMMEDIATE');init(c)
        state=c.execute('SELECT epoch,cursor FROM remote_chunk_state WHERE peer=?',(pin,)).fetchone()
        if (state or ('',0))!=(epoch,after):raise ValueError('stale checkpoint')
        if p['epoch']!=epoch or p['after']!=after:
            c.execute('DELETE FROM remote_chunks WHERE peer=?',(pin,))
        for seq,h,n in p['rows']:
            if n:c.execute('INSERT OR REPLACE INTO remote_chunks VALUES (?,?,?)',(pin,h,n))
            else:c.execute('DELETE FROM remote_chunks WHERE peer=? AND hash=?',(pin,h))
        c.execute('INSERT OR REPLACE INTO remote_chunk_state VALUES (?,?,?,?)',(pin,p['epoch'],last,int(not p['more'])))
def pull(v,url,pin,fetch,budget=4):
    if type(budget) is not int or not 1<=budget<=32:raise ValueError('budget')
    for _ in range(budget):
        epoch,after=checkpoint(v,pin);nonce=challenge()
        proof=json.loads(fetch(url,'/api/signed-chunk-changes?epoch='+epoch+'&after='+str(after)+'&nonce='+nonce,65536))
        p=verify(proof,nonce,epoch,after,pin)
        apply(v,pin,p,epoch,after)
        if not p['more']:return True
    return False
def cached(v,pin):
    with v.conn() as c:
        init(c)
        state=c.execute('SELECT complete FROM remote_chunk_state WHERE peer=?',(pin,)).fetchone()
        if not state or not state[0]:return None
        return dict(c.execute('SELECT hash,size FROM remote_chunks WHERE peer=?',(pin,)))

META_DOMAIN=b'GameVault/inventory-meta/v1\x00'
def advertise(v,nonce):
    from placement import identity
    from chunk_inventory import init as journal_init
    from vault import valid_hash
    if not valid_nonce(nonce):raise ValueError('nonce')
    packed=getattr(v,'storage_mode','loose')=='packed'
    if packed:
        from chunk_inventory import refresh
        inv=refresh(v)
    k=key(v)
    with v.conn() as c:
        c.execute('BEGIN IMMEDIATE');journal_init(c)
        epoch=c.execute('SELECT epoch FROM chunk_inventory_epoch WHERE slot=1').fetchone()[0]
        tip=c.execute('SELECT coalesce(max(seq),0) FROM chunk_changes').fetchone()[0]
        c.execute('CREATE TABLE IF NOT EXISTS inventory_freshness(slot INTEGER PRIMARY KEY,scanned INTEGER NOT NULL,oldest INTEGER NOT NULL,verified INTEGER NOT NULL)')
        freshness=c.execute('SELECT scanned,oldest,verified FROM inventory_freshness WHERE slot=1').fetchone() or (0,0,0)
    used=v.quota-inv['free'] if packed else sum(p.stat().st_size for p in v.chunks.iterdir() if valid_hash(p.name))
    body=dict(nonce=nonce,public_key=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex(),id=identity(v),free=max(0,v.quota-used),epoch=epoch,tip=tip,freshness=list(freshness))
    return dict(body,signature=k.sign(META_DOMAIN+canonical(body)).hex())
def verify_meta(p,nonce,pin):
    from vault import valid_hash
    if not isinstance(p,dict) or set(p)!={'nonce','public_key','id','free','epoch','tip','freshness','signature'} or not valid_nonce(nonce) or p['nonce']!=nonce:raise ValueError('metadata')
    pub=bytes.fromhex(p['public_key']);sig=bytes.fromhex(p['signature'])
    if len(pub)!=32 or len(sig)!=64 or hashlib.sha256(pub).hexdigest()!=pin:raise ValueError('identity')
    try:Ed25519PublicKey.from_public_bytes(pub).verify(sig,META_DOMAIN+canonical({k:v for k,v in p.items() if k!='signature'}))
    except InvalidSignature as e:raise ValueError('signature') from e
    if not isinstance(p['id'],str) or not 1<=len(p['id'])<=128 or not valid_hash(p['epoch']) or any(type(p[x]) is not int or not 0<=p[x]<=2**63-1 for x in ('free','tip')):raise ValueError('metadata fields')
    fresh=p['freshness']
    if not isinstance(fresh,list) or len(fresh)!=3 or any(type(x) is not int or not 0<=x<=2**63-1 for x in fresh):raise ValueError('freshness')
    return p
def remote_inventory(v,url,pin,fetch):
    nonce=challenge()
    meta=verify_meta(json.loads(fetch(url,'/api/inventory-meta?nonce='+nonce,4096)),nonce,pin)
    if checkpoint(v,pin)!=(meta['epoch'],meta['tip']) or cached(v,pin) is None:
        if not pull(v,url,pin,fetch):return None
    with v.conn() as c:
        c.execute('BEGIN');init(c)
        state=c.execute('SELECT epoch,cursor,complete FROM remote_chunk_state WHERE peer=?',(pin,)).fetchone()
        if not state or state!=(meta['epoch'],meta['tip'],1):return None
        held=dict(c.execute('SELECT hash,size FROM remote_chunks WHERE peer=?',(pin,)))
    return dict(id=meta['id'],free=meta['free'],held=held,freshness=meta['freshness'])
