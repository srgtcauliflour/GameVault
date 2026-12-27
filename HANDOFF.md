# GameVault handoff
Baseline source paths restored (functional reconstruction, not byte-identical archive migration). v0.2 explicit trusted peer pull replication. v0.3 initial storage planning: persistent random UUID identity, local verified inventory, deterministic rendezvous ranking with quota budgets, replica deficit reporting. Planner is not yet wired to peer networking; no signed identities, discovery, autonomous repair or deletion. New tests added; CI verification pending. Next: expose bounded inventory endpoint, integrate selective pull, real HTTP integration tests, authenticated identities and discovery. No public deployment. Rights metadata self-declared. GitHub archive not deployed. Python fcntl requires Unix.

## v0.4
Previous CI completed successfully. Added HTTP inventory endpoint, selective pull worker, actual observed replica deficit reporting, and real loopback HTTP integration test. Discovery, signed identities, authenticated inventories, safe eviction and full-quota corrupt replacement remain outstanding. New CI not yet verified. No public deployment.

## v0.5
v0.4 push CI success. Added opt-in IPv4 UDP LAN discovery, bounded registry, expiry, source-address-derived URLs, and combined node server/replication CLI. Registry tests added; real broadcast and latest CI not yet verified. UUID identities remain unauthenticated. Next: signed identity and inventory, full-quota repair, secure transport, internet discovery and safe replica rebalancing.

## v0.6
v0.5 CI passed. Added persistent Ed25519 keys, domain-separated signed inventories, random request challenges, optional pinned verification in node runner, dependency and CI updates, and signature tests. UUID placement identity remains separate from key fingerprint. Discovery is unsigned; HTTP is unencrypted; signatures attest claims, not possession. New CI pending. Next: bind node identity to keys, authenticated discovery, TLS, proof of possession and repair tests. Protect SQLite private keys. No public deployment.

## v0.7
v0.6 CI passed. Added local manifest audit and corruption-first repair integrated into selective cycles. Added HTTP test for same-size corruption at full logical quota and replacement from a secondary replica after original source shuts down. Updated prior HTTP test to expect repaired field. Latest CI pending. No deletion, proof of remote possession, encrypted transport or global discovery yet. Next: possession challenges and network health, then internet transport/discovery and archive mirrors.

## v0.8
v0.7 CI passed. Added bounded random retrieval audits of pinned peers, fingerprint deduplication, per-segment advertised/checked counts and per-game health CLI, with loopback integration test. Latest CI pending. No claim of cryptographic proof of independent physical storage; peers may proxy retrieval. Next: authenticated encrypted transport, key-bound discovery and GitHub archive mirrors. No public deployment.

## v0.9
Added optional TLS listener and strict secure-mode pinned HTTPS configuration, redirect rejection, and hash-prefix static archive staging/verification. User requested deferring CI and other tests; latest changes unverified. Existing CI may trigger automatically on push. No GitHub archive upload, global discovery, NAT traversal, signed mirror manifest or inbound access control. Next: mirror import/fallback, authenticated discovery and public networking hardening. Keep legacy trusted-LAN mode separate.

## v0.10
Added signed archive manifests, pinned HTTPS mirror verification, optional ledger import, bounded multi-mirror recovery and node fallback for failed assigned/corrupt segments. No manual CI/tests per user request. Global discovery, NAT traversal, archive publishing, freshness/rollback protection and web integration remain pending. Next implement authenticated peer exchange and explorer recovery UX. Do not claim production readiness.

## v0.11
Added signed expiring peer advertisements, persistent bounded candidate directory, /api/peers endpoint, pinned-peer exchange and secure node advertisement flags. Manual trust promotion intentionally retained to avoid arbitrary outbound connections from untrusted referrals. Existing periodic replication retries configured peers. No manual CI/tests per user request. NAT traversal, automatic safe discovery, archive publishing and explorer overhaul pending. Next: archive publishing/export workflow and explorer integration, plus later networking hardening.

## v0.12
User re-enabled testing. v0.11 push CI passed. Added explicit local Git archive publishing preparation with size guard, complete snapshot requirement, signed manifest and selected-path staging. Added regression tests for signed archive recovery and peer directory expiry/tampering. Latest CI pending. No live archive published; no automatic remote writes, large archive partitioning, NAT traversal or safe automatic trust promotion. Next: partitioned archive manifests and explorer downloads, then public network hardening.

## v0.13
v0.12 CI passed. Added explorer redesign, server-side verified multi-source reconstruction, node integration and local/missing download regression test. Latest CI pending. No browser or live multi-peer download test yet. Static export needs separate download UX; 2 GiB and two concurrent requests are conservative temporary disk guards. Partitioned archives, incremental publishing, NAT traversal and desktop remain pending.

