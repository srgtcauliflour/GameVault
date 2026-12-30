"""Hash-sharded chunk directory with flat-layout read fallback."""
import os
from pathlib import Path
def is_hash(h):
    return isinstance(h,str) and len(h)==64 and all(c in '0123456789abcdef' for c in h)
class ChunkStore:
    def __init__(self,root):
        self.root=Path(root)
        self.root.mkdir(parents=True,exist_ok=True)
    def __fspath__(self):return os.fspath(self.root)
    def __str__(self):return str(self.root)
    def __truediv__(self,h):
        if not is_hash(h):return self.root/h
        flat=self.root/h
        if flat.exists():return flat
        return self.root/h[:2]/h[2:4]/h
    def iterdir(self):
        for p in self.root.iterdir():
            if is_hash(p.name):
                yield p
            elif len(p.name)==2 and all(x in '0123456789abcdef' for x in p.name) and p.is_dir() and not p.is_symlink():
                for q in p.iterdir():
                    if len(q.name)!=2 or not all(x in '0123456789abcdef' for x in q.name) or not q.is_dir() or q.is_symlink():continue
                    for f in q.iterdir():
                        if is_hash(f.name) and f.name[:4]==p.name+q.name and not (self.root/f.name).exists():yield f
            else:yield p
