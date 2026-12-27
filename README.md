# GameVault 0.2
Leaderless video game preservation. Python 3.10+, Linux/macOS. No currency, mining or master node. Only distribute authorized games. No ROMs included.
## Run
    python -m unittest -v
    python vault.py --root node-a add demo.bin --title Demo --platform Homebrew --rights authorized
    python vault.py --root node-a serve --port 8080
    python peer.py --root node-b --once http://127.0.0.1:8080
    python vault.py --root node-a export mirror
Create demo.bin from arbitrary test bytes. Explorer: http://localhost:8080. Use trusted peers only; do not expose publicly.
## Protocol
Canonical compact sorted UTF-8 JSON; SHA-256 record IDs and parent links form a DAG, not Byzantine consensus. Fixed 1 MiB chunks and whole-file hash. Identical bytes deduplicate; metadata aliases may coexist. Quota covers chunk bytes only. GitHub export is optional and reports missing chunks. No unlimited GitHub capacity or permanence guarantee.
## Roadmap
Signed identities, replaceable bootstrap and LAN discovery, encrypted transport, inventory exchange, quota-aware rendezvous placement, replica audits and repair, multi-source streaming downloads, independent verified archive mirrors. No automatic deletion until replacement verified. See HANDOFF.md.

## Selective replication (experimental v0.4)
Run the server on each node and in another terminal run:

    python network.py --root node-b --quota 1073741824 --replicas 5 http://127.0.0.1:8080

Each cycle exchanges verified local inventories, imports ledger records, plans assignments and fetches only assigned chunks. No automatic deletion. Remote inventory claims are not authenticated. Explicit trusted URLs only. Use the same quota for both processes sharing a root.

## LAN discovery (v0.5 experimental)
On each trusted LAN machine run `python node.py --root data --host 0.0.0.0 --port 8080 --discover-lan`. UDP 45871 broadcasts every 15 seconds; peers expire after 90 seconds. Manual peer URLs remain supported. The combined process shares one quota. Discovery is opt-in, unauthenticated and IPv4 LAN only; never use on hostile networks or expose to the internet. No automatic eviction.

## Signed inventories (v0.6)
Install dependencies: `python -m pip install -r requirements.txt`. Obtain a local fingerprint with `python -c "from auth import *; from vault import Vault; n=challenge(); print(verify_inventory(sign_inventory(Vault('data'),n),n)[0])"`. Exchange fingerprints through a trusted channel. Create a JSON mapping peer URLs to fingerprints and pass `--pins pins.json` to node.py with explicit peer URLs. Fresh random challenges bind signed inventories to requests. Private keys live in the local SQLite database; protect the data directory. This does not encrypt HTTP or authenticate discovery, ledger authors or storage claims. Unpinned mode remains experimental and trusted-LAN only.

## Self-healing (v0.7)
Each selective cycle audits and attempts to replace corrupted local segments before calculating new placements. Same-size corruption can be repaired at full logical quota, provided temporary physical disk space is available. Healthy copies are never evicted. Replica deficits describe reachable inventory claims, not guaranteed global durability. Recovery requires a reachable healthy copy.

## Preservation health (v0.8)
Run `python health.py --root data --pins pins.json --budget 32 --replicas 5` to inspect reachable pinned peers. The audit samples advertised chunks by downloading and hashing their bytes, separates advertised and checked replicas, deduplicates key fingerprints, and reports per-game deficits. A check proves retrieval at audit time, not independent physical storage or future availability. Reports are local observations, not global consensus. HTTP remains unencrypted.

## v0.9 secure transport and archive staging
Use `node.py --secure --tls-cert cert.pem --tls-key key.pem --pins pins.json https://peer.example:8080` with a trusted CA certificate and hostname matching the certificate. Secure mode rejects unsigned discovery and non-HTTPS configured peers. TLS does not restrict inbound readers. No automatic NAT traversal or public discovery yet. Peer redirects are disabled.
Stage a local mirror with `python archive.py --root data stage mirror` and inspect it with `python archive.py verify mirror`. The 256 hash-prefix directories are a staging layout, not provisioned GitHub repositories. Publish only authorised content, respect hosting limits, and use independent mirrors. Verification checks listed bytes against the manifest; it does not establish manifest authenticity or completeness against an independently trusted ledger.