## v0.14
v0.13 CI passed. Added prefix-selective signed archive partitions, configurable size guard, incremental verified chunk reuse, catalogue union coverage and regression test exercising recovery from a partition. Latest CI pending. No live archive publishing or large-scale tests. Catalogue coverage is advertised, not independently checked. Shared ledger still copied in full to each partition and bounded by existing response limits. Next: configurable download limits, live health UX, desktop and global networking hardening.

## v0.15
v0.14 CI passed. Added configurable per-file/aggregate temporary download budget and concurrency, free-space admission, periodic sampled health snapshots and explorer health display. Added budget regression test. Latest CI pending. No large-file benchmark or browser test yet; audit excludes mirrors and runs synchronously. Next desktop client and cross-platform storage locking, then networking hardening.

## v0.16
v0.15 CI passed. Added Tk desktop preview and cross-platform storage lock, expanded CI OS matrix. Desktop currently local-only server, legacy explicit peers, local restore, no archive UI, no persistent settings or secure peer management. GUI not tested. Next verify cross-platform CI, improve desktop and global networking.

## v0.17
v0.16 Linux passed; Windows 3.12 failed with 13 errors involving open SQLite handles during temporary directory cleanup. Other jobs cancelled by fail-fast. Changed Vault.conn to a closing transaction context manager, added close/rollback regression and disabled matrix fail-fast. Latest CI pending. Global networking deferred until baseline stabilises.

## v0.17.1
v0.17 Linux passed; Windows 3.12 reduced to one failure, caused by test fixture names A/B colliding with a/b directories on case-insensitive filesystems. Renamed fixture files to A.rom/B.rom. Windows 3.10 also failed; macOS results pending at time of diagnosis. New CI required before claiming cross-platform support.

## v0.18
v0.17.1 CI passed. Added retry pool, reachable endpoint reporting, automatic inclusion of pinned endpoints, opt-in signed endpoint migration for known identities, duplicate fingerprint suppression in replication and unit tests. NAT traversal/relay still pending; outbound-only clients cannot serve inbound requests. Health/directory polling not subject to replication backoff. Latest CI pending.

## v0.19
Added experimental TLS reverse polling broker and outbound agent, allowlisted preservation reads, per-node bearer authentication, bounded job queue, timeout and payload sizes, unit tests. v0.18 CI not confirmed at implementation time. Relay URLs can be pinned by consumers; directory origin-only advertisements do not support relay paths yet. No live TLS test, rate limiting, automatic failover or production deployment. Next harden relay and validate integration.

## v0.20
Added desktop settings validation/atomic persistence, secure launch configuration, local storage statistics, node logs, bounded process shutdown and headless settings tests. Relay management and packaging deferred. GUI and CI validation pending; logs unbounded. Next validate queued CI, improve relay hardening and packaging.

## v0.21
User clarified GitHub fallback is temporary until 1,000 continuously active users. Added bootstrap.py capacity partition planner and conservative retirement review evaluator, with tests. Proposed 30-day/5-minute/five-replica defaults are not user-approved; evidence currently operator supplied, not authenticated or collected automatically. Stable ledger snapshot required throughout review (conservative, may block growing ledger). No deletion, automatic publishing, actual repositories or network-wide census. Next implement verified observation collection and incremental staging, then review policy with user. Prior CI pending.

## v0.22
Added participation.py and regression tests for authenticated pinned identity deduplication and remote segment retrieval. Local observation only, not global census or authenticated historical telemetry. Archive retirement remains manual and blocked on trustworthy sustained evidence. No relay hardening in this milestone. CI pending. Next: scalable distributed observation, stable growing-ledger evidence, relay hardening and release packaging.

## v0.23
Added signed portable observation envelopes, bounded local SQLite history, explicit observer trust, conflict/replay checks and tests. Manual exchange only; automatic peer gossip, corroboration, growing-ledger coverage and retirement evidence remain pending. 20,000-report/35-day limits are implementation defaults and may not retain full high-frequency multi-observer history. CI pending. Next relay security hardening.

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

## v0.29c.1 mixed manifest integration
Version 2 records retain ordered chunks and add explicit lengths and gear-v1 algorithm. Shared manifests.segments validates both versions. Opt-in CLI add --content-defined and Vault.add(..., content_defined=True); default remains v1. Restore, downloads, repair and network placement use explicit lengths; archive and mirror use shared repair.manifest_sizes. Catalogue distinguishes alternative formats. Mixed-version integration regression added (local HTTP replication, restore, downloads, archive, repair, malformed lengths). CI pending. Old clients cannot accept v2 records or descendants; coordinated upgrade needed. No automatic migration or deletion. Duplicate ingestion may write unreferenced chunks before returning existing record; fix before default activation. Audit remaining consumers and verify CI before closing v0.29c.
