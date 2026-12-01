#!/usr/bin/env python3
"""Consent-based Chimera node fabric control plane.

Discovery is explicit/bootstrap-only. Connections require an approved peer,
HTTPS certificate pinning and mutual TLS. Only bounded JSON knowledge records
are exchanged; executable code and raw model weights are never accepted.
"""
from __future__ import annotations
import argparse, hashlib, http.client, json, os, re, ssl, time, uuid
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[2]
DEFAULT_STATE=ROOT/"data/network/node_fabric_state.json"
DEFAULT_MODEL_DB=ROOT/"data/neural/federated_knowledge.json"
ALLOWED_KINDS={"research_record","model_metadata","embedding_metadata","telemetry_summary","evaluation_summary"}
MAX_RECORD_BYTES=256*1024
HEX64=re.compile(r"^[0-9a-f]{64}$")

def atomic_json(path:Path, data:dict)->None:
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    with tmp.open("w",encoding="utf-8") as f:
        json.dump(data,f,indent=2,sort_keys=True); f.write("\n"); f.flush(); os.fsync(f.fileno())
    os.replace(tmp,path)

def read_json(path:Path, default:dict)->dict:
    if not path.exists(): return json.loads(json.dumps(default))
    data=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data,dict): raise ValueError(f"invalid JSON object: {path}")
    return data

