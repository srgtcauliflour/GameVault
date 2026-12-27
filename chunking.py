"""Experimental bounded content-defined segmentation, independent of v1 ledger."""
import hashlib
MIN=64*1024
AVG=256*1024
MAX=1024*1024
TABLE=tuple(int.from_bytes(hashlib.sha256(bytes([i])).digest()[:8],'little') for i in range(256))
MASK=(1<<64)-1
def chunks(stream):
    buf=bytearray();state=0
    while True:
        block=stream.read(65536)
        if not block:break
        for b in block:
            buf.append(b);state=((state<<1)+TABLE[b])&MASK
            if len(buf)>=MAX or (len(buf)>=MIN and state&(AVG-1)==0):
                yield bytes(buf);buf.clear();state=0
    if buf:yield bytes(buf)
def manifest(stream,put):
    full=hashlib.sha256();size=0;parts=[]
    for b in chunks(stream):
        h=hashlib.sha256(b).hexdigest();put(h,b);full.update(b);size+=len(b)
        parts.append(dict(sha256=h,size=len(b)))
    return dict(algorithm='gear-v1',sha256=full.hexdigest(),size=size,segments=parts)
def reconstruct(m,get,out):
    from vault import valid_hash
    if m.get('algorithm')!='gear-v1' or not valid_hash(m.get('sha256')) or type(m.get('size')) is not int or m['size']<0:raise ValueError('manifest')
    full=hashlib.sha256();size=0
    for p in m['segments']:
        if not valid_hash(p['sha256']) or type(p['size']) is not int or not 0<p['size']<=MAX:raise ValueError('segment')
        b=get(p['sha256'])
        if len(b)!=p['size'] or hashlib.sha256(b).hexdigest()!=p['sha256']:raise ValueError('segment integrity')
        size+=len(b)
        if size>m['size']:raise ValueError('size overflow')
        full.update(b);out.write(b)
    if size!=m['size'] or full.hexdigest()!=m['sha256']:raise ValueError('file integrity')
