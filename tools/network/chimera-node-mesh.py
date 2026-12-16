#!/usr/bin/env python3
"""Consent-gated mutual-TLS peer metadata exchange for Chimera-family systems."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib, http.client, json, os, re, ssl, sys, tempfile, uuid
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

REPO_ROOT = Path(__file__).resolve().parents[2]
MAX_METADATA_BYTES = 1024 * 1024
PEER_SCHEMA = "CHIMERA-PEERS-2"
MESH_SCHEMA = "CHIMERA-MESH-METADATA-1"
ID_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
SHA256_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")

class MeshError(RuntimeError): pass

def now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

def data_root(value=None):
    if value: return Path(value).expanduser().resolve()
    if os.environ.get("CHIMERA_NODE_MESH_DATA"): return Path(os.environ["CHIMERA_NODE_MESH_DATA"]).expanduser().resolve()
    candidate = REPO_ROOT / "data" / "network"
    return candidate if candidate.exists() else Path("/var/lib/chimera/node-mesh")

def atomic_json(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name+".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as stream:
            json.dump(document,stream,indent=2,sort_keys=True); stream.write("\n"); stream.flush(); os.fsync(stream.fileno())
        os.chmod(temporary,0o640); os.replace(temporary,path)
    finally:
        try: os.unlink(temporary)
        except FileNotFoundError: pass

def read_json(path, default):
    if not path.exists(): atomic_json(path,default); return default
    try: value=json.loads(path.read_text(encoding="utf-8"))
    except (OSError,json.JSONDecodeError) as exc: raise MeshError(f"cannot read {path}: {exc}") from exc
    if not isinstance(value,dict): raise MeshError(f"invalid JSON database: {path}")
    return value

def template_document(filename, fallback):
    template_root = Path(os.environ.get("CHIMERA_NODE_MESH_TEMPLATES", "/usr/share/chimera/network"))
    template_path = template_root / filename
    if template_path.is_file():
        try:
            document = json.loads(template_path.read_text(encoding="utf-8"))
            if isinstance(document, dict):
                return document
        except (OSError, json.JSONDecodeError):
            pass
    return fallback


def ensure_layout(root):
    root.mkdir(parents=True,exist_ok=True)
    node=read_json(root/"node.json",{"schema":"CHIMERA-NODE-1","node_id":str(uuid.uuid4()),"created_at":now()})
    if node.get("schema")!="CHIMERA-NODE-1" or not ID_PATTERN.fullmatch(str(node.get("node_id",""))): raise MeshError("invalid local node identity database")
    peers_path=root/"peers.json"
    peers=read_json(peers_path,template_document("peers.json",{"schema":PEER_SCHEMA,"updated":now(),"records":[],"record_fields":["peer_id","node_id","transport","role","capabilities","certificate_sha256","trust_state","connected","last_seen","last_exchange_at","metadata_snapshot"]}))
    if peers.get("schema")=="CHIMERA-PEERS-1":
        migrated=[]
        for old in peers.get("records",[]):
            item=dict(old); item.pop("public_key_fingerprint",None); item.pop("addresses",None)
            item.update({"certificate_sha256":"","transport":"https-mtls","connected":False,"trust_state":"pending"}); item.setdefault("role","peer"); item.setdefault("capabilities",[])
            migrated.append(item)
        peers={"schema":PEER_SCHEMA,"updated":now(),"records":migrated,"record_fields":["peer_id","node_id","transport","role","capabilities","certificate_sha256","trust_state","connected","last_seen","last_exchange_at","metadata_snapshot"]}
        atomic_json(peers_path,peers)
    if peers.get("schema")!=PEER_SCHEMA or not isinstance(peers.get("records"),list): raise MeshError("invalid peer database schema")
    for filename,schema in (("models.json","CHIMERA-MODELS-1"),("drivers.json","CHIMERA-DRIVERS-1")):
        db=read_json(root/filename,template_document(filename,{"schema":schema,"updated":now(),"records":[]}))
        if db.get("schema")!=schema or not isinstance(db.get("records"),list): raise MeshError(f"invalid metadata database: {filename}")
    (root/"remote").mkdir(exist_ok=True)
    return node

def load_peers(root):
    ensure_layout(root); return read_json(root/"peers.json",{"schema":PEER_SCHEMA,"records":[]})

def write_peers(root,db):
    db["schema"]=PEER_SCHEMA; db["updated"]=now(); atomic_json(root/"peers.json",db)

def find_peer(db,peer_id):
    for record in db.get("records",[]):
        if record.get("peer_id")==peer_id: return record
    raise MeshError(f"unknown peer: {peer_id}")

def prompt_confirm(message,confirmed):
    if confirmed: return
    try: answer=input(message+" [y/N] ").strip().lower()
    except EOFError as exc: raise MeshError("explicit user confirmation is required") from exc
    if answer not in {"y","yes"}: raise MeshError("operation cancelled; no peer state changed")

def register_peer(root,peer_id,node_id,fingerprint,capabilities):
    if not ID_PATTERN.fullmatch(peer_id) or not ID_PATTERN.fullmatch(node_id): raise MeshError("peer and node IDs must use 1-64 letters, digits, dot, underscore or hyphen")
    if not SHA256_PATTERN.fullmatch(fingerprint): raise MeshError("a 64-character SHA-256 TLS certificate fingerprint is required")
    if len(capabilities)>32 or any(not ID_PATTERN.fullmatch(item) for item in capabilities): raise MeshError("invalid peer capabilities")
    db=load_peers(root)
    if any(item.get("peer_id")==peer_id for item in db["records"]): raise MeshError("peer already exists; use a reviewed replacement workflow")
    db["records"].append({"peer_id":peer_id,"node_id":node_id,"transport":"https-mtls","role":"peer","capabilities":sorted(set(capabilities)),"certificate_sha256":fingerprint.lower(),"trust_state":"pending","connected":False,"last_seen":None,"last_exchange_at":None,"metadata_snapshot":None})
    write_peers(root,db)

def approve_peer(root,peer_id,confirmed):
    prompt_confirm(f"Approve TLS certificate and metadata exchange for peer {peer_id}?",confirmed)
    db=load_peers(root); peer=find_peer(db,peer_id); peer["trust_state"]="approved"; peer["approved_at"]=now(); write_peers(root,db)

def disconnect_peer(root,peer_id,confirmed):
    prompt_confirm(f"Disconnect peer {peer_id} and clear its connected state?",confirmed)
    db=load_peers(root); peer=find_peer(db,peer_id); peer["connected"]=False; peer["disconnected_at"]=now(); write_peers(root,db)

def validate_endpoint(endpoint):
    parsed=urlsplit(endpoint)
    if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password: raise MeshError("peer endpoint must be an HTTPS URL without embedded credentials")
    if parsed.path not in {"","/"} or parsed.query or parsed.fragment: raise MeshError("peer endpoint must contain only scheme, host and optional port")
    return parsed

def sanitize_records(values, kind):
    if not isinstance(values, list) or len(values) > 2000:
        raise MeshError(f"peer metadata field {kind} is invalid")
    if kind == "models":
        allowed = {"model_id", "model_type", "architecture", "version", "sha256", "training_run", "corpus_sha256", "report_sha256", "artifact_sha256", "training_epochs", "training_characters", "vocabulary_size", "sequence_length", "synthetic_samples_per_class", "components", "knowledge_base_included", "knowledge_base_sources", "ensemble_strategy", "validation_metrics", "evaluation_caveat", "architecture_version", "artifact_run", "artifact_name", "source_repo", "source_commit", "status", "updated_at"}
        id_field, digest_field = "model_id", "sha256"
    else:
        allowed = {"driver_id", "device_class", "version", "abi", "package_sha256", "signing_fingerprint", "evidence", "status", "updated_at"}
        id_field, digest_field = "driver_id", "package_sha256"
    clean_records = []
    for record in values:
        if not isinstance(record, dict):
            raise MeshError(f"peer {kind} contains a non-object record")
        identifier = str(record.get(id_field, ""))
        digest = str(record.get(digest_field, "")).lower()
        if not ID_PATTERN.fullmatch(identifier) or not SHA256_PATTERN.fullmatch(digest):
            raise MeshError(f"peer {kind} contains an invalid identity or digest")
        clean = {key: record[key] for key in record if key in allowed}
        clean[digest_field] = digest
        for optional_digest in ({"corpus_sha256", "report_sha256", "artifact_sha256"} if kind == "models" else {"signing_fingerprint"}):
            if clean.get(optional_digest) and not SHA256_PATTERN.fullmatch(str(clean[optional_digest])):
                raise MeshError(f"peer {kind} contains an invalid optional digest")
        clean_records.append(clean)
    return clean_records


def validate_metadata(document,expected_node_id):
    if not isinstance(document,dict) or document.get("schema")!=MESH_SCHEMA: raise MeshError("peer returned an unsupported metadata schema")
    if document.get("node_id")!=expected_node_id: raise MeshError("peer node identity does not match the approved peer record")
    return {
        "schema": MESH_SCHEMA,
        "node_id": expected_node_id,
        "created_at": str(document.get("created_at") or now()),
        "models": sanitize_records(document.get("models"), "models"),
        "drivers": sanitize_records(document.get("drivers"), "drivers"),
        "payload_policy": "metadata-only; model weights, driver binaries, private keys and user data are never exchanged",
    }

def local_metadata(root):
    node=ensure_layout(root); models=read_json(root/"models.json",{"schema":"CHIMERA-MODELS-1","records":[]}); drivers=read_json(root/"drivers.json",{"schema":"CHIMERA-DRIVERS-1","records":[]})
    return {"schema":MESH_SCHEMA,"node_id":node["node_id"],"created_at":now(),"models":sanitize_records(models["records"],"models"),"drivers":sanitize_records(drivers["records"],"drivers"),"payload_policy":"metadata-only; model weights, driver binaries, private keys and user data are never exchanged"}

def add_metadata(root,kind,record):
    if kind not in {"model","driver"} or not isinstance(record,dict): raise MeshError("metadata kind/record is invalid")
    id_field="model_id" if kind=="model" else "driver_id"; digest_field="sha256" if kind=="model" else "package_sha256"
    identifier=str(record.get(id_field,"")); digest=str(record.get(digest_field,"")).lower()
    if not ID_PATTERN.fullmatch(identifier) or not SHA256_PATTERN.fullmatch(digest): raise MeshError(f"{id_field} and {digest_field} must be valid")
    allowed={"model_id","model_type","architecture","version","sha256","training_run","corpus_sha256","report_sha256","artifact_sha256","training_epochs","training_characters","vocabulary_size","sequence_length","synthetic_samples_per_class","components","knowledge_base_included","knowledge_base_sources","ensemble_strategy","validation_metrics","evaluation_caveat","architecture_version","artifact_run","artifact_name","source_repo","source_commit","driver_id","device_class","abi","package_sha256","signing_fingerprint","evidence","status"}
    clean={key:record[key] for key in record if key in allowed}; clean[digest_field]=digest; clean["updated_at"]=now()
    optional_digests={"corpus_sha256","report_sha256","artifact_sha256"} if kind=="model" else {"signing_fingerprint"}
    if any(clean.get(key) and not SHA256_PATTERN.fullmatch(str(clean[key])) for key in optional_digests): raise MeshError("optional metadata digest is invalid")
    filename="models.json" if kind=="model" else "drivers.json"; schema="CHIMERA-MODELS-1" if kind=="model" else "CHIMERA-DRIVERS-1"
    db=read_json(root/filename,{"schema":schema,"records":[]})
    if any(item.get(id_field)==identifier and item.get("version")==clean.get("version") for item in db["records"]): raise MeshError(f"{kind} metadata version already exists")
    db["records"].append(clean); db["updated"]=now(); atomic_json(root/filename,db)

def connect_peer(root,peer_id,endpoint,ca_file,client_cert,client_key,confirmed):
    prompt_confirm(f"Connect to approved peer {peer_id} and exchange model/driver metadata?",confirmed)
    db=load_peers(root); peer=find_peer(db,peer_id)
    if peer.get("trust_state")!="approved": raise MeshError("peer is not approved; no connection attempted")
    parsed=validate_endpoint(endpoint); context=ssl.create_default_context(cafile=ca_file); context.load_cert_chain(certfile=client_cert,keyfile=client_key)
    connection=http.client.HTTPSConnection(parsed.hostname,parsed.port or 443,context=context,timeout=20)
    try:
        connection.connect()
        if not connection.sock: raise MeshError("TLS connection did not expose a peer certificate")
        fingerprint=hashlib.sha256(connection.sock.getpeercert(binary_form=True)).hexdigest()
        if fingerprint!=peer.get("certificate_sha256","").lower(): raise MeshError("peer TLS certificate fingerprint mismatch")
        local_node=ensure_layout(root)
        connection.request("GET","/v1/metadata",headers={"X-Chimera-Peer-ID":peer_id,"X-Chimera-Node-ID":local_node["node_id"],"Accept":"application/json"})
        response=connection.getresponse(); body=response.read(MAX_METADATA_BYTES+1)
        if response.status!=200: raise MeshError(f"peer metadata endpoint returned HTTP {response.status}")
        if len(body)>MAX_METADATA_BYTES: raise MeshError("peer metadata response exceeds the 1 MiB limit")
        remote=validate_metadata(json.loads(body.decode("utf-8")),peer["node_id"])
    except (OSError,ssl.SSLError,json.JSONDecodeError,UnicodeDecodeError) as exc: raise MeshError(f"mutual-TLS metadata exchange failed: {exc}") from exc
    finally: connection.close()
    snapshot=root/"remote"/f"{peer_id}.json"; atomic_json(snapshot,remote)
    peer["connected"]=True; peer["last_seen"]=now(); peer["last_exchange_at"]=now(); peer["metadata_snapshot"]=str(snapshot.relative_to(root)); write_peers(root,db)
    return {"peer_id":peer_id,"node_id":peer["node_id"],"metadata_snapshot":str(snapshot)}

def authorize_inbound_peer(root, peer_id, node_id, certificate_der):
    if not certificate_der:
        raise MeshError("mutual TLS client certificate is missing")
    fingerprint = hashlib.sha256(certificate_der).hexdigest()
    db = load_peers(root)
    peer = find_peer(db, peer_id)
    if peer.get("trust_state") != "approved" or peer.get("node_id") != node_id:
        raise MeshError("inbound peer is not approved for this node identity")
    if peer.get("certificate_sha256") != fingerprint:
        raise MeshError("inbound peer TLS certificate fingerprint mismatch")
    peer["connected"] = True
    peer["last_seen"] = now()
    peer["last_exchange_at"] = now()
    write_peers(root, db)
    return peer


def node_map(root):
    local=ensure_layout(root); db=load_peers(root); nodes=[{"id":local["node_id"],"kind":"local","connected":True}]; edges=[]
    for peer in db["records"]:
        nodes.append({"id":peer["node_id"],"peer_id":peer["peer_id"],"kind":"peer","trust_state":peer.get("trust_state","pending"),"connected":bool(peer.get("connected")),"capabilities":peer.get("capabilities",[])})
        if peer.get("connected") and peer.get("trust_state")=="approved": edges.append({"from":local["node_id"],"to":peer["node_id"],"transport":"https-mtls"})
    return {"schema":"CHIMERA-NODE-MAP-1","generated_at":now(),"nodes":nodes,"edges":edges}

def serve(root,host,port,cert,key,client_ca):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,_format,*_args): return
        def do_GET(self):
            if self.path!="/v1/metadata": self.send_error(404); return
            peer_id=self.headers.get("X-Chimera-Peer-ID",""); node_id=self.headers.get("X-Chimera-Node-ID","")
            certificate=self.connection.getpeercert(binary_form=True)
            try: authorize_inbound_peer(root,peer_id,node_id,certificate)
            except MeshError: self.send_error(403); return
            body=json.dumps(local_metadata(root),sort_keys=True).encode("utf-8")
            if len(body)>MAX_METADATA_BYTES: self.send_error(413); return
            self.send_response(200); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
    server=HTTPServer((host,port),Handler); context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile=cert,keyfile=key); context.load_verify_locations(cafile=client_ca); context.verify_mode=ssl.CERT_REQUIRED
    server.socket=context.wrap_socket(server.socket,server_side=True)
    print(f"mTLS metadata service listening on {host}:{port}; only approved certificate-pinned peers can read metadata")
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument("--data-dir",help="metadata directory; endpoints and private keys are never stored here")
    sub=parser.add_subparsers(dest="command",required=True); sub.add_parser("init")
    peer=sub.add_parser("peer"); ps=peer.add_subparsers(dest="peer_command",required=True)
    add=ps.add_parser("add"); add.add_argument("--peer-id",required=True); add.add_argument("--node-id",required=True); add.add_argument("--certificate-sha256",required=True); add.add_argument("--capability",action="append",default=[])
    approve=ps.add_parser("approve"); approve.add_argument("--peer-id",required=True); approve.add_argument("--confirm",action="store_true")
    connect=ps.add_parser("connect"); connect.add_argument("--peer-id",required=True); connect.add_argument("--endpoint",required=True); connect.add_argument("--ca-file",required=True); connect.add_argument("--client-cert",required=True); connect.add_argument("--client-key",required=True); connect.add_argument("--confirm",action="store_true")
    disconnect=ps.add_parser("disconnect"); disconnect.add_argument("--peer-id",required=True); disconnect.add_argument("--confirm",action="store_true")
    srv=sub.add_parser("serve"); srv.add_argument("--host",default="127.0.0.1"); srv.add_argument("--port",type=int,default=8765); srv.add_argument("--cert",required=True); srv.add_argument("--key",required=True); srv.add_argument("--client-ca",required=True)
    metadata=sub.add_parser("metadata"); ms=metadata.add_subparsers(dest="metadata_command",required=True)
    for kind in ("model","driver"):
        item=ms.add_parser("add-"+kind); item.add_argument("--file",required=True)
    mp=sub.add_parser("map"); mp.add_argument("--output")
    sub.add_parser("list")
    args=parser.parse_args(argv); root=data_root(args.data_dir)
    try:
        node=ensure_layout(root)
        if args.command=="init": print(json.dumps({"node_id":node["node_id"],"data_dir":str(root)},indent=2)); return 0
        if args.command=="peer" and args.peer_command=="add": register_peer(root,args.peer_id,args.node_id,args.certificate_sha256,args.capability); print(f"peer {args.peer_id} registered pending explicit approval"); return 0
        if args.command=="peer" and args.peer_command=="approve": approve_peer(root,args.peer_id,args.confirm); print(f"peer {args.peer_id} approved"); return 0
        if args.command=="peer" and args.peer_command=="connect": print(json.dumps(connect_peer(root,args.peer_id,args.endpoint,args.ca_file,args.client_cert,args.client_key,args.confirm),indent=2)); return 0
        if args.command=="peer" and args.peer_command=="disconnect": disconnect_peer(root,args.peer_id,args.confirm); print(f"peer {args.peer_id} disconnected"); return 0
        if args.command=="serve":
            if not 1<=args.port<=65535: raise MeshError("port must be between 1 and 65535")
            serve(root,args.host,args.port,args.cert,args.key,args.client_ca); return 0
        if args.command=="metadata":
            kind=args.metadata_command.removeprefix("add-"); record=json.loads(Path(args.file).read_text(encoding="utf-8")); add_metadata(root,kind,record); print(f"{kind} metadata stored"); return 0
        if args.command=="map":
            document=node_map(root)
            if args.output: atomic_json(Path(args.output),document)
            print(json.dumps(document,indent=2)); return 0
        if args.command=="list": print(json.dumps(load_peers(root),indent=2)); return 0
    except (MeshError,OSError,json.JSONDecodeError) as exc:
        print(f"[node-mesh] ERROR: {exc}",file=sys.stderr); return 2
    return 64

if __name__=="__main__": raise SystemExit(main())
