"""Signed, single-use requests for record-scoped transfer sessions."""
import hashlib,time,json
from auth import key,valid_nonce
from vault import canonical,valid_hash
from version_negotiation import VERSION,stored
from version_policy import verify
from transfer_sessions import begin,authorize,close
from manifests import segments
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from cryptography.exceptions import InvalidSignature
DOMAIN=b'GameVault/transfer-request/v1\x00'
def sign(v,action,record,token='',chunk='',now=None):
    from auth import challenge
    k=key(v)
    b=dict(action=action,record=record,token=token,chunk=chunk,nonce=challenge(),time=int(time.time()) if now is None else now,version=VERSION,public_key=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex())
    return dict(body=b,signature=k.sign(DOMAIN+canonical(b)).hex())
def handle(v,request,pins,trusted_keys,now=None):
    now=int(time.time()) if now is None else now
    if not isinstance(request,dict) or set(request)!={'body','signature'}:raise ValueError('request')
    b=request['body']
    if not isinstance(b,dict) or set(b)!={'action','record','token','chunk','nonce','time','version','public_key'}:raise ValueError('fields')
    if not valid_hash(b['record']) or not valid_nonce(b['nonce']) or not valid_hash(b['public_key']) or type(b['time']) is not int or abs(now-b['time'])>60:raise ValueError('request identity or time')
    if not isinstance(b['version'],str) or len(b['version'])>64:raise ValueError('version')
    pub=bytes.fromhex(b['public_key']);peer=hashlib.sha256(pub).hexdigest()
    if peer not in pins.values():raise ValueError('untrusted peer')
    try:Ed25519PublicKey.from_public_bytes(pub).verify(bytes.fromhex(request['signature']),DOMAIN+canonical(b))
    except (InvalidSignature,TypeError,ValueError) as e:raise ValueError('signature') from e
    policy=verify(stored(v),trusted_keys)
    with v.conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS transfer_nonces(peer TEXT, nonce TEXT, expires INTEGER, PRIMARY KEY(peer,nonce))')
        c.execute('BEGIN IMMEDIATE')
        c.execute('DELETE FROM transfer_nonces WHERE expires<?',(now,))
        if c.execute('SELECT 1 FROM transfer_nonces WHERE peer=? AND nonce=?',(peer,b['nonce'])).fetchone():raise ValueError('replay')
        if c.execute('SELECT COUNT(*) FROM transfer_nonces').fetchone()[0]>=100000:raise ValueError('nonce capacity')
        c.execute('INSERT INTO transfer_nonces VALUES (?,?,?)',(peer,b['nonce'],b['time']+60))
    r=next((r for r in v.records() if r['id']==b['record']),None)
    if r is None:raise ValueError('unknown record')
    if b['action']=='begin':return canonical({'token':begin(v,peer,r['id'],policy,VERSION,b['version'],now)}),'application/json'
    if not valid_hash(b['token']):raise ValueError('token')
    if b['action']=='close':return canonical({'closed':close(v,b['token'],peer)}),'application/json'
    if b['action']!='chunk' or not valid_hash(b['chunk']) or not authorize(v,b['token'],peer,r['id'],policy,VERSION,b['version'],now):raise ValueError('session denied')
    sizes=dict(segments(r))
    if b['chunk'] not in sizes:raise ValueError('segment outside record')
    data=v.get(b['chunk'])
    if len(data)!=sizes[b['chunk']]:raise ValueError('segment size')
    return data,'application/octet-stream'
