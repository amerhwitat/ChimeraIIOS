import importlib.util, json
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[2]
SPEC=importlib.util.spec_from_file_location("chimera_node_mesh",ROOT/"tools/network/chimera-node-mesh.py")
mesh=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(mesh)

def test_peer_registration_is_pending_and_does_not_store_endpoint(tmp_path):
    mesh.register_peer(tmp_path,"node-b","peer-node-b","a"*64,["models","drivers"])
    peer=mesh.load_peers(tmp_path)["records"][0]
    assert peer["trust_state"]=="pending" and peer["connected"] is False
    assert "endpoint" not in peer and "addresses" not in peer
    with pytest.raises(mesh.MeshError,match="already exists"): mesh.register_peer(tmp_path,"node-b","peer-node-b","a"*64,[])

def test_connect_requires_approval_and_confirmation(tmp_path):
    mesh.register_peer(tmp_path,"node-b","peer-node-b","a"*64,[])
    with pytest.raises(mesh.MeshError,match="not approved"):
        mesh.connect_peer(tmp_path,"node-b","https://peer.example:8765","ca.pem","client.pem","client.key",True)
    mesh.approve_peer(tmp_path,"node-b",True)
    with pytest.raises(mesh.MeshError,match="confirmation"):
        mesh.connect_peer(tmp_path,"node-b","https://peer.example:8765","ca.pem","client.pem","client.key",False)

def test_https_endpoint_only():
    assert mesh.validate_endpoint("https://peer.example:8765").hostname=="peer.example"
    for endpoint in ("http://peer.example","https://user:pass@peer.example","https://peer.example/api"):
        with pytest.raises(mesh.MeshError): mesh.validate_endpoint(endpoint)

def test_node_map_only_exposes_approved_connected_edges(tmp_path):
    mesh.register_peer(tmp_path,"node-b","peer-node-b","a"*64,["models"]); mesh.approve_peer(tmp_path,"node-b",True)
    db=mesh.load_peers(tmp_path); mesh.find_peer(db,"node-b")["connected"]=True; mesh.write_peers(tmp_path,db)
    graph=mesh.node_map(tmp_path)
    assert len(graph["nodes"])==2 and len(graph["edges"])==1
    assert graph["edges"][0]["transport"]=="https-mtls"
    assert all("addresses" not in node for node in graph["nodes"])

def test_model_and_driver_metadata_are_digest_only(tmp_path):
    mesh.add_metadata(tmp_path,"model",{"model_id":"koronos-rnn-v1","model_type":"rnn","architecture":"GRU","version":"1.0","sha256":"b"*64,"weights":"not stored"})
    mesh.add_metadata(tmp_path,"driver",{"driver_id":"virtio-net","device_class":"network","version":"1.0","package_sha256":"c"*64,"binary":"not stored"})
    models=json.loads((tmp_path/"models.json").read_text()); drivers=json.loads((tmp_path/"drivers.json").read_text())
    assert models["records"][0]["sha256"]=="b"*64 and "weights" not in models["records"][0]
    assert drivers["records"][0]["package_sha256"]=="c"*64 and "binary" not in drivers["records"][0]

def test_remote_metadata_checks_node_identity_and_hashes():
    doc={"schema":mesh.MESH_SCHEMA,"node_id":"peer-node-b","models":[{"sha256":"d"*64}],"drivers":[]}
    assert mesh.validate_metadata(doc,"peer-node-b")["node_id"]=="peer-node-b"
    with pytest.raises(mesh.MeshError,match="identity"): mesh.validate_metadata(doc,"other-node")
    doc["models"]=[{"sha256":"bad"}]
    with pytest.raises(mesh.MeshError,match="digest"): mesh.validate_metadata(doc,"peer-node-b")

def test_disconnect_requires_confirmation(tmp_path):
    mesh.register_peer(tmp_path,"node-b","peer-node-b","a"*64,[]); mesh.approve_peer(tmp_path,"node-b",True)
    db=mesh.load_peers(tmp_path); mesh.find_peer(db,"node-b")["connected"]=True; mesh.write_peers(tmp_path,db)
    with pytest.raises(mesh.MeshError,match="confirmation"): mesh.disconnect_peer(tmp_path,"node-b",False)
    mesh.disconnect_peer(tmp_path,"node-b",True)
    assert mesh.find_peer(mesh.load_peers(tmp_path),"node-b")["connected"] is False
