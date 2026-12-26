# GameVault handoff
Goal: leaderless game preservation, no currency or mining. Hash-linked DAG, SHA-256 chunks, local quotas, optional GitHub recovery mirrors. Only distribute authorised content.

v0.2 development: multi-source periodic pull and corrupt chunk repair implemented locally; four local tests passed (network fetch mocked). Original core migration still required; peer.py depends on vault.py. Do not deploy publicly. Next: migrate complete baseline, real HTTP integration tests, persistent identities, discovery, placement and replica repair. No live GitHub archive yet.
