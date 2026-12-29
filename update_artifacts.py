"""Threshold-signed update artifacts bound to an independently verified release policy."""
import os,tempfile,hashlib,urllib.request
from pathlib import Path
from urllib.parse import urlsplit
from vault import canonical,valid_hash
from peer import NoRedirect
GITHUB_RELEASE='https://github.com/srgtcauliflour/GameVault/releases/download/'
class ReleaseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        u=urlsplit(newurl)
        if u.scheme!='https' or u.hostname not in ('release-assets.githubusercontent.com','objects.githubusercontent.com') or u.username or u.password or u.port not in (None,443):raise ValueError('untrusted release redirect')
        return super().redirect_request(req,fp,code,msg,headers,newurl)
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
DOMAIN=b'GameVault/update-artifacts/v1\x00'
MAX_PACKAGE=4*1024**3
TARGETS={'windows-x86_64','windows-arm64','linux-x86_64','linux-arm64','macos-x86_64','macos-arm64'}
def verify(envelope,policy,trusted_keys,threshold=2):
    if type(threshold) is not int or threshold<2:raise ValueError('signature threshold')
    if not isinstance(envelope,dict) or set(envelope)!={'body','signatures'}:raise ValueError('envelope')
    b=envelope['body']
    if not isinstance(b,dict) or set(b)!={'epoch','version','artifacts'}:raise ValueError('manifest fields')
    if type(b['epoch']) is not int or b['epoch']!=policy['epoch'] or b['version']!=policy['version']:raise ValueError('release mismatch')
    artifacts=b['artifacts']
    if not isinstance(artifacts,dict) or not artifacts or not set(artifacts)<=TARGETS:raise ValueError('targets')
    for a in artifacts.values():
        if not isinstance(a,dict) or set(a)!={'url','sha256','size'}:raise ValueError('artifact fields')
        if not valid_hash(a['sha256']) or type(a['size']) is not int or not 0<a['size']<=MAX_PACKAGE:raise ValueError('artifact integrity')
        if not isinstance(a['url'],str) or len(a['url'])>2048:raise ValueError('artifact URL')
        u=urlsplit(a['url'])
        if not a['url'].startswith(GITHUB_RELEASE) or u.scheme!='https' or u.hostname!='github.com' or u.username or u.password or u.fragment or u.query or u.port not in (None,443) or any(x in ('.','..') for x in u.path.split('/')) or '%' in u.path or '\\' in u.path:raise ValueError('official GitHub release required')
    sigs=envelope['signatures']
    if not isinstance(sigs,dict) or len(sigs)>32:raise ValueError('signatures')
    valid=set()
    for pub,sig in sigs.items():
        if pub not in trusted_keys or not valid_hash(pub):continue
        try:
            raw=bytes.fromhex(pub)
            Ed25519PublicKey.from_public_bytes(raw).verify(bytes.fromhex(sig),DOMAIN+canonical(b))
            valid.add(raw)
        except (ValueError,TypeError,InvalidSignature):continue
    if len(valid)<threshold:raise ValueError('artifact signature threshold')
    return b
def matches(path,a):
    h=hashlib.sha256();size=0
    try:
        with open(path,'rb') as f:
            while block:=f.read(1024*1024):
                size+=len(block)
                if size>a['size']:return False
                h.update(block)
    except OSError:return False
    return size==a['size'] and h.hexdigest()==a['sha256']
def stage(envelope,policy,trusted_keys,target,directory):
    """Verify before downloading; publish only complete verified packages. Never execute."""
    a=verify(envelope,policy,trusted_keys)['artifacts'].get(target)
    if a is None:raise ValueError('unsupported target')
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    dest=directory/(a['sha256']+'.package')
    if matches(dest,a):return dest
    temp=None
    try:
        with tempfile.NamedTemporaryFile(dir=directory,delete=False) as f:
            temp=Path(f.name);h=hashlib.sha256();size=0
            with urllib.request.build_opener(ReleaseRedirect()).open(a['url'],timeout=30) as response:
                while block:=response.read(min(1024*1024,a['size']-size+1)):
                    size+=len(block)
                    if size>a['size']:raise ValueError('oversized package')
                    h.update(block);f.write(block)
            if size!=a['size'] or h.hexdigest()!=a['sha256']:raise ValueError('package integrity failure')
            f.flush();os.fsync(f.fileno())
        os.replace(temp,dest)
        return dest
    finally:
        if temp is not None:temp.unlink(missing_ok=True)