## v0.10 signed archive recovery
After staging an archive, run `python mirror.py --root data sign mirror` and exchange the printed signing fingerprint through a trusted channel. Host the staged directory on HTTPS (including a compatible static GitHub mirror). Create mirrors.json mapping HTTPS base URLs to fingerprints. `python mirror.py --root data recover mirrors.json --import-records` imports signed-catalogue ledger records and retrieves missing segments within quota. Omit --import-records to recover only known records. `node.py --mirrors mirrors.json` automatically tries mirrors for failed assigned or corrupt segments. The default budget is 32 chunk requests per cycle. Signed catalogues do not prove freshness, rights or independent storage. No automatic publishing or global discovery yet.

## v0.11 authenticated peer directory
Secure nodes may use `--advertise https://node.example:8080 --peer-exchange` to publish signed, expiring HTTPS origins and exchange candidate directories with pinned peers. `python directory.py --root data` lists candidates and fingerprints. Review candidates and independently verify fingerprints before adding them to pins.json and the node peer arguments. Candidates are not automatically contacted or trusted; this prevents unsolicited referrals from triggering arbitrary outbound requests. Directory entries expire after one hour and are capped at 1024. No central directory is required. NAT traversal and automatic trust promotion remain unimplemented.

## v0.12 archive publishing preparation
Use a dedicated archive Git checkout, containing only content authorised for public redistribution. Run `python publish.py --root data /path/to/archive-checkout`, review the staged changes, then commit and push with Git yourself. The tool refuses incomplete snapshots and defaults to a 500 MiB unique payload cap; this is a conservative local guard, not a GitHub quota guarantee. Use a commit-pinned raw HTTPS base URL as a mirror. No credentials are copied or remote repositories created. Large archives still need partitioned catalogues and independent storage.

## v0.13 explorer and verified downloads
The redesigned explorer provides platform filtering, title search, size sorting and ledger statistics. The node /download/<record-id> route reconstructs into a temporary file, verifying every segment and the whole file before serving. Sources are local storage, pinned HTTPS peers and signed mirrors. Initial limits: two concurrent downloads and 2 GiB per file; temporary disk use is separate from preservation quota. The static export does not support this server route. Rights declarations are not independently verified. Partitioned catalogues remain pending.

## v0.14 partitioned archive catalogues
Run `python partition.py --root data ab /path/to/archive-ab` to stage a signed partial archive containing chunks whose hashes begin with ab. Longer prefixes split oversized partitions. Each partition carries the ledger snapshot and uses the existing mirror protocol; configure multiple HTTPS mirrors in mirrors.json. Existing verified destination chunks are reused on subsequent exports. `coverage(v, proofs)` reports union of signed catalogue claims against a local ledger, not actual availability. Partial manifests deliberately set global complete=false. Commit and push each dedicated archive checkout manually after review; no automatic repository provisioning. Ledger and manifest response limits still apply. Publish only authorised content.

## v0.15 configurable download limits and health
Node flags --max-download, --download-budget (bytes), --download-concurrency, --health-interval (seconds), --health-budget configure temporary reconstruction and sampled audits. Defaults remain 2 GiB per file, 4 GiB aggregate, two concurrent downloads, 300 seconds and 32 remote checks. Admission checks free temporary disk space and reserves bytes across active requests; external processes can still consume disk. /api/health exposes the latest local/pinned-peer audit summary; explorer refreshes every 30 seconds. Archive availability is not included in this audit. Audit work runs synchronously in the replication loop. Large files still require full temporary reconstruction before serving.

## v0.16 desktop preview
Run `python desktop.py` with Tk installed. Provides local catalogue, storage quota, import, local restore, node start/stop and browser explorer. Peer URLs are explicitly trusted legacy endpoints; secure pinned peer configuration remains CLI-only. No installer or GUI smoke test yet. Storage locking now uses msvcrt on Windows and flock on Unix. CI matrix expanded to Linux, Windows and macOS.

