"""Persistent Ed25519 identities and challenge-bound inventory proofs."""
import hashlib, re, secrets
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, PublicFormat, NoEncryption
from vault import canonical

DOMAIN=b'GameVault/inventory/v1\x00'
def key(v):
    with v.conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS signing_key(slot INTEGER PRIMARY KEY, seed BLOB NOT NULL)')
        seed=Ed25519PrivateKey.generate().private_bytes(Encoding.Raw,PrivateFormat.Raw,NoEncryption())
        c.execute('INSERT OR IGNORE INTO signing_key VALUES (1,?)',(seed,))
        return Ed25519PrivateKey.from_private_bytes(c.execute('SELECT seed FROM signing_key WHERE slot=1').fetchone()[0])
def challenge():
    return secrets.token_hex(32)
def valid_nonce(n):
    return isinstance(n,str) and re.fullmatch('[0-9a-f]{64}',n) is not None
def sign_inventory(v,nonce):
    from placement import inventory
    if not valid_nonce(nonce):raise ValueError('invalid challenge')
    k=key(v);pub=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
    body=dict(nonce=nonce,public_key=pub.hex(),inventory=inventory(v))
    return dict(body,signature=k.sign(DOMAIN+canonical(body)).hex())
def verify_inventory(proof,nonce,expected_key=None):
    if not valid_nonce(nonce) or not isinstance(proof,dict) or set(proof)!={'nonce','public_key','inventory','signature'} or proof['nonce']!=nonce:raise ValueError('invalid proof')
    pub=bytes.fromhex(proof['public_key']);sig=bytes.fromhex(proof['signature'])
    if len(pub)!=32 or len(sig)!=64:raise ValueError('invalid key or signature')
    fingerprint=hashlib.sha256(pub).hexdigest()
    if expected_key is not None and fingerprint!=expected_key:raise ValueError('unexpected peer key')
    body={k:v for k,v in proof.items() if k!='signature'}
    from cryptography.exceptions import InvalidSignature
    try:Ed25519PublicKey.from_public_bytes(pub).verify(sig,DOMAIN+canonical(body))
    except InvalidSignature as e:raise ValueError('invalid signature') from e
    return fingerprint,proof['inventory']
