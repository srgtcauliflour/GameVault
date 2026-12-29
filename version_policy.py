"""Release policy primitives. Trust keys must be provisioned independently."""
import re
from vault import canonical
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
DOMAIN=b'GameVault/release-policy/v1\x00'
GRACE=7*86400
DRAIN=86400
def verify(envelope,trusted_keys,threshold=2):
    if type(threshold) is not int or threshold<1:raise ValueError('threshold')
    if not isinstance(envelope,dict) or set(envelope)!={'body','signatures'}:raise ValueError('envelope')
    b=envelope['body']
    if not isinstance(b,dict) or set(b)!={'epoch','version','published','deadline','drain_until'}:raise ValueError('policy fields')
    if not isinstance(b['version'],str) or not re.fullmatch(r'[0-9]+\.[0-9]+[a-z]?\.[0-9]+(?:[a-z0-9.]+)?',b['version']):raise ValueError('version')
    if any(type(b[k]) is not int or b[k]<0 for k in ('epoch','published','deadline','drain_until')) or not b['published']<=b['deadline']<=b['drain_until']<=b['deadline']+DRAIN:raise ValueError('policy times')
    sigs=envelope['signatures']
    if not isinstance(sigs,dict) or len(sigs)>32:raise ValueError('signatures')
    valid=set()
    for pub,sig in sigs.items():
        if pub not in trusted_keys:continue
        try:Ed25519PublicKey.from_public_bytes(bytes.fromhex(pub)).verify(bytes.fromhex(sig),DOMAIN+canonical(b))
        except (ValueError,TypeError,InvalidSignature):continue
        valid.add(pub)
    if len(valid)<threshold:raise ValueError('release signature threshold')
    return b
def state(policy,version,now,active_started=None):
    if now<policy['published']:return 'pending'
    if version==policy['version']:return 'current'
    if now<policy['deadline']:return 'grace'
    if now<policy['drain_until'] and active_started is not None and active_started<policy['deadline']:return 'draining'
    return 'update-required'
def advance(previous,new):
    if previous is not None and (new['epoch']<previous['epoch'] or (new['epoch']==previous['epoch'] and new!=previous)):raise ValueError('rollback or conflicting release')
    return new
