"""Reproducible synthetic benchmark using the production chunker."""
import hashlib,io,json,random
from chunking import chunks
from vault import CHUNK
def benchmark():
    data=random.Random(29).randbytes(4*1024*1024)
    modified=b'inserted bytes'+data
    def fixed(stream):return iter(lambda:stream.read(CHUNK),b'')
    result={}
    for name,split in [('fixed',fixed),('gear-v1',chunks)]:
        a=list(split(io.BytesIO(data)));b=list(split(io.BytesIO(modified)))
        assert b''.join(a)==data and b''.join(b)==modified
        first={hashlib.sha256(x).hexdigest():len(x) for x in a}
        second={hashlib.sha256(x).hexdigest():len(x) for x in b}
        result[name]=dict(original_segments=len(a),modified_segments=len(b),additional_bytes=sum(n for h,n in second.items() if h not in first),combined_bytes=sum((first|second).values()))
    return result
if __name__=='__main__':print(json.dumps(benchmark(),indent=2))
