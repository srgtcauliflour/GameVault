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
