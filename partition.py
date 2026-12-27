"""Independent signed archive partitions with a shared ledger snapshot."""
import argparse,json,os,tempfile
from pathlib import Path
from vault import Vault,canonical,H,valid_hash
from repair import manifest_sizes
from mirror import sign,verify

def partition(v,destination,prefix,max_bytes=500*1024**2):
    if not isinstance(prefix,str) or not 1<=len(prefix)<=64 or any(c not in '0123456789abcdef' for c in prefix):raise ValueError('invalid prefix')
    if max_bytes<0:raise ValueError('invalid limit')
    sizes={h:s for h,s in manifest_sizes(v).items() if h.startswith(prefix)}
    if sum(sizes.values())>max_bytes:raise ValueError('partition exceeds limit; use longer prefixes')
    root=Path(destination).resolve()
    if root==v.root.resolve() or root in v.root.resolve().parents or v.root.resolve() in root.parents:raise ValueError('separate archive required')
    root.mkdir(parents=True,exist_ok=True)
    entries={};missing=[];written=0;reused=0
    for h,size in sorted(sizes.items()):
        rel='shards/'+h[:2]+'/chunks/'+h;p=root/rel
        try:
            if p.stat().st_size==size and H(p.read_bytes())==h:
                entries[h]=dict(path=rel,size=size);reused+=1;continue
        except OSError:pass
        try:
            b=v.get(h)
            if len(b)!=size:raise ValueError('size mismatch')
        except (OSError,ValueError):missing.append(h);continue
        p.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as tmp:tmp.write(b);name=tmp.name
        try:os.replace(name,p)
        finally:Path(name).unlink(missing_ok=True)
        entries[h]=dict(path=rel,size=size);written+=1
    records=canonical(v.records())
    manifest=dict(version=1,records_sha256=H(records),chunks=entries,missing=missing,complete=False,partition=dict(prefix=prefix,complete=not missing))
    (root/'records.json').write_bytes(records)
    (root/'manifest.json').write_bytes(canonical(manifest))
    pin=sign(v,root)
    return dict(prefix=prefix,fingerprint=pin,segments=len(entries),missing=missing,written=written,reused=reused,ledger_sha256=H(records))

def coverage(v,proofs):
    sizes=manifest_sizes(v);covered=set();errors=[]
    for proof,pin in proofs:
        try:
            m=verify(proof,pin)
            for h,e in m['chunks'].items():
                if sizes.get(h)==e['size']:covered.add(h)
        except (ValueError,TypeError,KeyError,AttributeError) as e:errors.append(str(e))
    missing=sorted(set(sizes)-covered)
    return dict(advertised_segments=len(covered),total_segments=len(sizes),missing=missing,catalogue_complete=not missing,errors=errors)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',default='data');p.add_argument('--max-bytes',type=int,default=500*1024**2);p.add_argument('prefix');p.add_argument('destination');a=p.parse_args()
    print(json.dumps(partition(Vault(a.root),a.destination,a.prefix,a.max_bytes),indent=2))
