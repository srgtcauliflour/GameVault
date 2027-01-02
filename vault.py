import hashlib,json,sqlite3,os,time,urllib.request, argparse
from pathlib import Path
from contextlib import contextmanager
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlparse,unquote
CHUNK=1024*1024
H=lambda b:hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def digest(x):return H(canonical(x))
def valid_hash(x):return isinstance(x,str) and len(x)==64 and all(c in '0123456789abcdef' for c in x)
class Vault:
 storage_mode='loose'
 def __init__(self,root,quota=10*1024**3):
  from chunk_store import ChunkStore
  self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True);self.chunks=ChunkStore(self.root/'chunks');self.quota=quota;self.db=self.root/'ledger.sqlite'
  from locking import storage_lock
  with storage_lock(self.root/'storage.lock'):
   with self.conn() as c:
    c.execute('BEGIN IMMEDIATE')
    c.execute('CREATE TABLE IF NOT EXISTS storage_mode(slot INTEGER PRIMARY KEY,mode TEXT NOT NULL)')
    row=c.execute('SELECT mode FROM storage_mode WHERE slot=1').fetchone()
    if row and row[0]!=self.storage_mode:raise ValueError('storage mode mismatch')
    if self.storage_mode=='packed' and any(self.chunks.iterdir()):raise ValueError('loose data present')
    if self.storage_mode=='loose' and (self.root/'packs').exists() and not row:raise ValueError('unclassified packed root')
    c.execute('INSERT OR IGNORE INTO storage_mode VALUES (1,?)',(self.storage_mode,))
    c.execute('CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY, body TEXT NOT NULL)')
 @contextmanager
 def conn(self):
  c=sqlite3.connect(self.db,timeout=30)
  try:
   with c:yield c
  finally:c.close()
 def records(self):
  with self.conn() as c:return [json.loads(r[0]) for r in c.execute('SELECT body FROM records ORDER BY id')]
 def put(self,h,b):
  from locking import storage_lock
  with storage_lock(self.root/'storage.lock'):
   self._put_locked(h,b)
 def _put_locked(self,h,b):
  if not valid_hash(h) or H(b)!=h or not 0<len(b)<=CHUNK:raise ValueError('invalid chunk')
  p=self.chunks/h
  from chunk_inventory import record_put
  if p.exists() and H(p.read_bytes())==h:
   record_put(self,h,p,len(b));return
  import tempfile
  from capacity import reserve
  reserve(self,p.stat().st_size if p.exists() else 0,len(b))
  p.parent.mkdir(parents=True,exist_ok=True)
  tmp=None
  try:
   with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
    tmp=f.name;f.write(b);f.flush();os.fsync(f.fileno())
   os.replace(tmp,p)
   record_put(self,h,p,len(b),finish_reservation=True)
  finally:
   if tmp is not None:Path(tmp).unlink(missing_ok=True)
 def get(self,h):
  if not valid_hash(h):raise ValueError('invalid hash')
  b=(self.chunks/h).read_bytes()
  if H(b)!=h:raise ValueError('corrupt chunk')
  return b
 def accept(self,r):
  if not isinstance(r,dict) or set(r)!= {'id','version','parents','game','file','rights'}:raise ValueError('record fields')
  body={k:v for k,v in r.items() if k!='id'}
  if r['id']!=digest(body) or r['version'] not in (1,2):raise ValueError('record hash/version')
  p=r['parents'];g=r['game'];f=r['file']
  if not isinstance(p,list) or len(p)>1024 or not all(map(valid_hash,p)) or p!=sorted(set(p)):raise ValueError('parents')
  if not isinstance(g,dict) or set(g)!= {'title','platform','region','revision'} or not all(isinstance(v,str) and 0<len(v)<=256 for v in g.values()):raise ValueError('metadata')
  if r['rights'] not in ('public-domain','open-license','authorized'):raise ValueError('rights')
  from manifests import segments
  segments(r)
  with self.conn() as c:
   for parent in p:
    if not c.execute('SELECT 1 FROM records WHERE id=?',(parent,)).fetchone():raise ValueError('missing parent')
   from catalogue_index import init,insert
   init(c)
   ready=c.execute('SELECT ready FROM catalogue_index_state WHERE slot=1').fetchone()
   c.execute('INSERT OR IGNORE INTO records VALUES (?,?)',(r['id'],canonical(r).decode()))
   insert(c,r)
   if ready:c.execute('INSERT OR REPLACE INTO catalogue_index_state VALUES (1,1)')
 def heads(self):
  rs=self.records();return sorted({r['id'] for r in rs}-{p for r in rs for p in r['parents']})
 def add(self,path,game,rights,content_defined=True):
  from locking import storage_lock
  with storage_lock(self.root/'ingestion.lock'):
   return self._add(path,game,rights,content_defined)
 def _add(self,path,game,rights,content_defined=True):
  if not isinstance(game,dict) or set(game)!={'title','platform','region','revision'} or not all(isinstance(x,str) and 0<len(x)<=256 for x in game.values()):raise ValueError('metadata')
  if rights not in ('public-domain','open-license','authorized'):raise ValueError('rights')
  # Check exact content before writing alternative segmentation.
  pre=hashlib.sha256();expected_size=0
  with open(path,'rb') as source:
   while block:=source.read(CHUNK):pre.update(block);expected_size+=len(block)
  if not expected_size:raise ValueError('empty file')
  from manifests import segments
  for existing in self.records():
   if existing['file']['sha256']!=pre.hexdigest() or existing['file']['size']!=expected_size:continue
   try:
    check=hashlib.sha256()
    for h,n in segments(existing):
     b=self.get(h)
     if len(b)!=n:raise ValueError('segment size')
     check.update(b)
    if check.hexdigest()!=pre.hexdigest():continue
   except (OSError,ValueError):continue
   if existing['game']==game and existing['rights']==rights:return existing
   body=dict(version=existing['version'],parents=self.heads(),game=game,file=existing['file'],rights=rights)
   record=dict(body,id=digest(body));self.accept(record);return record
  hashes=[];sha=hashlib.sha256();size=0;lengths=[]
  import tempfile
  with tempfile.TemporaryDirectory(dir=self.root,prefix='ingest-') as staging:
   staged=Path(staging)
   with open(path,'rb') as f:
    if content_defined:
     from chunking import chunks
     blocks=chunks(f)
    else:blocks=iter(lambda:f.read(CHUNK),b'')
    for b in blocks:
     sha.update(b);size+=len(b);h=H(b);hashes.append(h);lengths.append(len(b))
     try:
      if len(self.get(h))==len(b):continue
     except (OSError,ValueError):pass
     if not (staged/h).exists():(staged/h).write_bytes(b)
   if size!=expected_size or sha.hexdigest()!=pre.hexdigest():raise ValueError('source changed during ingestion')
   file=dict(sha256=sha.hexdigest(),size=size,chunks=hashes)
   if content_defined:file.update(lengths=lengths,algorithm='gear-v1')
   body=dict(version=2 if content_defined else 1,parents=self.heads(),game=game,file=file,rights=rights);r=dict(body,id=digest(body))
   segments(r)
   from locking import storage_lock
   with storage_lock(self.root/'storage.lock'):
    self._admit_staged(staged)
    for p in staged.iterdir():self._put_locked(p.name,p.read_bytes())
    self.accept(r);return r
 def _admit_staged(self,staged):
  used=sum(p.stat().st_size for p in self.chunks.iterdir() if valid_hash(p.name))
  extra=sum(p.stat().st_size-((self.chunks/p.name).stat().st_size if (self.chunks/p.name).exists() else 0) for p in staged.iterdir())
  if used+extra>self.quota:raise ValueError('quota exceeded')
 def restore(self,r,path):
  sha=hashlib.sha256();size=0;tmp=Path(str(path)+'.partial')
  try:
   with tmp.open('wb') as f:
    from manifests import segments
    for h,n in segments(r):
     b=self.get(h)
     if len(b)!=n:raise ValueError('segment size')
     f.write(b);sha.update(b);size+=len(b)
   if sha.hexdigest()!=r['file']['sha256'] or size!=r['file']['size']:raise ValueError('file integrity failure')
   os.replace(tmp,path)
  finally:tmp.unlink(missing_ok=True)
 def sync(self,peer):
  def fetch(path):
   with urllib.request.urlopen(peer.rstrip('/')+path,timeout=10) as f:return f.read()
  pending=json.loads(fetch('/api/records'));known={r['id'] for r in self.records()};pending=[r for r in pending if r['id'] not in known]
  while pending:
   ready=[r for r in pending if all(p in known for p in r['parents'])]
   if not ready:raise ValueError('unresolved parents')
   for r in ready:self.accept(r);known.add(r['id']);pending.remove(r)
  missing=[]
  for h in sorted({h for r in self.records() for h in r['file']['chunks']}):
   try:self.get(h);continue
   except (OSError,ValueError):pass
   try:self.put(h,fetch('/chunks/'+h))
   except (OSError,ValueError):missing.append(h)
  return missing
 def export(self,dest):
  d=Path(dest);d.mkdir(parents=True,exist_ok=True);(d/'chunks').mkdir(exist_ok=True);(d/'api').mkdir(exist_ok=True)
  rs=self.records();(d/'api'/'records').write_bytes(canonical(rs));missing=[]
  for h in sorted({h for r in rs for h in r['file']['chunks']}):
   try:(d/'chunks'/h).write_bytes(self.get(h))
   except (OSError,ValueError):missing.append(h)
  return missing