class NodeFabric:
    def __init__(self,state_path=DEFAULT_STATE,model_db=DEFAULT_MODEL_DB,local_node_id=None,cert=None,key=None):
        self.state_path=Path(state_path); self.model_db_path=Path(model_db)
        self.cert=cert; self.key=key
        self.state=read_json(self.state_path,{"schema":"CHIMERA-NODE-FABRIC-2","local_node_id":local_node_id or "node-"+uuid.uuid4().hex,"sequence":0,"nodes":[],"events":[]})
        if local_node_id: self.state["local_node_id"]=local_node_id
        self.model_db=read_json(self.model_db_path,{"schema":"CHIMERA-FEDERATED-KNOWLEDGE-1","records":[],"last_sequence_by_origin":{}})
    def save(self):
        atomic_json(self.state_path,self.state)
        atomic_json(self.model_db_path,self.model_db)
    def _node(self,node_id):
        for node in self.state["nodes"]:
            if node.get("node_id")==node_id:return node
        raise KeyError(f"unknown node: {node_id}")
    def add(self,node_id,name,endpoint,fingerprint,scope="internet",capabilities=None):
        u=urlsplit(endpoint)
        if u.scheme!="https" or not u.hostname or u.username or u.password or u.fragment:
            raise ValueError("peer endpoint must be an https URL without embedded credentials or fragment")
        fp=fingerprint.lower().replace(":","")
        if not HEX64.fullmatch(fp): raise ValueError("certificate fingerprint must be a SHA-256 hex digest")
        if scope not in {"local","internet"}: raise ValueError("scope must be local or internet")
        if node_id==self.state["local_node_id"]: raise ValueError("cannot add this node as its own peer")
        if any(n["node_id"]==node_id for n in self.state["nodes"]): raise ValueError("node already exists")
        item={"node_id":node_id,"name":name,"endpoint":endpoint.rstrip("/"),"scope":scope,"certificate_sha256":fp,"trust_state":"discovered","connection_state":"disconnected","capabilities":capabilities or ["knowledge-json-v1"],"model_exchange_consent":False,"last_sequence":0,"last_seen":None}
        self.state["nodes"].append(item); self.state["events"].append({"event":"node-discovered","node_id":node_id,"at":time.time()}); self.save()
        return item
    def approve(self,node_id,model_exchange=False):
        n=self._node(node_id); n["trust_state"]="approved"; n["model_exchange_consent"]=bool(model_exchange); n["approved_at"]=time.time()
        self.state["events"].append({"event":"node-approved","node_id":node_id,"model_exchange":bool(model_exchange),"at":time.time()}); self.save(); return n
    def _post(self,node,path,payload):
        u=urlsplit(node["endpoint"])
        ctx=ssl.create_default_context()
        if not self.cert or not self.key: raise RuntimeError("mutual TLS client certificate/key are required")
        ctx.load_cert_chain(self.cert,self.key)
        conn=http.client.HTTPSConnection(u.hostname,u.port or 443,context=ctx,timeout=10)
        try:
            conn.connect()
            cert=conn.sock.getpeercert(binary_form=True)
            actual=hashlib.sha256(cert).hexdigest()
            if actual!=node["certificate_sha256"]: raise ssl.SSLError("peer certificate pin mismatch")
            body=json.dumps(payload,sort_keys=True,separators=(",",":")).encode()
            conn.request("POST",(u.path.rstrip("/") + path),body,{"Content-Type":"application/json","Content-Length":str(len(body))})
            response=conn.getresponse()
            raw=response.read(MAX_RECORD_BYTES+1)
            if len(raw)>MAX_RECORD_BYTES: raise ValueError("peer response exceeds size limit")
            if response.status<200 or response.status>=300: raise RuntimeError(f"peer returned HTTP {response.status}")
            data=json.loads(raw or b"{}")
            if not isinstance(data,dict): raise ValueError("peer response must be a JSON object")
            return data
        finally: conn.close()
    def connect(self,node_id):
        n=self._node(node_id)
        if n["trust_state"]!="approved": raise PermissionError("node requires explicit user approval before connecting")
        hello={"protocol":"chimera-node/1","node_id":self.state["local_node_id"],"nonce":uuid.uuid4().hex,"capabilities":["knowledge-json-v1"],"model_exchange_consent":False}
        reply=self._post(n,"/api/node/v1/hello",hello)
        if reply.get("protocol")!="chimera-node/1" or reply.get("node_id")!=node_id or reply.get("nonce")!=hello["nonce"] or reply.get("accepted") is not True:
            raise ValueError("peer handshake identity, protocol or nonce validation failed")
        n["connection_state"]="connected"; n["last_seen"]=time.time(); n["peer_capabilities"]=reply.get("capabilities",[])
        self.state["events"].append({"event":"node-connected","node_id":node_id,"at":time.time()}); self.save(); return n
    def disconnect(self,node_id):
        n=self._node(node_id); n["connection_state"]="disconnected"
        self.state["events"].append({"event":"node-disconnected","node_id":node_id,"at":time.time()}); self.save(); return n
    def share(self,node_id,kind,payload):
        n=self._node(node_id)
        if n["connection_state"]!="connected": raise ConnectionError("node is not connected")
        if not n.get("model_exchange_consent"): raise PermissionError("model-information exchange is not approved for this node")
        if kind not in ALLOWED_KINDS: raise ValueError("record kind is not on the model-information allowlist")
        self.state["sequence"]+=1
        record={"schema":"CHIMERA-KNOWLEDGE-ENVELOPE-1","origin_node_id":self.state["local_node_id"],"sequence":self.state["sequence"],"record_id":uuid.uuid4().hex,"kind":kind,"created_at":time.time(),"payload":payload}
        canonical=json.dumps(record,sort_keys=True,separators=(",",":")).encode()
        if len(canonical)>MAX_RECORD_BYTES: raise ValueError("knowledge record exceeds size limit")
        record["sha256"]=hashlib.sha256(canonical).hexdigest()
        reply=self._post(n,"/api/model/v1/records",record)
        if reply.get("accepted") is not True or reply.get("record_id")!=record["record_id"]: raise ValueError("peer did not acknowledge the exact record")
        self.state["events"].append({"event":"knowledge-shared","node_id":node_id,"record_id":record["record_id"],"at":time.time()}); self.save(); return record
    def accept(self,record):
        if not isinstance(record,dict): raise ValueError("record must be an object")
        digest=record.get("sha256"); body={k:v for k,v in record.items() if k!="sha256"}
        canonical=json.dumps(body,sort_keys=True,separators=(",",":")).encode()
        if len(canonical)>MAX_RECORD_BYTES or not isinstance(digest,str) or hashlib.sha256(canonical).hexdigest()!=digest: raise ValueError("knowledge record hash/size validation failed")
        if record.get("schema")!="CHIMERA-KNOWLEDGE-ENVELOPE-1" or record.get("kind") not in ALLOWED_KINDS: raise ValueError("unsupported knowledge schema or kind")
        origin=record.get("origin_node_id"); seq=record.get("sequence")
        peer=next((n for n in self.state["nodes"] if n["node_id"]==origin),None)
        if not peer or peer["trust_state"]!="approved" or not peer.get("model_exchange_consent"): raise PermissionError("origin node is not approved for model exchange")
        if peer["connection_state"]!="connected": raise ConnectionError("origin node is not connected")
        if not isinstance(seq,int) or seq<=self.model_db["last_sequence_by_origin"].get(origin,0): raise ValueError("replayed or invalid sequence")
        self.model_db["records"].append(record); self.model_db["last_sequence_by_origin"][origin]=seq; peer["last_sequence"]=seq
        self.state["events"].append({"event":"knowledge-accepted","node_id":origin,"record_id":record.get("record_id"),"at":time.time()}); self.save(); return record
    def map(self):
        return {"schema":"CHIMERA-NODE-MAP-1","local_node_id":self.state["local_node_id"],"nodes":[{"node_id":n["node_id"],"name":n["name"],"scope":n["scope"],"trust_state":n["trust_state"],"connection_state":n["connection_state"],"model_exchange_consent":n["model_exchange_consent"],"capabilities":n.get("peer_capabilities",n.get("capabilities",[]))} for n in self.state["nodes"]]}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--state",default=str(DEFAULT_STATE)); p.add_argument("--model-db",default=str(DEFAULT_MODEL_DB)); p.add_argument("--local-node-id"); p.add_argument("--client-cert",default=os.getenv("CHIMERA_NODE_CERT")); p.add_argument("--client-key",default=os.getenv("CHIMERA_NODE_KEY"))
    sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("add"); a.add_argument("node_id"); a.add_argument("name"); a.add_argument("endpoint"); a.add_argument("fingerprint"); a.add_argument("--scope",choices=["local","internet"],default="internet")
    a=sub.add_parser("approve"); a.add_argument("node_id"); a.add_argument("--allow-model-exchange",action="store_true")
    for cmd in ("connect","disconnect"): a=sub.add_parser(cmd); a.add_argument("node_id")
    a=sub.add_parser("share"); a.add_argument("node_id"); a.add_argument("kind",choices=sorted(ALLOWED_KINDS)); a.add_argument("json_file")
    a=sub.add_parser("accept"); a.add_argument("json_file")
    sub.add_parser("map"); sub.add_parser("list")
    args=p.parse_args(); f=NodeFabric(args.state,args.model_db,args.local_node_id,args.client_cert,args.client_key)
    if args.cmd=="add": result=f.add(args.node_id,args.name,args.endpoint,args.fingerprint,args.scope)
    elif args.cmd=="approve": result=f.approve(args.node_id,args.allow_model_exchange)
    elif args.cmd=="connect": result=f.connect(args.node_id)
    elif args.cmd=="disconnect": result=f.disconnect(args.node_id)
    elif args.cmd=="share": result=f.share(args.node_id,args.kind,json.loads(Path(args.json_file).read_text()))
    elif args.cmd=="accept": result=f.accept(json.loads(Path(args.json_file).read_text()))
    elif args.cmd=="map": result=f.map()
    else: result=f.state
    print(json.dumps(result,indent=2)); return 0
if __name__=="__main__": raise SystemExit(main())
