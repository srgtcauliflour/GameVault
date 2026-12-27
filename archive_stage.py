"""Prepare and verify a local bootstrap archive set; never publish or delete."""
import argparse,json,os,tempfile
from pathlib import Path
from vault import Vault,H,canonical
from repair import manifest_sizes
from bootstrap import plan
from partition import partition
from mirror import verify
from network import LIMIT

def safe_tree(root):
    if root.is_symlink():raise ValueError('symlink archive root')
    for p in root.rglob('*'):
        if p.is_symlink():raise ValueError('symlink in archive')

def atomic(path,data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        name=f.name;f.write(data)
    try:os.replace(name,path)
    finally:Path(name).unlink(missing_ok=True)

def stage(v,destination,capacity=500*1024**2):
    root=Path(destination).absolute()
    if any(p.is_symlink() for p in (root,*root.parents)):raise ValueError('symlink archive path')
    root=root.resolve();source=v.root.resolve()
    if root==source or root in source.parents or source in root.parents:raise ValueError('separate archive required')
    root.mkdir(parents=True,exist_ok=True);safe_tree(root)
    marker=root/'archive-set.json'
    # Invalidate the previous readiness marker before changing any partition.
    atomic(marker,canonical(dict(ready=False,reason='staging in progress')))
    records=canonical(v.records());ledger=H(records);sizes=manifest_sizes(v)
    if len(records)>LIMIT:raise ValueError('ledger exceeds mirror response limit')
    plans=plan(sizes,capacity);covered=set();reports=[];missing=set(sizes)
    for item in plans:
        prefix=item['prefix'];dest=root/prefix
        report=partition(v,dest,prefix,capacity)
        raw=(dest/'signed-manifest.json').read_bytes()
        if len(raw)>LIMIT:raise ValueError('manifest exceeds mirror response limit')
        m=verify(json.loads(raw),report['fingerprint'])
        if m['records_sha256']!=ledger or (dest/'records.json').read_bytes()!=records:raise ValueError('ledger changed during staging')
        for h,e in m['chunks'].items():
            if h in covered or not h.startswith(prefix) or sizes.get(h)!=e['size']:raise ValueError('invalid partition coverage')
            b=(dest/e['path']).read_bytes()
            if len(b)!=e['size'] or H(b)!=h:raise ValueError('archive integrity failure')
            covered.add(h);missing.discard(h)
        reports.append(report)
    if H(canonical(v.records()))!=ledger or manifest_sizes(v)!=sizes:raise ValueError('ledger changed during staging')
    result=dict(version=1,ready=not missing,ledger_sha256=ledger,segments=len(sizes),verified_segments=len(covered),missing=sorted(missing),partitions=reports,published=False)
    atomic(marker,canonical(result));return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',default='data');p.add_argument('--capacity',type=int,default=500*1024**2);p.add_argument('destination');a=p.parse_args()
    result=stage(Vault(a.root),a.destination,a.capacity);print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['ready'] else 1)
