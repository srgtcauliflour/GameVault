"""Reproducible local storage benchmark; synthetic authorized data only."""
import argparse,json,random,tempfile,time,platform
from pathlib import Path
from vault import Vault,H
from packed_vault import PackedVault
from placement import inventory

def run(count=256,size=256*1024):
    if not 1<=count<=100000 or not 1<=size<=1024**2:raise ValueError('benchmark bounds')
    results={}
    with tempfile.TemporaryDirectory() as d:
        for cls in (Vault,PackedVault):
            root=Path(d)/cls.__name__;v=cls(root,count*(size+36)+1024**2)
            rng=random.Random(57);hashes=[]
            start=time.perf_counter()
            for _ in range(count):
                b=rng.randbytes(size);h=H(b);v.put(h,b);hashes.append(h)
            write=time.perf_counter()-start
            start=time.perf_counter()
            for h in hashes:assert H(v.get(h))==h
            read=time.perf_counter()-start
            start=time.perf_counter();inv=inventory(v);scan=time.perf_counter()-start
            assert len(inv['held'])==count
            results[cls.__name__]=dict(write_seconds=write,read_seconds=read,inventory_seconds=scan,physical_bytes=v.quota-inv['free'],data_files=sum(1 for p in (root/('packs' if cls is PackedVault else 'chunks')).rglob('*') if p.is_file()))
    return dict(platform=platform.platform(),python=platform.python_version(),count=count,segment_bytes=size,results=results)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--count',type=int,default=256);p.add_argument('--size',type=int,default=256*1024);a=p.parse_args()
    print(json.dumps(run(a.count,a.size),indent=2))
