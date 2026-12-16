import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
SPEC=importlib.util.spec_from_file_location("chimera_node_mesh",ROOT/"tools/network/chimera-node-mesh.py")
mesh=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mesh)

class NodeMeshTests(unittest.TestCase):
    def test_user_database_seeds_from_installed_metadata_templates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); templates=root/"templates"; templates.mkdir()
            model={"schema":"CHIMERA-MODELS-1","records":[{"model_id":"seeded-rnn","version":"1","sha256":"9"*64}]}
            mesh.atomic_json(templates/"models.json",model)
            with patch.dict(os.environ,{"CHIMERA_NODE_MESH_TEMPLATES":str(templates)}):
                data=root/"user-state"; mesh.ensure_layout(data)
            loaded=json.loads((data/"models.json").read_text())
            self.assertEqual(loaded["records"][0]["model_id"],"seeded-rnn")

    def test_peer_registration_is_pending_and_does_not_store_endpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); mesh.register_peer(root,"node-b","peer-node-b","a"*64,["models","drivers"])
            peer=mesh.load_peers(root)["records"][0]
            self.assertEqual(peer["trust_state"],"pending"); self.assertFalse(peer["connected"])
            self.assertNotIn("endpoint",peer); self.assertNotIn("addresses",peer)
            with self.assertRaisesRegex(mesh.MeshError,"already exists"):
                mesh.register_peer(root,"node-b","peer-node-b","a"*64,[])

    def test_connect_requires_approval_and_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); mesh.register_peer(root,"node-b","peer-node-b","a"*64,[])
            with self.assertRaisesRegex(mesh.MeshError,"not approved"):
                mesh.connect_peer(root,"node-b","https://peer.example:8765","ca.pem","client.pem","client.key",True)
            mesh.approve_peer(root,"node-b",True)
            with patch("builtins.input", return_value="n"):
                with self.assertRaisesRegex(mesh.MeshError,"cancelled"):
                    mesh.connect_peer(root,"node-b","https://peer.example:8765","ca.pem","client.pem","client.key",False)

    def test_inbound_peer_requires_approved_identity_and_certificate_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); cert=b"test-certificate"; digest=__import__("hashlib").sha256(cert).hexdigest()
            mesh.register_peer(root,"node-b","peer-node-b",digest,[])
            with self.assertRaisesRegex(mesh.MeshError,"not approved"):
                mesh.authorize_inbound_peer(root,"node-b","peer-node-b",cert)
            mesh.approve_peer(root,"node-b",True)
            with self.assertRaisesRegex(mesh.MeshError,"fingerprint mismatch"):
                mesh.authorize_inbound_peer(root,"node-b","peer-node-b",b"wrong-certificate")
            peer=mesh.authorize_inbound_peer(root,"node-b","peer-node-b",cert)
            self.assertTrue(peer["connected"])

    def test_https_endpoint_only(self):
        self.assertEqual(mesh.validate_endpoint("https://peer.example:8765").hostname,"peer.example")
        for endpoint in ("http://peer.example","https://user:pass@peer.example","https://peer.example/api"):
            with self.assertRaises(mesh.MeshError): mesh.validate_endpoint(endpoint)

    def test_node_map_only_exposes_approved_connected_edges(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); mesh.register_peer(root,"node-b","peer-node-b","a"*64,["models"]); mesh.approve_peer(root,"node-b",True)
            db=mesh.load_peers(root); mesh.find_peer(db,"node-b")["connected"]=True; mesh.write_peers(root,db)
            graph=mesh.node_map(root)
            self.assertEqual(len(graph["nodes"]),2); self.assertEqual(len(graph["edges"]),1)
            self.assertEqual(graph["edges"][0]["transport"],"https-mtls")
            self.assertTrue(all("addresses" not in node for node in graph["nodes"]))

    def test_model_and_driver_metadata_are_digest_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            mesh.add_metadata(root,"model",{"model_id":"koronos-rnn-v1","model_type":"rnn","architecture":"GRU","version":"1.0","sha256":"b"*64,"weights":"not stored"})
            mesh.add_metadata(root,"driver",{"driver_id":"virtio-net","device_class":"network","version":"1.0","package_sha256":"c"*64,"binary":"not stored"})
            models=json.loads((root/"models.json").read_text()); drivers=json.loads((root/"drivers.json").read_text())
            self.assertEqual(models["records"][0]["sha256"],"b"*64); self.assertNotIn("weights",models["records"][0])
            self.assertEqual(drivers["records"][0]["package_sha256"],"c"*64); self.assertNotIn("binary",drivers["records"][0])

    def test_metadata_exchange_drops_unapproved_payload_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            mesh.ensure_layout(root)
            model_db={"schema":"CHIMERA-MODELS-1","records":[{"model_id":"safe-rnn","version":"1","sha256":"e"*64,"weights":"must-not-leak","private_key":"must-not-leak"}]}
            mesh.atomic_json(root/"models.json",model_db)
            local=mesh.local_metadata(root)
            self.assertNotIn("weights",local["models"][0])
            self.assertNotIn("private_key",local["models"][0])
            remote={"schema":mesh.MESH_SCHEMA,"node_id":"peer-node","models":[{"model_id":"remote-rnn","version":"1","sha256":"f"*64,"weights":"not allowed"}],"drivers":[],"secret":"not allowed"}
            clean=mesh.validate_metadata(remote,"peer-node")
            self.assertNotIn("weights",clean["models"][0])
            self.assertNotIn("secret",clean)

    def test_remote_metadata_checks_node_identity_and_hashes(self):
        document={"schema":mesh.MESH_SCHEMA,"node_id":"peer-node-b","models":[{"model_id":"remote-rnn","sha256":"d"*64}],"drivers":[]}
        self.assertEqual(mesh.validate_metadata(document,"peer-node-b")["node_id"],"peer-node-b")
        with self.assertRaisesRegex(mesh.MeshError,"identity"): mesh.validate_metadata(document,"other-node")
        document["models"]=[{"sha256":"bad"}]
        with self.assertRaisesRegex(mesh.MeshError,"digest"): mesh.validate_metadata(document,"peer-node-b")

    def test_disconnect_requires_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); mesh.register_peer(root,"node-b","peer-node-b","a"*64,[]); mesh.approve_peer(root,"node-b",True)
            db=mesh.load_peers(root); mesh.find_peer(db,"node-b")["connected"]=True; mesh.write_peers(root,db)
            with patch("builtins.input", return_value="n"):
                with self.assertRaisesRegex(mesh.MeshError,"cancelled"): mesh.disconnect_peer(root,"node-b",False)
            mesh.disconnect_peer(root,"node-b",True)
            self.assertFalse(mesh.find_peer(mesh.load_peers(root),"node-b")["connected"])

if __name__=="__main__":
    unittest.main()
