"""Challenge-bound ledger pages using the existing pinned node identity."""
import hashlib
from auth import key,valid_nonce
from vault import canonical
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
DOMAIN=b'GameVault/ledger-page/v1\x00'
def sign(v,nonce,after,epoch):
    from ledger_sync import page
    if not valid_nonce(nonce):raise ValueError('nonce')
    k=key(v)
    body=dict(nonce=nonce,requested_after=after,requested_epoch=epoch,public_key=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex(),page=page(v,after,epoch))
    return dict(body,signature=k.sign(DOMAIN+canonical(body)).hex())
def verify(proof,nonce,after,epoch,pin):
    if not isinstance(proof,dict) or set(proof)!={'nonce','requested_after','requested_epoch','public_key','page','signature'} or not valid_nonce(nonce):raise ValueError('proof')
    if proof['nonce']!=nonce or type(proof['requested_after']) is not int or proof['requested_after']!=after or proof['requested_epoch']!=epoch:raise ValueError('request mismatch')
    pub=bytes.fromhex(proof['public_key']);sig=bytes.fromhex(proof['signature'])
    if len(pub)!=32 or len(sig)!=64 or hashlib.sha256(pub).hexdigest()!=pin:raise ValueError('peer identity')
    body={k:v for k,v in proof.items() if k!='signature'}
    try:Ed25519PublicKey.from_public_bytes(pub).verify(sig,DOMAIN+canonical(body))
    except InvalidSignature as e:raise ValueError('ledger signature') from e
    return proof['page']
