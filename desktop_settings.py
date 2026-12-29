import json,os,tempfile,sys
from pathlib import Path
from urllib.parse import urlsplit
from vault import valid_hash
def defaults():
    return dict(root=str(Path.home()/'GameVault'),quota=50,peers='',pins='',cert='',key='',secure=False,auto_update=True)
def validate(s):
    if not isinstance(s,dict):raise ValueError('settings object required')
    s=dict(defaults(),**s)
    if not all(isinstance(s[k],str) for k in ('root','peers','pins','cert','key')) or not s['root'].strip():raise ValueError('invalid paths')
    if type(s['quota']) is not int or not 0<=s['quota']<=2**30:raise ValueError('invalid quota')
    if type(s['auto_update']) is not bool:raise ValueError('invalid automatic update flag')
    if type(s['secure']) is not bool:raise ValueError('invalid secure flag')
    return {k:s[k] for k in defaults()}
def load(path):
    try:return validate(json.loads(Path(path).read_text(encoding='utf-8')))
    except FileNotFoundError:return defaults()
def save(path,s):
    s=validate(s);p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=p.parent,delete=False) as fp:
        name=fp.name;json.dump(s,fp,indent=2)
    try:os.replace(name,p)
    finally:Path(name).unlink(missing_ok=True)
def command(s):
    s=validate(s);peers=s['peers'].split()
    for u in peers:
        p=urlsplit(u)
        if p.scheme not in ('http','https') or not p.hostname or p.username or p.password or p.query or p.fragment:raise ValueError('invalid peer URL')
    args=([sys.executable,'--node'] if getattr(sys,'frozen',False) else [sys.executable,str(Path(__file__).with_name('node.py'))])+['--root',s['root'],'--quota',str(s['quota']*1024**3),'--host','127.0.0.1']
    if s['secure']:
        if not all(s[k] and Path(s[k]).is_file() for k in ('pins','cert','key')):raise ValueError('secure mode requires pins, TLS certificate and key files')
        pins=json.loads(Path(s['pins']).read_text(encoding='utf-8'))
        if not isinstance(pins,dict) or not all(u.startswith('https://') and valid_hash(fp) for u,fp in pins.items()) or any(u not in pins for u in peers):raise ValueError('invalid or missing HTTPS pins')
        args+=['--secure','--pins',s['pins'],'--tls-cert',s['cert'],'--tls-key',s['key']]
    return args+['--populate','--contribution-gate','--']+peers
def statistics(v):
    records=v.records();used=sum(p.stat().st_size for p in v.chunks.iterdir() if valid_hash(p.name) and p.is_file())
    return dict(records=len(records),platforms=len({r['game']['platform'] for r in records}),used=used,quota=v.quota)
