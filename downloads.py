"""Verified reconstruction from local storage, pinned peers and signed mirrors."""
import tempfile,json,hashlib
from vault import CHUNK,H
from peer import fetch
from auth import challenge,verify_inventory
from mirror import verify
from network import LIMIT,validate_inventory

def reconstruct(v,record,pins=None,mirrors=None,authenticated=False):
    from contextlib import ExitStack
    from transfer_client import TransferClient
    sessions=ExitStack();clients={}
    sources=[];archives=[]
    for url,pin in sorted((pins or {}).items()):
        try:
            if not url.startswith('https://'):continue
            nonce=challenge()
            _,raw=verify_inventory(json.loads(fetch(url,'/api/signed-inventory?nonce='+nonce,LIMIT)),nonce,pin)
            sources.append((url,validate_inventory(raw)['held']))
        except (OSError,ValueError,TypeError,KeyError):continue
    for url,pin in sorted((mirrors or {}).items()):
        try:
            if not url.startswith('https://'):continue
            archives.append((url,verify(json.loads(fetch(url,'/signed-manifest.json',LIMIT)),pin)['chunks']))
        except (OSError,ValueError,TypeError,KeyError):continue
    out=tempfile.TemporaryFile();sha=hashlib.sha256();total=0
    try:
        from manifests import segments
        for h,size in segments(record):
            try:
                b=v.get(h)
                if len(b)!=size:raise ValueError('size')
            except (OSError,ValueError):
                b=None
                candidates=[(u,'/chunks/'+h) for u,held in sources if held.get(h)==size]
                candidates += [(u,'/'+entries[h]['path']) for u,entries in archives if h in entries and entries[h]['size']==size]
                for u,path in candidates:
                    try:
                        if authenticated and path=='/chunks/'+h and u in (pins or {}):
                            if u not in clients:clients[u]=sessions.enter_context(TransferClient(v,u,pins[u],record['id']))
                            raw=clients[u].chunk(h,size)
                        else:raw=fetch(u,path,CHUNK)
                        if len(raw)==size and H(raw)==h:
                            b=raw
                            try:v.put(h,b)
                            except (OSError,ValueError):pass # quota or disk failure: still permit reconstruction
                            break
                    except (OSError,ValueError):continue
                if b is None:raise ValueError('unavailable segment '+h)
            out.write(b);sha.update(b);total+=len(b)
        if total!=record['file']['size'] or sha.hexdigest()!=record['file']['sha256']:raise ValueError('file integrity failure')
        out.seek(0);return out
    except BaseException:out.close();raise
    finally:sessions.close()