def server(v,host,port,pins=None,mirrors=None,max_download=2*1024**3,download_budget=4*1024**3,concurrency=2,health_state=None,contribution_gate=False,release_keys=None,enforce_version=False,catalogue_only=False):
 import shutil,threading,tempfile
 from limits import DownloadBudget
 budget=DownloadBudget(max_download,download_budget,concurrency)
 health_state=health_state if health_state is not None else {}
 class Handler(BaseHTTPRequestHandler):
  def do_POST(self):
   if catalogue_only:self.send_error(404);return
   if urlparse(self.path).path!='/api/transfer' or release_keys is None:self.send_error(404);return
   try:
    n=int(self.headers.get('Content-Length','0'))
    if not 0<n<=8192:self.send_error(413);return
    self.connection.settimeout(15)
    from transfer_transport import handle
    b,typ=handle(v,json.loads(self.rfile.read(n)),pins or {},release_keys)
    self.send_response(200);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
   except (OSError,ValueError,TypeError,KeyError):self.send_error(403,'Transfer denied')
  def do_GET(self):
   path=urlparse(self.path).path
   if catalogue_only:
    if self.headers.get('Host')!='127.0.0.1:'+str(self.server.server_port):self.send_error(403);return
    if path not in ('/','/api/catalogue/search','/api/explorer-mode'):self.send_error(404);return
   try:
    if path=='/':b=Path(__file__).with_name('index.html').read_bytes();typ='text/html'
    elif path=='/api/explorer-mode':b=canonical({'catalogue_only':catalogue_only});typ='application/json'
    elif path=='/api/version':
     from version_negotiation import announce
     from urllib.parse import parse_qs
     b=canonical(announce(v,parse_qs(urlparse(self.path).query).get('nonce',[''])[0]));typ='application/json'
    elif path=='/api/signed-inventory':
     from auth import sign_inventory
     from urllib.parse import parse_qs
     nonce=parse_qs(urlparse(self.path).query).get('nonce',[''])[0]
     b=canonical(sign_inventory(v,nonce));typ='application/json'
    elif path=='/api/community-claims':
     from community_claims import page
     from urllib.parse import parse_qs
     b=canonical(page(v,parse_qs(urlparse(self.path).query).get('after',[''])[0]));typ='application/json'
    elif path=='/api/peers':
     from directory import entries
     b=canonical(entries(v));typ='application/json'
    elif path=='/api/inventory-meta':
     from inventory_exchange import advertise
     from urllib.parse import parse_qs
     try:
      q=parse_qs(urlparse(self.path).query,max_num_fields=1)
      if set(q)!={'nonce'} or len(q['nonce'])!=1:raise ValueError('query')
      b=canonical(advertise(v,q['nonce'][0]));typ='application/json'
     except ValueError:self.send_error(400,'Invalid inventory metadata request');return
    elif path=='/api/signed-chunk-changes':
     from inventory_exchange import sign
     from urllib.parse import parse_qs
     try:
      q=parse_qs(urlparse(self.path).query,max_num_fields=3)
      if not set(q)<= {'epoch','after','nonce'} or any(len(x)!=1 for x in q.values()):raise ValueError('query')
      b=canonical(sign(v,q.get('nonce',[''])[0],q.get('epoch',[''])[0],int(q.get('after',['0'])[0])));typ='application/json'
     except ValueError:self.send_error(400,'Invalid inventory proof request');return
    elif path=='/api/chunk-changes':
     from chunk_inventory import page
     from urllib.parse import parse_qs
     try:
      q=parse_qs(urlparse(self.path).query,max_num_fields=2)
      if not set(q)<= {'epoch','after'} or any(len(x)!=1 for x in q.values()):raise ValueError('query')
      b=canonical(page(v,q.get('epoch',[''])[0],int(q.get('after',['0'])[0])));typ='application/json'
     except ValueError:self.send_error(400,'Invalid inventory cursor');return
    elif path=='/api/inventory':
     from placement import inventory
     b=canonical(inventory(v));typ='application/json'
    elif path=='/api/health':b=canonical(health_state.get('snapshot',{'status':'pending'}));typ='application/json'
    elif path=='/api/contribution':
     from policy import local_contribution
     b=canonical(local_contribution(v));typ='application/json'
    elif path.startswith('/download/'):
     if contribution_gate:
      from ipaddress import ip_address
      from policy import local_contribution
      if not ip_address(self.client_address[0]).is_loopback or not local_contribution(v)['eligible']:
       self.send_error(403,'Local verified contribution required');return
     rid=path.split('/')[-1]
     r=next((r for r in v.records() if r['id']==rid),None)
     if r is None:self.send_error(404);return
     size=r['file']['size']
     if size>max_download or size>download_budget:self.send_error(413);return
     if not budget.acquire(size,shutil.disk_usage(tempfile.gettempdir()).free):self.send_error(503);return
     try:
      from downloads import reconstruct
      with reconstruct(v,r,pins,mirrors,authenticated=release_keys is not None) as stream:
       self.send_response(200);self.send_header('Content-Type','application/octet-stream');self.send_header('Content-Length',str(r['file']['size']));self.send_header('Content-Disposition','attachment; filename="'+rid+'.bin"');self.end_headers();shutil.copyfileobj(stream,self.wfile)
     finally:budget.release(size)
     return
    elif path=='/api/catalogue/search':
     from catalogue_index import search
     from urllib.parse import parse_qs
     try:
      if len(self.path)>4096:raise ValueError('query too long')
      q=parse_qs(urlparse(self.path).query,max_num_fields=8)
      if any(len(x)!=1 for x in q.values()) or not set(q)<= {'q','platform','region','revision','sort','page','limit'}:raise ValueError('query fields')
      args={k:x[0] for k,x in q.items()}
      for k in ('page','limit'):
       if k in args:args[k]=int(args[k])
      b=canonical(search(v,**args));typ='application/json'
     except ValueError:self.send_error(400,'Invalid catalogue query');return
    elif path=='/api/catalogue':
     from catalogue import project
     from release_metadata import resolve,entries
     records=v.records();cat=project(records);cat['relationships']=resolve(cat,entries(v))
     from reference_index import catalogue_claims
     cat['reference_claims']=catalogue_claims(v,records)
     from community_catalogue import project_claims
     cat['community_claims']=project_claims(v,records)
     b=canonical(cat);typ='application/json'
    elif path in ('/api/signed-ledger-summary','/api/signed-ledger-prefix'):
     from reconcile_scheduler import sign
     from urllib.parse import parse_qs
     try:
      q=parse_qs(urlparse(self.path).query,max_num_fields=2)
      if not set(q)<= {'prefix','nonce'} or any(len(x)!=1 for x in q.values()):raise ValueError('query')
      b=canonical(sign(v,path.rsplit('-',1)[1],q.get('prefix',[''])[0],q.get('nonce',[''])[0]));typ='application/json'
     except ValueError:self.send_error(400,'Invalid reconciliation proof request');return
    elif path in ('/api/ledger-summary','/api/ledger-prefix'):
     from ledger_reconcile import summary,records
     from urllib.parse import parse_qs
     try:
      q=parse_qs(urlparse(self.path).query,max_num_fields=1)
      if not set(q)<= {'prefix'} or any(len(x)!=1 for x in q.values()):raise ValueError('query')
      prefix=q.get('prefix',[''])[0]
      b=canonical(summary(v,prefix) if path=='/api/ledger-summary' else records(v,prefix));typ='application/json'
     except ValueError:self.send_error(400,'Invalid ledger prefix');return
    elif path=='/api/signed-ledger-page':
     from ledger_proof import sign
     from urllib.parse import parse_qs
     try:
      q=parse_qs(urlparse(self.path).query,max_num_fields=3)
      if not set(q)<= {'after','epoch','nonce'} or any(len(x)!=1 for x in q.values()):raise ValueError('query')
      b=canonical(sign(v,q.get('nonce',[''])[0],int(q.get('after',['0'])[0]),q.get('epoch',[''])[0]));typ='application/json'
     except ValueError:self.send_error(400,'Invalid ledger proof request');return
    elif path=='/api/ledger-page':
     from ledger_sync import page
     from urllib.parse import parse_qs
     try:
      q=parse_qs(urlparse(self.path).query,max_num_fields=2)
      if not set(q)<= {'after','epoch'} or any(len(x)!=1 for x in q.values()):raise ValueError('query')
      b=canonical(page(v,int(q.get('after',['0'])[0]),q.get('epoch',[''])[0]));typ='application/json'
     except ValueError:self.send_error(400,'Invalid ledger page');return
    elif path=='/api/records':b=canonical(v.records());typ='application/json'
    elif path.startswith('/chunks/'):
     if enforce_version:self.send_error(403,'Authenticated transfer required');return
     b=v.get(path.split('/')[-1]);typ='application/octet-stream'
    else:self.send_error(404);return
    self.send_response(200);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
   except (OSError,ValueError):self.send_error(404)
 return ThreadingHTTPServer((host,port),Handler)
