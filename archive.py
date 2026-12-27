"""Content-addressed static mirror staging; no automatic publishing."""
import argparse,json,os,tempfile
from pathlib import Path
from vault import Vault,canonical,H
from repair import manifest_sizes

def stage(v,destination):
    root=Path(destination);root.mkdir(parents=True,exist_ok=True)
    missing=[];entries={}
    for h,size in sorted(manifest_sizes(v).items()):
        try:
            b=v.get(h)
            if len(b)!=size:raise ValueError('size mismatch')
        except (OSError,ValueError):missing.append(h);continue
        rel='shards/'+h[:2]+'/chunks/'+h
        p=root/rel;p.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as tmp:
            tmp.write(b);name=tmp.name
        try:os.replace(name,p)
        finally:Path(name).unlink(missing_ok=True)
        entries[h]=dict(path=rel,size=size)
    records=canonical(v.records())
    (root/'records.json').write_bytes(records)
    manifest=dict(version=1,records_sha256=H(records),chunks=entries,missing=missing,complete=not missing)
    (root/'manifest.json').write_bytes(canonical(manifest))
    return manifest

def verify(root):
    root=Path(root);m=json.loads((root/'manifest.json').read_bytes());errors=[]
    if H((root/'records.json').read_bytes())!=m['records_sha256']:errors.append('records')
    from vault import valid_hash
    for h,e in m['chunks'].items():
        if not valid_hash(h) or e['path']!='shards/'+h[:2]+'/chunks/'+h:errors.append(h);continue
        try:
            b=(root/e['path']).read_bytes()
            if H(b)!=h or len(b)!=e['size']:errors.append(h)
        except OSError:errors.append(h)
    return dict(errors=errors,missing=m['missing'],complete=not errors and not m['missing'])

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',default='data');p.add_argument('command',choices=['stage','verify']);p.add_argument('destination');a=p.parse_args()
    result=stage(Vault(a.root),a.destination) if a.command=='stage' else verify(a.destination)
    print(json.dumps(result,indent=2))
