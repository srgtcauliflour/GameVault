"""Signed archive catalogues and quota-aware recovery from independent mirrors."""
import argparse,json
from pathlib import Path
from urllib.parse import urlsplit
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
from vault import Vault,canonical,H,CHUNK,valid_hash
from auth import key
from peer import fetch
from repair import manifest_sizes
from network import LIMIT
DOMAIN=b'GameVault/archive/v1\x00'

def sign(v,root):
    root=Path(root);manifest=json.loads((root/'manifest.json').read_bytes())
    if H((root/'records.json').read_bytes())!=manifest['records_sha256']:raise ValueError('ledger mismatch')
    k=key(v);pub=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
    body=dict(manifest=manifest,public_key=pub.hex())
    proof=dict(body,signature=k.sign(DOMAIN+canonical(body)).hex())
    (root/'signed-manifest.json').write_bytes(canonical(proof))
    return H(pub)

def verify(proof,pin):
    if not isinstance(proof,dict) or set(proof)!={'manifest','public_key','signature'}:raise ValueError('invalid proof')
    pub=bytes.fromhex(proof['public_key'])
    if H(pub)!=pin:raise ValueError('mirror key mismatch')
    body={k:v for k,v in proof.items() if k!='signature'}
    try:Ed25519PublicKey.from_public_bytes(pub).verify(bytes.fromhex(proof['signature']),DOMAIN+canonical(body))
    except InvalidSignature as e:raise ValueError('invalid archive signature') from e
    m=proof['manifest']
    if m['version']!=1 or not valid_hash(m['records_sha256']) or not isinstance(m['chunks'],dict):raise ValueError('invalid manifest')
    for h,e in m['chunks'].items():
        if not valid_hash(h) or e['path']!='shards/'+h[:2]+'/chunks/'+h or type(e['size']) is not int or not 0<e['size']<=CHUNK:raise ValueError('invalid archive entry')
    return m

def recover(v,mirrors,budget=32,import_records=False,only=None):
    if not 0<=budget<=4096:raise ValueError('invalid budget')
    sources=[];pending={};errors=[];known={r['id'] for r in v.records()}
    for url,pin in sorted(mirrors.items()):
        try:
            if urlsplit(url).scheme!='https':raise ValueError('mirror requires HTTPS')
            m=verify(json.loads(fetch(url,'/signed-manifest.json',LIMIT)),pin)
            if import_records:
                raw=fetch(url,'/records.json',LIMIT)
                if H(raw)!=m['records_sha256']:raise ValueError('ledger mismatch')
                records=json.loads(raw)
                if not isinstance(records,list):raise ValueError('invalid records')
                for r in records:
                    if isinstance(r,dict) and valid_hash(r.get('id')) and r['id'] not in known:pending[r['id']]=r
            sources.append((url,m))
        except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:errors.append(str(e))
    while pending:
        progress=False
        for h,r in list(pending.items()):
            try:
                if not isinstance(r.get('parents'),list):raise ValueError('parents')
                if not all(p in known for p in r['parents']):continue
                v.accept(r);known.add(h)
            except (ValueError,TypeError,KeyError,AttributeError) as e:errors.append(str(e))
            del pending[h];progress=True
        if not progress:break
    recovered=[];missing=[];attempts=0
    for h,size in sorted(manifest_sizes(v).items()):
        if only is not None and h not in only:continue
        try:
            if len(v.get(h))==size:continue
        except (OSError,ValueError):pass
        for url,m in sources:
            e=m['chunks'].get(h)
            if not e or e['size']!=size or attempts>=budget:continue
            attempts+=1
            try:
                b=fetch(url,'/'+e['path'],CHUNK)
                if len(b)!=size:raise ValueError('size mismatch')
                v.put(h,b);recovered.append(h);break
            except (OSError,ValueError) as exc:errors.append(str(exc))
        else:missing.append(h)
    return dict(recovered=recovered,missing=missing,attempts=attempts,unresolved=list(pending),errors=errors)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',default='data');p.add_argument('--quota',type=int,default=10*1024**3)
    s=p.add_subparsers(dest='command',required=True)
    a=s.add_parser('sign');a.add_argument('directory')
    a=s.add_parser('recover');a.add_argument('mirrors');a.add_argument('--budget',type=int,default=32);a.add_argument('--import-records',action='store_true')
    a=p.parse_args();v=Vault(a.root,a.quota)
    if a.command=='sign':print(sign(v,a.directory))
    else:
        with open(a.mirrors) as fp:mirrors=json.load(fp)
        print(json.dumps(recover(v,mirrors,a.budget,a.import_records),indent=2))
