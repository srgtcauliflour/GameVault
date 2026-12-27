"""Read-only interrupted ingestion diagnostics; never delete chunks."""
from vault import valid_hash
from repair import manifest_sizes
from locking import storage_lock
def inspect(v):
    with storage_lock(v.root/'ingestion.lock'):
        referenced=manifest_sizes(v)
        unreferenced=[];staging=[]
        for p in v.chunks.iterdir():
            if valid_hash(p.name) and p.name not in referenced:
                unreferenced.append(p.name)
        for p in v.root.glob('ingest-*'):
            if p.is_dir() and not p.is_symlink():staging.append(p.name)
        return dict(unreferenced=sorted(unreferenced),interrupted_staging=sorted(staging),deleted=0)
