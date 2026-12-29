"""Persistent bounded reconciliation rounds, authenticated for pinned peers."""
import json,hashlib,time
from vault import canonical
from auth import key,challenge,valid_nonce
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
DOMAIN=b'GameVault/reconcile/v1\x00'
def sign(v,kind,prefix,nonce):
    from ledger_reconcile import summary,records
    if not valid_nonce(nonce) or kind not in ('summary','prefix'):raise ValueError('request')
    k=key(v)
    body=dict(kind=kind,prefix=prefix,nonce=nonce,public_key=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex(),payload=(summary if kind=='summary' else records)(v,prefix))
    return dict(body,signature=k.sign(DOMAIN+canonical(body)).hex())
def verify(p,kind,prefix,nonce,pin):
    if not isinstance(p,dict) or set(p)!={'kind','prefix','nonce','public_key','payload','signature'} or (p['kind'],p['prefix'],p['nonce'])!=(kind,prefix,nonce):raise ValueError('proof')
    pub=bytes.fromhex(p['public_key']);sig=bytes.fromhex(p['signature'])
    if len(pub)!=32 or len(sig)!=64 or hashlib.sha256(pub).hexdigest()!=pin:raise ValueError('identity')
    try:Ed25519PublicKey.from_public_bytes(pub).verify(sig,DOMAIN+canonical({k:v for k,v in p.items() if k!='signature'}))
    except InvalidSignature as e:raise ValueError('signature') from e
    return p['payload']
def tick(v,url,fetch,pin=None,now=None):
    from ledger_reconcile import compare,recover
    now=int(time.time()) if now is None else now
    identity=pin or url
    with v.conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS reconcile_state(peer TEXT PRIMARY KEY,frontier TEXT NOT NULL,due INTEGER NOT NULL)')
        row=c.execute('SELECT frontier,due FROM reconcile_state WHERE peer=?',(identity,)).fetchone()
    if row and row[1]>now:return
    frontier=json.loads(row[0]) if row else ['']
    def authenticated(url,path,limit):
        if pin is None:return fetch(url,path,limit)
        kind='summary' if path.startswith('/api/ledger-summary?') else 'prefix'
        prefix=path.split('prefix=',1)[1];nonce=challenge()
        proof=json.loads(fetch(url,'/api/signed-ledger-'+kind+'?prefix='+prefix+'&nonce='+nonce,limit+2048))
        return canonical(verify(proof,kind,prefix,nonce,pin))
    try:
        result=compare(v,url,authenticated,budget=4,frontier=frontier)
        recovered=recover(v,url,authenticated,result['different'])
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        with v.conn() as c:
            c.execute('INSERT OR REPLACE INTO reconcile_state VALUES (?,?,?)',(identity,json.dumps(frontier),now+300))
        raise
    remaining=result['frontier']
    # Retry unresolved dependencies on the next full round rather than blocking other prefixes.
    with v.conn() as c:
        c.execute('INSERT OR REPLACE INTO reconcile_state VALUES (?,?,?)',(identity,json.dumps(remaining or ['']),now+(0 if remaining else 3600)))
    return recovered
