import hashlib, json
import pytest
from p2p.python.node_fabric_service import NodeFabric

def make(tmp_path):
    return NodeFabric(tmp_path/"nodes.json",tmp_path/"model.json",local_node_id="local-node")

def add_approved(f, exchange=True):
    f.add("peer-1","Peer One","https://node.example:9443","a"*64,"local")
    f.approve("peer-1",model_exchange=exchange)
    return f._node("peer-1")

def test_nodes_require_approval_before_connection(tmp_path):
    f=make(tmp_path); f.add("peer-1","Peer One","https://node.example:9443","a"*64,"local")
    with pytest.raises(PermissionError): f.connect("peer-1")
    assert f._node("peer-1")["connection_state"]=="disconnected"

def test_model_exchange_requires_connection_and_opt_in(tmp_path):
    f=make(tmp_path); n=add_approved(f,exchange=False); n["connection_state"]="connected"
    with pytest.raises(PermissionError): f.share("peer-1","research_record",{"title":"test"})

def test_model_record_hash_replay_and_allowlist(tmp_path):
    f=make(tmp_path); n=add_approved(f); n["connection_state"]="connected"
    body={"schema":"CHIMERA-KNOWLEDGE-ENVELOPE-1","origin_node_id":"peer-1","sequence":1,"record_id":"r1","kind":"research_record","created_at":1.0,"payload":{"title":"NIC research"}}
    body["sha256"]=hashlib.sha256(json.dumps({k:v for k,v in body.items()},sort_keys=True,separators=(",",":")).encode()).hexdigest()
    assert f.accept(body,authenticated_peer_fingerprint="a"*64)["record_id"]=="r1"
    with pytest.raises(ValueError): f.accept(body,authenticated_peer_fingerprint="a"*64)
    bad={k:v for k,v in body.items() if k!="sha256"}; bad["kind"]="executable"
    bad["sha256"]=hashlib.sha256(json.dumps(bad,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    with pytest.raises(ValueError,match="unsupported knowledge"): f.accept(bad,authenticated_peer_fingerprint="a"*64)

def test_node_map_never_claims_unapproved_node_connected(tmp_path):
    f=make(tmp_path); f.add("peer-1","Peer One","https://node.example","b"*64)
    m=f.map()
    assert m["local_node_id"]=="local-node"
    assert m["nodes"][0]["trust_state"]=="discovered"
    assert m["nodes"][0]["connection_state"]=="disconnected"

def test_reject_non_https_or_bad_certificate_pin(tmp_path):
    f=make(tmp_path)
    with pytest.raises(ValueError): f.add("peer","Peer","http://node.example","c"*64)
    with pytest.raises(ValueError): f.add("peer","Peer","https://node.example","not-a-pin")

def test_acknowledged_model_record_is_persisted_in_outbox(tmp_path):
    f=make(tmp_path); n=add_approved(f,exchange=True); n["connection_state"]="connected"
    f._post=lambda node,path,payload: {"accepted":True,"record_id":payload["record_id"]}
    record=f.share("peer-1","model_metadata",{"model":"temporal-memory-v1"})
    assert f.model_db["outbox"][0]["record"]["record_id"]==record["record_id"]
    assert f.model_db["outbox"][0]["status"]=="acknowledged"
    assert f.state["sequence"]==1

def test_model_record_import_requires_authenticated_peer_identity(tmp_path):
    f=make(tmp_path); n=add_approved(f); n["connection_state"]="connected"
    body={"schema":"CHIMERA-KNOWLEDGE-ENVELOPE-1","origin_node_id":"peer-1","sequence":1,"record_id":"r-no-peer","kind":"research_record","created_at":1.0,"payload":{"title":"missing peer identity"}}
    body["sha256"]=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    with pytest.raises(PermissionError,match="authenticated mutual-TLS peer"):
        f.accept(body)


def test_model_record_mtls_identity_must_match_claimed_origin(tmp_path):
    f=make(tmp_path); n=add_approved(f); n["connection_state"]="connected"
    body={"schema":"CHIMERA-KNOWLEDGE-ENVELOPE-1","origin_node_id":"peer-1","sequence":1,"record_id":"r-mtls","kind":"research_record","created_at":1.0,"payload":{"title":"identity binding"}}
    body["sha256"]=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    with pytest.raises(PermissionError,match="certificate does not match"):
        f.accept(body,authenticated_peer_fingerprint="f"*64)
    assert f.accept(body,authenticated_peer_fingerprint="a"*64)["record_id"]=="r-mtls"


def test_offline_import_fingerprint_uses_der_certificate_bytes(monkeypatch):
    import p2p.python.node_fabric_service as service
    monkeypatch.setattr(service.ssl,"PEM_cert_to_DER_cert",lambda pem: b"der-certificate")
    expected=hashlib.sha256(b"der-certificate").hexdigest()
    assert service.certificate_fingerprint_from_pem(
        "-----BEGIN CERTIFICATE-----\nZmFrZQ==\n-----END CERTIFICATE-----"
    )==expected

def test_offline_import_rejects_non_pem_certificate():
    import p2p.python.node_fabric_service as service
    with pytest.raises(ValueError,match="PEM-encoded"):
        service.certificate_fingerprint_from_pem("not a certificate")

def test_offline_import_requires_explicit_operator_approval(tmp_path,monkeypatch):
    import sys
    import p2p.python.node_fabric_service as service
    monkeypatch.setattr(sys,"argv",[
        "node_fabric_service","--state",str(tmp_path/"nodes.json"),
        "--model-db",str(tmp_path/"model.json"),"accept",
        str(tmp_path/"record.json"),"--peer-cert",str(tmp_path/"peer.pem")
    ])
    with pytest.raises(PermissionError,match="explicit local operator approval"):
        service.main()

def test_offline_import_rejects_malformed_pem():
    import p2p.python.node_fabric_service as service
    malformed = "-----BEGIN CERTIFICATE-----\nnot-base64!\n-----END CERTIFICATE-----"
    with pytest.raises(ValueError, match="malformed"):
        service.certificate_fingerprint_from_pem(malformed)
