# Consent-gated node mesh metadata exchange

The node mesh service provides opt-in mutual-TLS HTTPS exchange for node
identity and model/driver metadata. It does not scan networks or auto-connect.

## Peer trust and connection flow

1. Register a peer ID, expected node ID, and SHA-256 TLS leaf-certificate
   fingerprint. New records are pending.
2. Approve the peer explicitly. Only approved peers may connect or read metadata.
3. Start the server with a server certificate/key and a CA that validates client
   certificates. The server requires a client certificate and checks its
   fingerprint against the approved peer record.
4. Connect to an HTTPS endpoint using a CA file and a client certificate/key.
   The client validates normal TLS hostname/CA trust and the peer certificate
   fingerprint recorded locally. The remote node ID must match the approved
   record.
5. The exchange is request-scoped. Connected means the last approved metadata
   exchange succeeded; it is not a permanent tunnel. Disconnect clears that
   state after explicit confirmation.

Peer endpoints are supplied at connection time and never stored in the JSON
registry. HTTP access logging is suppressed so remote IP addresses are not
persisted or printed by this service.

## Data exchanged

Only JSON metadata is exchanged: model ID/type/architecture/version/SHA-256
and driver ID/device class/version/ABI/package SHA-256/signing fingerprint/
acceptance evidence. Model weights, driver binaries, private keys, wallet data,
contacts, apps, and training examples are not exchanged.

## Commands

- chm-node-mesh init
- chm-node-mesh peer add --peer-id NODE --node-id PEER_NODE --certificate-sha256 SHA256
- chm-node-mesh peer approve --peer-id NODE (interactive confirmation)
- chm-node-mesh serve --cert server.pem --key server.key --client-ca clients-ca.pem
- chm-node-mesh peer connect --peer-id NODE --endpoint https://host:8765 --ca-file ca.pem --client-cert client.pem --client-key client.key
- chm-node-mesh peer disconnect --peer-id NODE
- chm-node-mesh map

The server binds to 127.0.0.1 by default. Exposing it to a LAN or internet
interface requires an explicit --host value and firewall/NAT configuration.
Use a trusted CA, unique certificates and explicit peer approval on both
nodes. The tool does not provision certificates or bypass network controls.