def serve(v,host,port):
 with server(v,host,port) as s:s.serve_forever()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--root',default='data');p.add_argument('--quota',type=int,default=10*1024**3);s=p.add_subparsers(dest='cmd',required=True)
 a=s.add_parser('add');a.add_argument('path');a.add_argument('--title',required=True);a.add_argument('--platform',required=True);a.add_argument('--region',default='Unknown');a.add_argument('--revision',default='Unknown');a.add_argument('--rights',required=True,choices=['public-domain','open-license','authorized'])
 a=s.add_parser('sign-claim');a.add_argument('id');a.add_argument('--title',required=True);a.add_argument('--platform',required=True)
 a=s.add_parser('import-claim');a.add_argument('path')
 a=s.add_parser('import-dat');a.add_argument('path')
 a=s.add_parser('verify-fingerprint');a.add_argument('id')
 a=s.add_parser('identify');a.add_argument('path');a.add_argument('--references');a.add_argument('--dat',action='append',default=[])
 a=s.add_parser('serve');a.add_argument('--host',default='127.0.0.1');a.add_argument('--port',type=int,default=8080)
 a=s.add_parser('sync');a.add_argument('peer');a=s.add_parser('export');a.add_argument('destination');a=s.add_parser('restore');a.add_argument('id');a.add_argument('path');s.add_parser('list');args=p.parse_args();v=Vault(args.root,args.quota)
 if args.cmd=='add':print(json.dumps(v.add(args.path,{k:getattr(args,k) for k in ('title','platform','region','revision')},args.rights),indent=2))
 elif args.cmd=='sign-claim':
  from community_claims import sign,accept
  record=next((r for r in v.records() if r['id']==args.id),None)
  if record is None:raise ValueError('unknown record')
  claim=sign(v,record['file']['sha256'],record['file']['size'],args.title,args.platform);accept(v,claim);print(json.dumps(claim,indent=2))
 elif args.cmd=='import-claim':
  from community_claims import accept
  with open(args.path,'rb') as f:raw=f.read(8193)
  if len(raw)>8192:raise ValueError('claim too large')
  print(json.dumps(dict(added=accept(v,json.loads(raw)))))
 elif args.cmd=='import-dat':
  from reference_index import import_dat
  print(json.dumps(import_dat(v,args.path),indent=2))
 elif args.cmd=='verify-fingerprint':
  from verified_fingerprints import verify
  record=next((r for r in v.records() if r['id']==args.id),None)
  if record is None:raise ValueError('unknown record')
  print(json.dumps(verify(v,record),indent=2))
 elif args.cmd=='identify':
  from identification import identify,match
  fingerprint=identify(args.path)
  from reference_index import lookup
  fingerprint['indexed_references']=lookup(v,fingerprint)
  refs=[]
  if args.references:
   with open(args.references,'rb') as f:raw=f.read(16*1024*1024+1)
   if len(raw)>16*1024*1024:raise ValueError('reference file too large')
   from reference_dat import validate
   entries=json.loads(raw)
   if not isinstance(entries,list):raise ValueError('reference array required')
   refs.extend(validate(e) for e in entries)
  if args.dat:
   from reference_dat import load
   for path in args.dat:refs.extend(load(path))
  if args.references or args.dat:fingerprint['reference_result']=match(fingerprint,refs)
  print(json.dumps(fingerprint,indent=2))
 elif args.cmd=='serve':serve(v,args.host,args.port)
 elif args.cmd=='sync':print('Missing:',v.sync(args.peer))
 elif args.cmd=='export':print('Missing:',v.export(args.destination))
 elif args.cmd=='restore':v.restore(next(r for r in v.records() if r['id']==args.id),args.path)
 else:print(json.dumps(v.records(),indent=2))