## v0.17 cross-platform regression fix
SQLite connections now close deterministically after commit or rollback. CI runs every OS/Python combination even if one fails. Windows validation pending.

### v0.17.1
Corrected case-insensitive filesystem collision in the multi-source test fixture (A/B files versus a/b directories). No protocol changes.

## v0.18 outbound connectivity
Replication retries unavailable endpoints with bounded exponential backoff (5–300 seconds). Configured pins are included in replication automatically. Optional --follow-trusted-endpoints in secure mode accepts signed endpoint advertisements only for already pinned identities; unknown identities remain candidates. This supports outbound pulls behind NAT but does not make a NAT-hidden node reachable. No hole punching or relay implemented yet. Opt-in endpoint following may contact private addresses advertised by a trusted identity; use only trusted operators. Health and directory audits have independent schedules.

## v0.19 experimental independent relay
Run relay.py with --tokens JSON mapping node fingerprints to random bearer secrets, --cert and --key. Run relay_agent.py --root data --token-file secret.txt https://relay.example/node/FINGERPRINT on a storage node. Configure that HTTPS URL and the actual node signing fingerprint in consumer pins. The agent polls outbound; the relay forwards only allowlisted preservation GETs, with eight outstanding jobs and eight-second wait limits. No arbitrary proxy or download endpoint. Multiple relay URLs can be polled, using the same secret; use independent trusted operators and separate agent processes for distinct secrets. Relay sees plaintext and can deny service; signed inventories and content hashes remain consumer-verified. No production rate limiting, end-to-end TLS, automatic relay selection or live integration validation yet. Do not expose to untrusted traffic until hardened.

## v0.20 desktop settings
Save settings to ~/.gamevault/desktop.json. Desktop shows local stored bytes and catalogue counts, selects existing TLS and pin files, and writes node output to ~/.gamevault/node.log. Server remains loopback-only. Secure explorer requires a certificate trusted for 127.0.0.1. Relay agent still CLI-only. No installer or GUI validation yet.

## v0.21 temporary bootstrap archive policy
GitHub fallback is for initial adoption only. Target: 1,000 continuously active users, plus demonstrated independent ledger and segment recovery before retirement. Proposed conservative review defaults: 30 days, observations at most five minutes apart, five verified copies per segment, no archive use. Identity counts are not proof of distinct people or physical devices. bootstrap.py plans non-overlapping capacity-bounded hash-prefix partitions (payload only, excludes Git overhead and ledger). Existing partition.py stages each partition. readiness() evaluates operator-supplied observations only; no trusted telemetry collector or automatic retirement, deletion or publishing. No live archive repositories provisioned. GitHub limits and redistribution rights apply. Keep archive read-only during a separately approved transition before removal.

## v0.22 authenticated participation observations
Run python participation.py --root data --pins peers.json --budget 32. Probes pinned HTTPS endpoints with fresh signed challenges, deduplicates signing identities, excludes the observer, and verifies a bounded number of remote chunks without using archive mirrors. Reports advertised versus retrieved coverage and observation duration. Limits: 4096 endpoints, 16 concurrent workers, 4096 retrieval checks. Counts are local observations, not simultaneous users, distinct humans, or global consensus. Reports are explicitly ineligible as retirement evidence until a distributed observation protocol and sustained coverage validation exist.

## v0.23 portable participation history
observations.py signs local observations with the node Ed25519 key, validates explicitly trusted observers, rejects conflicting same-timestamp reports and deduplicates replayed reports. SQLite history retains up to 20,000 reports for 35 days; CLI supports manual JSON report import and export (history output is a list; import accepts one envelope). No automatic gossip or global census yet. Signatures authenticate the reporter, not the accuracy of counts. Reports remain ineligible for archive retirement.

