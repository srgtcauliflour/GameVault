"""Challenge-bound version announcements and persistent signed release policy."""
import json,re,hashlib
from auth import key,valid_nonce
from vault import canonical
from version_policy import verify,advance
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from cryptography.exceptions import InvalidSignature
VERSION='0.29e.2'
DOMAIN=b'GameVault/version-negotiation/v1\x00'
def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS release_policy(slot INTEGER PRIMARY KEY CHECK(slot=1), envelope TEXT NOT NULL)')
def stored(v):
    with v.conn() as c:
        init(c)
        row=c.execute('SELECT envelope FROM release_policy WHERE slot=1').fetchone()
    return json.loads(row[0]) if row else None
def remember(v,envelope,trusted_keys,threshold=2):
    new=verify(envelope,trusted_keys,threshold)
    with v.conn() as c:
        init(c);c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT envelope FROM release_policy WHERE slot=1').fetchone()
        old=verify(json.loads(row[0]),trusted_keys,threshold) if row else None
        advance(old,new)
        c.execute('INSERT OR REPLACE INTO release_policy VALUES (1,?)',(canonical(envelope).decode(),))
    return new
def announce(v,nonce):
    if not valid_nonce(nonce):raise ValueError('nonce')
    k=key(v)
    b=dict(nonce=nonce,version=VERSION,public_key=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex(),policy=stored(v))
    return dict(body=b,signature=k.sign(DOMAIN+canonical(b)).hex())
def check(proof,nonce,expected_key):
    if not valid_nonce(nonce) or not isinstance(proof,dict) or set(proof)!={'body','signature'}:raise ValueError('version proof')
    b=proof['body']
    if not isinstance(b,dict) or set(b)!={'nonce','version','public_key','policy'} or b['nonce']!=nonce:raise ValueError('version body')
    if not isinstance(b['version'],str) or not re.fullmatch(r'[0-9]+\.[0-9]+[a-z]?\.[0-9]+(?:[a-z0-9.]+)?',b['version']):raise ValueError('version')
    if not isinstance(b['public_key'],str) or not re.fullmatch('[0-9a-f]{64}',b['public_key']) or not isinstance(proof['signature'],str) or not re.fullmatch('[0-9a-f]{128}',proof['signature']):raise ValueError('signature fields')
    pub=bytes.fromhex(b['public_key'])
    if hashlib.sha256(pub).hexdigest()!=expected_key:raise ValueError('unexpected peer key')
    try:Ed25519PublicKey.from_public_bytes(pub).verify(bytes.fromhex(proof['signature']),DOMAIN+canonical(b))
    except InvalidSignature as e:raise ValueError('version signature') from e
    return b

def observe(v,peers,pins,trusted_keys):
    from auth import challenge
    from peer import fetch
    from version_policy import state
    import time
    results={}
    for url in sorted(set(peers))[:32]:
        try:
            nonce=challenge()
            b=check(json.loads(fetch(url,'/api/version?nonce='+nonce,65536)),nonce,pins[url])
            results[url]=dict(version=b['version'])
            if b['policy'] is not None:
                incoming=verify(b['policy'],trusted_keys)
                old=stored(v)
                if old is None or incoming['epoch']>=verify(old,trusted_keys)['epoch']:remember(v,b['policy'],trusted_keys)
        except (OSError,ValueError,TypeError,KeyError,UnicodeError):results[url]={'status':'unavailable-or-invalid'}
    policy=stored(v)
    if policy is not None:
        body=verify(policy,trusted_keys)
        for item in results.values():
            if 'version' in item:item['status']=state(body,item['version'],int(time.time()))
    return results

def admission(v,peers,pins,trusted_keys,now=None):
    """Fail closed for new outbound work; version discovery remains available."""
    import time
    from version_policy import state
    now=int(time.time()) if now is None else now
    reports=observe(v,peers,pins,trusted_keys)
    envelope=stored(v)
    if envelope is None:return [],reports,'policy-required'
    policy=verify(envelope,trusted_keys)
    local=state(policy,VERSION,now)
    if local not in ('current','grace'):return [],reports,local
    allowed=[]
    for url,item in reports.items():
        if 'version' in item:
            item['status']=state(policy,item['version'],now)
            if item['status'] in ('current','grace'):allowed.append(url)
    return allowed,reports,local
