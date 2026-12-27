"""Prepare an immutable signed snapshot in a separate local Git checkout.
Publishing is an explicit operator action; no credentials or remote writes here.
"""
import argparse,json,subprocess
from pathlib import Path
from vault import Vault,H
from archive import stage
from mirror import sign,verify

def prepare(v,checkout,max_bytes=500*1024**2):
    root=Path(checkout).resolve()
    if not (root/'.git').exists():raise ValueError('dedicated Git checkout required')
    if root==v.root.resolve() or root in v.root.resolve().parents or v.root.resolve() in root.parents:raise ValueError('archive and vault must be separate')
    from repair import manifest_sizes
    sizes=manifest_sizes(v)
    if sum(sizes.values())>max_bytes:raise ValueError('snapshot exceeds configured payload limit; use independent storage or partitioned mirrors')
    manifest=stage(v,root)
    if not manifest['complete']:raise ValueError('incomplete snapshot; recover missing segments before publishing')
    fingerprint=sign(v,root)
    verify(json.loads((root/'signed-manifest.json').read_bytes()),fingerprint)
    # Stage only known public archive paths, never node databases or keys.
    subprocess.run(['git','-C',str(root),'add','--','records.json','manifest.json','signed-manifest.json','shards'] if sizes else ['git','-C',str(root),'add','--','records.json','manifest.json','signed-manifest.json'],check=True)
    return dict(fingerprint=fingerprint,segments=len(sizes),payload_bytes=sum(sizes.values()),checkout=str(root),published=False)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',default='data');p.add_argument('--max-bytes',type=int,default=500*1024**2);p.add_argument('checkout');a=p.parse_args()
    print(json.dumps(prepare(Vault(a.root),a.checkout,a.max_bytes),indent=2))
