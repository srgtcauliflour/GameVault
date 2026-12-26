# GameVault handoff
Baseline source paths restored (functional reconstruction, not byte-identical archive migration). v0.2 explicit trusted peer pull replication. v0.3 initial storage planning: persistent random UUID identity, local verified inventory, deterministic rendezvous ranking with quota budgets, replica deficit reporting. Planner is not yet wired to peer networking; no signed identities, discovery, autonomous repair or deletion. New tests added; CI verification pending. Next: expose bounded inventory endpoint, integrate selective pull, real HTTP integration tests, authenticated identities and discovery. No public deployment. Rights metadata self-declared. GitHub archive not deployed. Python fcntl requires Unix.

## v0.4
Previous CI completed successfully. Added HTTP inventory endpoint, selective pull worker, actual observed replica deficit reporting, and real loopback HTTP integration test. Discovery, signed identities, authenticated inventories, safe eviction and full-quota corrupt replacement remain outstanding. New CI not yet verified. No public deployment.

## v0.5
v0.4 push CI success. Added opt-in IPv4 UDP LAN discovery, bounded registry, expiry, source-address-derived URLs, and combined node server/replication CLI. Registry tests added; real broadcast and latest CI not yet verified. UUID identities remain unauthenticated. Next: signed identity and inventory, full-quota repair, secure transport, internet discovery and safe replica rebalancing.
