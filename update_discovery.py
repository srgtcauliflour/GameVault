"""Discover artifacts directly from the official GitHub release selected by policy."""
import json,platform,re,urllib.request
from update_artifacts import GITHUB_RELEASE,ReleaseRedirect,verify,TARGETS
def target():
    system={'Windows':'windows','Linux':'linux','Darwin':'macos'}.get(platform.system())
    arch={'amd64':'x86_64','x86_64':'x86_64','aarch64':'arm64','arm64':'arm64'}.get(platform.machine().lower())
    result=f'{system}-{arch}'
    if result not in TARGETS:raise ValueError('unsupported update platform')
    return result
def discover(policy,trusted_keys):
    """Caller must provide the current verified release policy, not untrusted latest tag."""
    version=policy['version']
    if not isinstance(version,str) or not re.fullmatch(r'[0-9]+\.[0-9]+[a-z]?\.[0-9]+(?:[a-z0-9.]+)?',version):raise ValueError('version')
    url=GITHUB_RELEASE+'v'+version+'/update-manifest.json'
    with urllib.request.build_opener(ReleaseRedirect()).open(url,timeout=20) as response:raw=response.read(65537)
    if len(raw)>65536:raise ValueError('manifest too large')
    envelope=json.loads(raw)
    body=verify(envelope,policy,trusted_keys)
    return envelope,body['artifacts'].get(target())
