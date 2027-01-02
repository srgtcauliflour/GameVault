"""Run a serving node and selective replication worker together."""
import argparse,json,threading,ssl
from contextlib import ExitStack
from vault import Vault,server
from placement import identity
from network import cycle
from discovery import Discovery
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',default='data');p.add_argument('--quota',type=int,default=10*1024**3)
    p.add_argument('--packed',action='store_true',help='Experimental packed-only storage; use a dedicated root')
    p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=8080)
    p.add_argument('--contribution-gate',action='store_true',help='Require local contribution for local game downloads')
    p.add_argument('--populate',action='store_true',help='Populate local contribution from reachable peers')
    p.add_argument('--replicas',type=int,default=10);p.add_argument('--interval',type=float,default=30)
    p.add_argument('--discover-lan',action='store_true',help='Trust unauthenticated LAN advertisements')
    p.add_argument('--pins',help='JSON file mapping trusted peer URLs to SHA256 public key fingerprints')
    p.add_argument('--tls-cert');p.add_argument('--tls-key');p.add_argument('--secure',action='store_true')
    p.add_argument('--mirrors',help='JSON mapping HTTPS archive URLs to trusted signing fingerprints')
    p.add_argument('--mirror-budget',type=int,default=32)
    p.add_argument('--advertise',help='Public HTTPS origin to sign and advertise')
    p.add_argument('--peer-exchange',action='store_true')
    p.add_argument('--enforce-version',action='store_true')
    p.add_argument('--release-policy',help='Initial signed release policy JSON')
    p.add_argument('--release-keys',help='JSON array of trusted release public keys; enables version observation')
    p.add_argument('--audit-interval',type=float,default=30)
    p.add_argument('--audit-budget',type=int,default=None)
    p.add_argument('--claim-budget',type=int,default=4,help='Community claim pages per cycle; zero disables')
    p.add_argument('--follow-trusted-endpoints',action='store_true',help='Opt in to signed endpoint changes for already pinned identities')
    p.add_argument('--max-download',type=int,default=2*1024**3,help='Maximum file bytes')
    p.add_argument('--download-budget',type=int,default=4*1024**3,help='Total reserved temporary download bytes')
    p.add_argument('--download-concurrency',type=int,default=2)
    p.add_argument('--health-interval',type=float,default=300)
    p.add_argument('--health-budget',type=int,default=32)
    p.add_argument('peers',nargs='*');a=p.parse_args()
    pins=None
    if a.pins:
        with open(a.pins) as fp:pins=json.load(fp)
        if not isinstance(pins,dict) or not all(isinstance(k,str) and isinstance(v,str) and len(v)==64 for k,v in pins.items()):p.error('invalid pins')
    if a.quota<0 or a.replicas<1 or a.interval<=0 or not 1<=a.port<=65535:p.error('invalid settings')
    if a.discover_lan and a.host!='0.0.0.0':p.error('LAN discovery requires explicit --host 0.0.0.0')
    if bool(a.tls_cert)!=bool(a.tls_key):p.error('TLS requires certificate and key')
    if a.secure and (not a.tls_cert or pins is None or a.discover_lan or any(not u.startswith('https://') or u not in pins for u in a.peers)):p.error('secure mode requires TLS, pinned HTTPS peers and no unsigned discovery')
    mirrors=None
    if a.mirrors:
        with open(a.mirrors) as fp:mirrors=json.load(fp)
        if not isinstance(mirrors,dict) or not all(isinstance(k,str) and k.startswith('https://') and isinstance(v,str) and len(v)==64 for k,v in mirrors.items()):p.error('invalid mirrors')
    if not 0<=a.mirror_budget<=4096:p.error('invalid mirror budget')
    if (a.advertise or a.peer_exchange or a.follow_trusted_endpoints) and not a.secure:p.error('peer exchange requires secure mode')
    if min(a.max_download,a.download_budget,a.download_concurrency,a.health_interval)<=0 or not 0<=a.health_budget<=4096:p.error('invalid download or health settings')
    if not 0<=a.claim_budget<=32:p.error('invalid claim budget')
    if (a.audit_budget is not None and not 1<=a.audit_budget<=4096) or not 0<a.audit_interval<=86400:p.error('invalid audit settings')
    from claim_sync import ClaimSync
    claim_sync=ClaimSync()
    if a.packed:
        from packed_vault import PackedVault
        v=PackedVault(a.root,a.quota)
    else:v=Vault(a.root,a.quota)
    release_keys=None
    if a.release_keys:
        from vault import valid_hash
        with open(a.release_keys) as fp:raw=json.load(fp)
        if not a.secure or not isinstance(raw,list) or not all(map(valid_hash,raw)) or len(set(raw))<2:p.error('release observation requires secure mode and two trusted keys')
        release_keys=set(raw)
    if (a.enforce_version or a.release_policy) and release_keys is None:p.error('release keys required')
    if a.release_policy:
        from version_negotiation import remember as remember_policy
        with open(a.release_policy,'rb') as fp:remember_policy(v,json.loads(fp.read(65537)),release_keys)
    health_state={};next_health=0
    import time
    from connectivity import RetryPool,trusted_endpoints
    retries=RetryPool()
    configured_pins=dict(pins or {})
    if a.advertise:
        from directory import endpoint
        endpoint(a.advertise)
    with ExitStack() as stack:
        from audit_worker import AuditWorker
        auditor=stack.enter_context(v.backend.audit_worker(a.audit_interval,a.audit_budget or 64) if a.packed else AuditWorker(v,a.audit_interval,a.audit_budget))
        s=stack.enter_context(server(v,a.host,a.port,pins=pins,mirrors=mirrors,max_download=a.max_download,download_budget=a.download_budget,concurrency=a.download_concurrency,health_state=health_state,contribution_gate=a.contribution_gate,release_keys=release_keys,enforce_version=a.enforce_version))
        if a.tls_cert:
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_2
            ctx.load_cert_chain(a.tls_cert,a.tls_key);s.socket=ctx.wrap_socket(s.socket,server_side=True)
        t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
        stack.callback(t.join);stack.callback(s.shutdown)
        d=stack.enter_context(Discovery(identity(v),a.port)) if a.discover_lan else None
        try:
            while True:
                if a.advertise:
                    from directory import announce,remember
                    remember(v,announce(v,a.advertise))
                if pins is not None:
                    updated=trusted_endpoints(v,configured_pins,a.follow_trusted_endpoints)
                    pins.clear();pins.update(updated)
                peers=sorted(set(a.peers+list(pins or {})+(d.registry.urls() if d else [])))
                attempted=retries.ready(peers)
                reports={};local_status='not-enforced'
                admitted=attempted
                if a.enforce_version:
                    from version_negotiation import admission
                    admitted,reports,local_status=admission(v,attempted,pins,release_keys)
                result=cycle(v,admitted,a.replicas,pins=pins,populate=a.populate,authenticated=a.enforce_version,background_audit=True)
                result['audit_error']=auditor.error
                if a.enforce_version:result['version_admission']=dict(local=local_status,peers=reports,admitted=admitted)
                retries.update(admitted,result['reachable'])
                result['community_claims']=claim_sync.cycle(v,result['reachable'],a.claim_budget)
                if release_keys is not None and not a.enforce_version:
                    from version_negotiation import observe
                    result['versions']=observe(v,result['reachable'],pins,release_keys)
                result['deferred_peers']=len(peers)-len(attempted)
                if mirrors:
                    from mirror import recover
                    result['archive']=recover(v,mirrors,a.mirror_budget,only=set(result['failed']+result['repair_failed']))
                if a.peer_exchange and not a.enforce_version:
                    from directory import exchange
                    result['discovery']=exchange(v,pins)
                if time.monotonic()>=next_health:
                    from health import inspect
                    try:
                        snapshot=inspect(v,{u:pins[u] for u in admitted} if a.enforce_version else pins or {},a.health_budget,a.replicas,authenticated=a.enforce_version)
                        health_state['snapshot']=dict(status='ok',observed_at=int(time.time()),target=snapshot['target'],games=snapshot['games'],remote_checks=snapshot['remote_checks'])
                    except (OSError,ValueError,TypeError,KeyError):
                        health_state['snapshot']={'status':'unavailable'}
                    next_health=time.monotonic()+a.health_interval
                print(json.dumps(result),flush=True)
                threading.Event().wait(a.interval)
        except KeyboardInterrupt:pass
if __name__=='__main__':main()
