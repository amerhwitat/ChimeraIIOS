# Chimera trusted node fabric and model-information exchange

## Security and consent

The node fabric is opt-in and local-first. This implementation registers manually supplied/bootstrap HTTPS endpoints for local-network or Internet peers. DNS-SRV, mDNS/Bonjour and directory discovery are future discovery adapters, not claimed as implemented here. It never scans arbitrary address ranges. Nodes begin in `discovered` / `disconnected`. A user must approve a node before connecting. Model-information exchange is a second, independent consent setting and defaults to disabled.

Each node is pinned by the SHA-256 fingerprint of its TLS leaf certificate. The service requires mutual TLS with a client certificate trusted by the configured CA. The hello handshake checks the expected node ID, protocol, echoed nonce, approval state and certificate pin. Connection state changes to connected only after that handshake succeeds. Disconnect attempts to notify the remote peer and always clears the local connected state.

## Start the service

Provision one TLS server certificate/key per node and a CA bundle that validates peer client certificates. Keep the private key readable only by the service account. Configure `CHIMERA_NODE_CERT` and `CHIMERA_NODE_KEY` for outbound mutual-TLS client connections.

```bash
python3 p2p/python/node_fabric_service.py \
  --local-node-id node-a \
  --client-cert /etc/chimera/pki/node-a-client.crt \
  --client-key /etc/chimera/pki/node-a-client.key \
  serve --listen 0.0.0.0 --port 9443 \
  --server-cert /etc/chimera/pki/node-a-server.crt \
  --server-key /etc/chimera/pki/node-a-server.key \
  --client-ca /etc/chimera/pki/node-ca.crt \
  --admin-cert-sha256 ADMIN_CLIENT_CERT_SHA256
```

Firewall TCP 9443 only for the intended local/VPN peers. For Internet use, publish a stable DNS name and require a valid CA-issued certificate. Do not expose the service without mutual TLS.

The optional systemd unit is `chimera-node-fabric.service`. Copy `rootfs/etc/chimera/node-fabric.env.example` to `/etc/chimera/node-fabric.env`, replace all certificate paths and fingerprints, install the unit, then enable it. The unit is not enabled by default:

```bash
sudo install -o root -g chimera -m 0640 rootfs/etc/chimera/node-fabric.env.example /etc/chimera/node-fabric.env
sudo systemctl daemon-reload
sudo systemctl enable --now chimera-node-fabric.service
```

Do not start the unit with placeholder values. Keep the private keys owned by root and readable by the `chimera` service group only (for example, mode 0640). The unit expects the staged source at `/opt/aurora/repo/p2p/python/node_fabric_service.py`. Set `CHIMERA_NODE_FABRIC_ORIGIN` in the environment file to the exact origin serving the Aurora desktop (scheme, host and port); the API reflects only that one configured origin and never uses wildcard CORS. Aurora defaults to `https://127.0.0.1:9443` for its node and System Manager APIs. The local server certificate must include `127.0.0.1` in its subject alternative names.

## Add and connect a peer

```bash
python3 p2p/python/node_fabric_service.py add node-b "Lab node B" \
  https://node-b.example:9443 SHA256_CERT_FINGERPRINT --scope internet
python3 p2p/python/node_fabric_service.py approve node-b
python3 p2p/python/node_fabric_service.py connect node-b
python3 p2p/python/node_fabric_service.py map
python3 p2p/python/node_fabric_service.py disconnect node-b
```

The Aurora Trusted Node Fabric panel uses the same-origin `/api/node-fabric/v1` API. The browser must present the pinned local System Manager client certificate, and the service also validates it against the CA. Other CA-trusted peer certificates cannot administer the local system. The API is intentionally not exposed as unauthenticated HTTP. If the native API is absent, it labels its stored node map as browser preview and never claims a peer is connected. The map is a topology diagram, not a location map.

## Model JSON database

Accepted record kinds are limited to:

- `research_record`
- `model_metadata`
- `embedding_metadata`
- `telemetry_summary`
- `evaluation_summary`

Records are bounded to 256 KiB, content-hashed, origin-attributed and monotonic-sequence checked. Each peer must have model exchange explicitly enabled locally; the sender also checks its own peer consent. The runtime persistent database defaults to `/var/lib/chimera/neural/federated_knowledge.json` (or the configured `--model-db` path); the repository's `data/neural/federated_knowledge.json` is an empty schema seed.

Raw model weights, executable files, plugins, driver binaries, scripts, credentials and arbitrary files are not accepted. Remote records are data suggestions only; they cannot replace a model or alter system policy automatically. Model activation requires separate local validation and approval.

## System Manager controls

The native API provides:

- `GET/POST /api/system/environment`: allowlisted user-session variables only. Saved values apply to new user sessions, not already-running processes.
- `GET/POST /api/system/registry`: Hive list and bounded writes under `settings/` or `user/`; no arbitrary key paths or shell execution.

The Aurora System Panel exposes Trusted Node Fabric, Environment Variables and Registry Settings. All controls report backend unavailability instead of pretending browser-only changes are system changes.

Inbound model records are bound to the authenticated mutual-TLS leaf-certificate SHA-256 fingerprint as well as the claimed `origin_node_id`. A CA-trusted client cannot submit a record while impersonating a different approved node. The origin node must also be approved, connected and independently opted in to model exchange; sequence and content-hash checks still apply. The handler rejects missing or mismatched peer certificates before persisting records.

Offline JSON imports through the `accept` CLI are a separate, local-operator trust path, not a mutual-TLS session. Supply the pinned origin's PEM certificate with `--peer-cert` and explicitly pass `--offline-operator-approved`. The importer derives the certificate fingerprint from the PEM bytes and compares it with the registered origin pin; the flag records the local operator's approval of importing this offline record. This does not prove remote possession of the certificate's private key. For network imports, use the HTTPS mutual-TLS endpoint, which verifies the live peer certificate.