## v0.24 relay resource protection
Bounded TLS worker pool (32), handshake inside worker, socket inactivity timeout 10 seconds, global request admission 100/s burst 200, public retrieval admission 20/s burst 40, shared payload admission 8 MiB/s burst 32 MiB, byte-based constant-time bearer comparison. Token bucket regression test added. Limits are fixed defaults, not measured throughput or strict wire bandwidth caps. Global buckets can be monopolized; no per-IP fairness, reserved agent workers, absolute connection deadline or live TLS load tests. Relay remains experimental; deploy only behind additional trusted ingress protections. CI pending. Next automated bootstrap archive staging.

## v0.25 automated local bootstrap staging
Run `python archive_stage.py --root data /path/to/separate/archive` to plan and stage signed hash-prefix partitions, reuse verified chunks, check every staged chunk and common ledger snapshot, and write archive-set.json with readiness and missing segments. Nonzero exit for incomplete staging. Default 500 MiB payload per partition, existing mirror response limits enforced. No publishing, repository provisioning, automatic retirement or deletion. Use a dedicated staging directory and a single staging process; concurrent writers and filesystem races are not protected. Old partitions remain on disk after repartitioning and must not be published merely because they exist. Only the current ready index describes the intended set. Local source must hold all missing chunks or recover them separately first. Tests added, CI pending. Next standalone packaging.

## v0.26 standalone desktop preview packaging
Desktop packages workflow builds PyInstaller one-directory bundles on Windows, Ubuntu 22.04 and macOS, includes index.html and Python dependencies, runs unit tests and bundled --node --help smoke test, then uploads ZIP (Windows) or tar.gz (Linux/macOS). Extract the entire directory and run GameVault.exe or GameVault. Frozen desktop launches itself with --node to run the existing service. Console-enabled preview, not signed/notarized installers or macOS .app; platform architecture follows runner. GUI and actual bundled node startup still need runtime validation. No automatic release publishing. CI pending. Next network simulation and packaging runtime tests.

## v0.27 placement simulation
Run `python simulation.py` for 10/100/1000/10000 virtual nodes, 64 unit-sized segments, seed 27, five replicas, heterogeneous quotas, 30% outage, repair, reconnect, 20% storage erasure, repair, two-way partition and merge. Local execution using equivalent placement.plan logic recovered all 64 segments in each case; partition groups sometimes lacked one segment. Additional seeds 0–19 at 10/100/1000 nodes had no final loss. Model assumes instantaneous successful transfers and complete inventory knowledge within each connected group; no real transport, ledger reconciliation, bandwidth, authentication, correlated failures or archive retirement evidence. Regression test added; CI pending. Next real integration and security review.

## v0.28a contribution policy foundation
Agreed universal policy: 50 GB decimal minimum allocation, populate min(50 GB, unique catalogue bytes), no tiers, rewards, mandatory duration or exit penalties. Public catalogue, contribution-gated game downloads intended. policy.py implements local verified byte accounting and 10/15/20 risk targets; standard defaults now ten. node --populate opts into extra genuine peer segments beyond replica assignments. Desktop default 50 GiB (above decimal minimum). Local observations explicitly ineligible for archive retirement. Historical simulation remains five replicas. Not yet enforced: remote contribution proofs, download gating, actual disk reservation, automatic risk classification, 20% reserve, archive-assisted population, churn simulations, desktop population UX. No claim of production readiness. Next integrate these and test real multi-node operation. CI pending.

## v0.28a.1 revised entry threshold (supersedes earlier population threshold)
User-approved minimum actual population is 1 GB decimal (1,000,000,000 verified unique manifest bytes), with the full unique catalogue exception below 1 GB. Minimum allocated quota remains 50 GB decimal. Opt-in background population continues toward allocated capacity or catalogue size, independent of entry threshold. Local eligibility calculation only; remote proofs, download enforcement, actual disk reservation, reserve policy and desktop onboarding remain pending. CI pending.

