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
