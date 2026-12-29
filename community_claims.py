"""Signed, bounded, non-authoritative community identification claims."""
import json,re,hashlib
from auth import key
from vault import canonical,digest,valid_hash
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from cryptography.exceptions import InvalidSignature
DOMAIN=b'GameVault/community-claim/v1\x00'
MAX_CLAIMS=10000
MAX_PER_KEY=500
def validate_body(b):
    if not isinstance(b,dict) or set(b)!={'version','sha256','size','title','platform','public_key'}:raise ValueError('claim fields')
    if type(b['version']) is not int or b['version']!=1 or not valid_hash(b['sha256']) or type(b['size']) is not int or not 0<b['size']<2**63:raise ValueError('claim identity')
    for k in ('title','platform'):
        if not isinstance(b[k],str) or not 0<len(b[k])<=256 or not b[k].strip():raise ValueError('claim label')
    if not isinstance(b['public_key'],str) or not re.fullmatch('[0-9a-f]{64}',b['public_key']):raise ValueError('claim key')
def sign(v,sha256,size,title,platform):
    k=key(v)
    b=dict(version=1,sha256=sha256,size=size,title=title,platform=platform,public_key=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex())
    validate_body(b)
    return dict(body=b,signature=k.sign(DOMAIN+canonical(b)).hex())
def verify(claim):
    if not isinstance(claim,dict) or set(claim)!={'body','signature'}:raise ValueError('claim envelope')
    b=claim['body'];validate_body(b)
    sig=claim['signature']
    if not isinstance(sig,str) or not re.fullmatch('[0-9a-f]{128}',sig):raise ValueError('claim signature')
    try:Ed25519PublicKey.from_public_bytes(bytes.fromhex(b['public_key'])).verify(bytes.fromhex(sig),DOMAIN+canonical(b))
    except InvalidSignature as e:raise ValueError('invalid signature') from e
    return digest(claim)
def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS community_claims(id TEXT PRIMARY KEY, signer TEXT NOT NULL, hash TEXT NOT NULL, size INTEGER NOT NULL, body TEXT NOT NULL)')
    c.execute('CREATE INDEX IF NOT EXISTS community_content ON community_claims(hash,size,id)')
    c.execute('CREATE INDEX IF NOT EXISTS community_signer ON community_claims(signer)')
def accept(v,claim):
    cid=verify(claim);b=claim['body']
    with v.conn() as c:
        init(c);c.execute('BEGIN IMMEDIATE')
        if c.execute('SELECT 1 FROM community_claims WHERE id=?',(cid,)).fetchone():return False
        if c.execute('SELECT COUNT(*) FROM community_claims').fetchone()[0]>=MAX_CLAIMS or c.execute('SELECT COUNT(*) FROM community_claims WHERE signer=?',(b['public_key'],)).fetchone()[0]>=MAX_PER_KEY:raise ValueError('claim capacity')
        c.execute('INSERT INTO community_claims VALUES (?,?,?,?,?)',(cid,b['public_key'],b['sha256'],b['size'],canonical(claim).decode()))
    return True
def page(v,after=''):
    if after and not valid_hash(after):raise ValueError('cursor')
    with v.conn() as c:
        init(c)
        rows=c.execute('SELECT id,body FROM community_claims WHERE id>? ORDER BY id LIMIT 101',(after,)).fetchall()
    return dict(claims=[json.loads(r[1]) for r in rows[:100]],next=rows[99][0] if len(rows)>100 else None)