## v0.28b local contribution enforcement preview
Desktop now starts node with --populate and --contribution-gate, rejects quota below 50 GB, displays verified population and eligibility on refresh, gates local Restore. Node opt-in gate restricts /download to loopback clients with locally verified contribution; /api/contribution reports status. Raw chunk replication and catalogue remain accessible; legacy CLI/server and modified clients can bypass, remote proofs not implemented. No actual disk reservation or automatic refresh, full inventory scan per check may be expensive, loopback desktop is not externally reachable without relay configuration. Added live HTTP regression test for 403 before population and successful reconstruction after small-catalogue population. CI pending. Next churn simulations, remote contribution protocol, reserve policy, archive-assisted onboarding and security review.

## v0.28c catastrophic departure model
Run `python churn.py`. Local run: 1000 nodes, 10000 segments, 20 trials per departure rate, seed 28, paired uniform random distinct holders. Aggregate lost segments for 5/10 copies respectively: 10%: 3/0; 25%: 200/0; 50%: 6092/186; 75%: 47330/11167; 90%: 117940/69437. Complete survival for ten copies 20/20 at 10% and 25%, zero at higher rates. No archive or repair, no actual onboarding, storage quotas, transport or ledger; catastrophic simultaneous departure model only. Prior v0.28b CI Windows/Linux four passed, macOS queued. Next implement sequential join/populate/leave and repair model, adaptive replication, reserve and remote contribution proofs. CI pending.

## Revised unlimited redundancy policy
User explicitly rejects a maximum replica count. Ten remains the minimum desired baseline, not a ceiling. 15 and 20 are illustrative risk thresholds only, not upper bounds. Future placement must use available contributing capacity to increase redundancy without a fixed maximum, prioritize least-replicated segments, preserve emergency reserve and never delete copies merely for exceeding a target. Existing population mode can exceed the baseline, but global capacity-adaptive placement is not yet implemented. Next milestone must model capacity, churn and repair with uncapped redundancy rather than only fixed 10/15/20 targets.

## v0.29a intelligent preservation catalogue foundation
catalogue.py projects immutable v1 records into deterministic family (normalized title/platform), release (family/region/revision/content hash), and content identities. Duplicate independent records are grouped without deleting DAG history; identical bytes across regions share content identity; distinct binaries and revisions remain separate. Conflicting manifests are flagged, not resolved or verified. /api/catalogue exposes projection. Tests cover order independence, duplicates, regions, revisions and conflicts. Normalization is heuristic, not authoritative; no explicit fan ancestry, aliases, signed verification, rights adjudication, content-defined chunking, UI migration or bounded pagination yet. Next add versioned relationship metadata and validation, then chunking migration with backward-compatible reconstruction. Existing uncapped redundancy work remains pending. CI pending.

## v0.29b release ancestry foundation
release_metadata.py validates versioned content-addressed local claims for release ID, parent release ID, kind, video standard, languages, creator and release version. SQLite persistence separate from v1 ledger; CLI `python release_metadata.py --root data --import-claim claim.json` imports a body, without flag displays resolved relationships. Catalogue API includes relationships. Conflicting claims are flagged, unknown parents unresolved, cycles detected; claims are unsigned and unverified, not network-synchronized or authoritative. Root resolution is separate from existing family grouping; UI integration, signed exchange, bounded claim storage, correction/supersession and conflict propagation remain pending. Tests added for ancestry, cycles, conflicts and unknown parents; CI pending. Next content-defined chunking design and backwards-compatible manifest migration.

## v0.29c experimental content-defined segmentation
chunking.py implements deterministic gear-v1 boundaries, 64 KiB minimum except final, nominal 256 KiB mask target, 1 MiB maximum, explicit segment lengths and SHA-256 reconstruction. Tests cover shifted data reuse, exact roundtrip, corruption and empty input. Local equivalent algorithm benchmark (seed 29, 4 MiB random bytes plus 14-byte prefix): fixed additional 4194318 bytes, gear additional 224871 bytes; combined 8388622 vs 4419175 bytes. Synthetic only, not actual ROM or network benchmark. Module is not integrated into v1 ledger, downloads, repair, archive or placement; existing fixed manifests unchanged. Reconstruction writes to caller output before final validation; callers must use temporary output and atomic publish. Next design versioned manifests and migrate all consumers before enabling ingestion. CI pending.
