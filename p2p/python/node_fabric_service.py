#!/usr/bin/env python3
"""Consent-based Chimera node fabric control plane.

Discovery is explicit/bootstrap-only. Connections require an approved peer,
HTTPS certificate pinning and mutual TLS. Only bounded JSON knowledge records
are exchanged; executable code and raw model weights are never accepted.
"""
from __future__ import annotations
import argparse, hashlib, http.client, json, os, re, ssl, subprocess, time, uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit, unquote

ROOT=Path(__file__).resolve().parents[2]
DEFAULT_STATE=Path("/var/lib/chimera/network/node_fabric_state.json")
DEFAULT_MODEL_DB=Path("/var/lib/chimera/neural/federated_knowledge.json")
ALLOWED_KINDS={"research_record","model_metadata","embedding_metadata","telemetry_summary","evaluation_summary"}
MAX_RECORD_BYTES=256*1024
ENV_KEYS={"LANG","LC_ALL","TZ","EDITOR","VISUAL","PAGER","CHIMERA_DESKTOP_PROFILE","CHIMERA_TERMINAL","CHIMERA_SHELL"}
ENV_PROFILE=Path("/var/lib/chimera/environment-profile.json")
CORS_ORIGIN=os.getenv("CHIMERA_NODE_FABRIC_ORIGIN","")
HEX64=re.compile(r"^[0-9a-f]{64}$")

def atomic_json(path:Path, data:dict, mode:int=0o600)->None:
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    with tmp.open("w",encoding="utf-8") as f:
        json.dump(data,f,indent=2,sort_keys=True); f.write("\n"); f.flush(); os.fsync(f.fileno())
    os.chmod(tmp,mode)
    os.replace(tmp,path)

def read_json(path:Path, default:dict)->dict:
    if not path.exists(): return json.loads(json.dumps(default))
    data=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data,dict): raise ValueError(f"invalid JSON object: {path}")
    return data


def certificate_fingerprint_from_pem(pem_text:str)->str:
    """Return the SHA-256 pin for a PEM certificate, rejecting malformed input."""
    if not isinstance(pem_text,str) or "-----BEGIN CERTIFICATE-----" not in pem_text or "-----END CERTIFICATE-----" not in pem_text:
        raise ValueError("peer certificate must be a PEM-encoded X.509 certificate")
    try:
        der=ssl.PEM_cert_to_DER_cert(pem_text)
    except (ValueError,ssl.SSLError) as exc:
        raise ValueError("peer certificate PEM is malformed") from exc
    if not isinstance(der,bytes):
        der=bytes.fromhex(der)
    if not der:
        raise ValueError("peer certificate is empty")
    return hashlib.sha256(der).hexdigest()

class NodeFabric:
    def __init__(self,state_path=DEFAULT_STATE,model_db=DEFAULT_MODEL_DB,local_node_id=None,cert=None,key=None):
        self.state_path=Path(state_path); self.model_db_path=Path(model_db)
        self.cert=cert; self.key=key
        self.state=read_json(self.state_path,{"schema":"CHIMERA-NODE-FABRIC-2","local_node_id":local_node_id or "node-"+uuid.uuid4().hex,"sequence":0,"nodes":[],"events":[]})
        if local_node_id: self.state["local_node_id"]=local_node_id
        elif self.state.get("local_node_id") in (None,"","uninitialized"): self.state["local_node_id"]="node-"+uuid.uuid4().hex
        self.model_db=read_json(self.model_db_path,{"schema":"CHIMERA-FEDERATED-KNOWLEDGE-1","records":[],"outbox":[],"last_sequence_by_origin":{}})
        self.model_db.setdefault("outbox",[])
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
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,128}",node_id): raise ValueError("node ID must contain only letters, digits, dot, underscore or hyphen")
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
        n=self._node(node_id); remote_notified=False
        if n["connection_state"]=="connected" and self.cert and self.key:
            try:
                reply=self._post(n,"/api/node/v1/disconnect",{"protocol":"chimera-node/1","node_id":self.state["local_node_id"]})
                remote_notified=reply.get("disconnected") is True
            except Exception:
                remote_notified=False
        n["connection_state"]="disconnected"
        self.state["events"].append({"event":"node-disconnected","node_id":node_id,"remote_notified":remote_notified,"at":time.time()}); self.save(); return n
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
        self.model_db["outbox"].append({"record":record,"peer_node_id":node_id,"status":"acknowledged","sent_at":time.time()})
        self.state["events"].append({"event":"knowledge-shared","node_id":node_id,"record_id":record["record_id"],"at":time.time()}); self.save(); return record
    def accept(self,record,authenticated_peer_fingerprint=None):
        if not isinstance(record,dict): raise ValueError("record must be an object")
        digest=record.get("sha256"); body={k:v for k,v in record.items() if k!="sha256"}
        canonical=json.dumps(body,sort_keys=True,separators=(",",":")).encode()
        if len(canonical)>MAX_RECORD_BYTES or not isinstance(digest,str) or hashlib.sha256(canonical).hexdigest()!=digest: raise ValueError("knowledge record hash/size validation failed")
        if record.get("schema")!="CHIMERA-KNOWLEDGE-ENVELOPE-1" or record.get("kind") not in ALLOWED_KINDS: raise ValueError("unsupported knowledge schema or kind")
        origin=record.get("origin_node_id"); seq=record.get("sequence")
        peer=next((n for n in self.state["nodes"] if n["node_id"]==origin),None)
        if not peer or peer["trust_state"]!="approved" or not peer.get("model_exchange_consent"): raise PermissionError("origin node is not approved for model exchange")
        if not isinstance(authenticated_peer_fingerprint,str):
            raise PermissionError("model records require an authenticated mutual-TLS peer")
        authenticated=authenticated_peer_fingerprint.lower().replace(":","")
        if not HEX64.fullmatch(authenticated) or authenticated!=peer.get("certificate_sha256"):
            raise PermissionError("mutual TLS certificate does not match the claimed model-record origin")
        if peer["connection_state"]!="connected": raise ConnectionError("origin node is not connected")
        if not isinstance(seq,int) or seq<=self.model_db["last_sequence_by_origin"].get(origin,0): raise ValueError("replayed or invalid sequence")
        self.model_db["records"].append(record); self.model_db["last_sequence_by_origin"][origin]=seq; peer["last_sequence"]=seq
        self.state["events"].append({"event":"knowledge-accepted","node_id":origin,"record_id":record.get("record_id"),"at":time.time()}); self.save(); return record
    def map(self):
        return {"schema":"CHIMERA-NODE-MAP-1","local_node_id":self.state["local_node_id"],"nodes":[{"node_id":n["node_id"],"name":n["name"],"scope":n["scope"],"trust_state":n["trust_state"],"connection_state":n["connection_state"],"model_exchange_consent":n["model_exchange_consent"],"capabilities":n.get("peer_capabilities",n.get("capabilities",[]))} for n in self.state["nodes"]]}


class NodeFabricHandler(BaseHTTPRequestHandler):
    fabric: NodeFabric | None = None
    def _send(self,status,data):
        raw=json.dumps(data,sort_keys=True).encode()
        self.send_response(status); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(raw))); self.send_header("Cache-Control","no-store")
        origin=self.headers.get("Origin","")
        if CORS_ORIGIN and origin==CORS_ORIGIN:
            self.send_header("Access-Control-Allow-Origin",CORS_ORIGIN); self.send_header("Access-Control-Allow-Credentials","true"); self.send_header("Vary","Origin")
        self.end_headers(); self.wfile.write(raw)
    def _body(self):
        length=int(self.headers.get("Content-Length","0"))
        if length<1 or length>MAX_RECORD_BYTES: raise ValueError("invalid request body size")
        value=json.loads(self.rfile.read(length))
        if not isinstance(value,dict): raise ValueError("request body must be an object")
        return value
    def _require_admin(self):
        cert=self.connection.getpeercert(binary_form=True)
        expected=getattr(self,"admin_fingerprint",None)
        if not cert or not expected or hashlib.sha256(cert).hexdigest()!=expected:
            raise PermissionError("local System Manager client certificate is not authorized")
    def do_OPTIONS(self):
        origin=self.headers.get("Origin","")
        if not CORS_ORIGIN or origin!=CORS_ORIGIN:
            self._send(403,{"error":"origin is not allowed"}); return
        self.send_response(204); self.send_header("Access-Control-Allow-Origin",CORS_ORIGIN); self.send_header("Access-Control-Allow-Credentials","true"); self.send_header("Access-Control-Allow-Methods","GET, POST, OPTIONS"); self.send_header("Access-Control-Allow-Headers","Content-Type"); self.send_header("Access-Control-Max-Age","300"); self.send_header("Vary","Origin"); self.end_headers()
    def do_GET(self):
        try:
            if self.path.startswith("/api/node-fabric/") or self.path.startswith("/api/system/"): self._require_admin()
            if self.path=="/api/node-fabric/v1/nodes": self._send(200,self.fabric.map()); return
            if self.path=="/api/system/environment":
                profile=read_json(ENV_PROFILE,{"schema":"CHIMERA-ENVIRONMENT-PROFILE-1","variables":{}})
                self._send(200,{"profile":profile,"allowed_keys":sorted(ENV_KEYS),"applies_to":"new_user_sessions"}); return
            if self.path=="/api/system/registry":
                try:
                    result=subprocess.run(["chm-registry","list"],capture_output=True,text=True,timeout=5,check=False)
                    if result.returncode: raise RuntimeError(result.stderr.strip() or "registry command failed")
                    rows=[]
                    for line in result.stdout.splitlines():
                        parts=line.split("\t",2)
                        if len(parts)>=2: rows.append({"key":parts[0],"value":parts[1]})
                    self._send(200,{"backend":"Hive","read_only":False,"entries":rows}); return
                except (FileNotFoundError,subprocess.TimeoutExpired,RuntimeError) as exc:
                    self._send(503,{"backend":"Hive","read_only":True,"error":str(exc)}); return
            self._send(404,{"error":"not found"})
        except PermissionError as exc:
            self._send(403,{"error":str(exc)})
    def do_POST(self):
        try:
            path=self.path.rstrip("/")
            if path.startswith("/api/node-fabric/") or path.startswith("/api/system/"): self._require_admin()
            body=self._body()
            if path=="/api/system/environment":
                key=body.get("key"); value=body.get("value")
                if key not in ENV_KEYS or not isinstance(value,str) or len(value)>512 or any(ch in value for ch in "\r\n\0"):
                    raise ValueError("environment variable is not allowed or value is invalid")
                profile=read_json(ENV_PROFILE,{"schema":"CHIMERA-ENVIRONMENT-PROFILE-1","variables":{}})
                profile["variables"][key]=value; atomic_json(ENV_PROFILE,profile,0o644)
                self._send(200,{"key":key,"value":value,"applies_to":"new_user_sessions"}); return
            if path=="/api/system/registry":
                key=body.get("key"); value=body.get("value")
                if not isinstance(key,str) or not (key.startswith("settings/") or key.startswith("user/")) or ".." in key.split("/") or not isinstance(value,str) or len(key)>256 or len(value)>4096:
                    raise ValueError("only bounded settings/ and user/ registry keys may be edited")
                result=subprocess.run(["chm-registry","set",key,value],capture_output=True,text=True,timeout=5,check=False)
                if result.returncode: raise RuntimeError(result.stderr.strip() or "Hive registry update failed")
                self._send(200,{"key":key,"updated":True}); return
            if path=="/api/node-fabric/v1/nodes":
                result=self.fabric.add(body["node_id"],body.get("name",body["node_id"]),body["endpoint"],body["certificate_sha256"],body.get("scope","internet"),body.get("capabilities"))
                self._send(201,{"node":result}); return
            prefix="/api/node-fabric/v1/nodes/"
            if path.startswith(prefix):
                parts=path[len(prefix):].split("/")
                if len(parts)!=2: self._send(404,{"error":"not found"}); return
                node_id,action=unquote(parts[0]),parts[1]
                if action=="approve":
                    result=self.fabric.approve(node_id,False); self._send(200,{"node_id":node_id,"trust_state":result["trust_state"]}); return
                if action=="consent":
                    node=self.fabric._node(node_id)
                    if node["trust_state"]!="approved": raise PermissionError("approve node before setting exchange consent")
                    node["model_exchange_consent"]=bool(body.get("allow_model_exchange",False)); self.fabric.save()
                    self._send(200,{"node_id":node_id,"model_exchange_consent":node["model_exchange_consent"]}); return
                if action=="connect":
                    result=self.fabric.connect(node_id); self._send(200,{"node_id":node_id,"connection_state":result["connection_state"]}); return
                if action=="disconnect":
                    result=self.fabric.disconnect(node_id); self._send(200,{"node_id":node_id,"connection_state":result["connection_state"]}); return
            if path=="/api/node/v1/hello":
                peer_id=body.get("node_id"); peer=self.fabric._node(peer_id)
                cert=self.connection.getpeercert(binary_form=True)
                if not cert or hashlib.sha256(cert).hexdigest()!=peer["certificate_sha256"] or peer["trust_state"]!="approved":
                    raise PermissionError("mutual TLS identity is not an approved peer")
                nonce=body.get("nonce")
                if body.get("protocol")!="chimera-node/1" or not isinstance(nonce,str) or not 16<=len(nonce)<=128:
                    raise ValueError("invalid node hello")
                peer["connection_state"]="connected"; peer["last_seen"]=time.time(); self.fabric.save()
                self._send(200,{"protocol":"chimera-node/1","node_id":self.fabric.state["local_node_id"],"nonce":nonce,"accepted":True,"capabilities":["knowledge-json-v1"]}); return
            if path=="/api/node/v1/disconnect":
                peer_id=body.get("node_id"); peer=self.fabric._node(peer_id)
                cert=self.connection.getpeercert(binary_form=True)
                if not cert or hashlib.sha256(cert).hexdigest()!=peer["certificate_sha256"] or peer["trust_state"]!="approved":
                    raise PermissionError("mutual TLS identity is not an approved peer")
                peer["connection_state"]="disconnected"; self.fabric.save()
                self._send(200,{"disconnected":True,"node_id":peer_id}); return
            if path=="/api/model/v1/records":
                cert=self.connection.getpeercert(binary_form=True)
                if not cert:
                    raise PermissionError("model records require an authenticated mutual-TLS peer")
                peer_fingerprint=hashlib.sha256(cert).hexdigest()
                record=body
                self.fabric.accept(record,authenticated_peer_fingerprint=peer_fingerprint)
                self._send(200,{"accepted":True,"record_id":record.get("record_id")}); return
            self._send(404,{"error":"not found"})
        except KeyError as exc: self._send(400,{"error":"missing or unknown field: "+str(exc)})
        except PermissionError as exc: self._send(403,{"error":str(exc)})
        except (ValueError,json.JSONDecodeError) as exc: self._send(400,{"error":str(exc)})
        except (ConnectionError,RuntimeError,ssl.SSLError) as exc: self._send(502,{"error":str(exc)})
        except OSError as exc: self._send(503,{"error":"system storage unavailable: "+str(exc)})
    def log_message(self,fmt,*args): pass

def serve(fabric,listen,port,server_cert,server_key,client_ca,admin_fingerprint):
    admin_fingerprint=admin_fingerprint.lower().replace(":","")
    if not HEX64.fullmatch(admin_fingerprint): raise ValueError("admin client certificate pin must be a SHA-256 hex digest")
    if CORS_ORIGIN:
        origin=urlsplit(CORS_ORIGIN)
        if origin.scheme not in {"http","https"} or not origin.netloc or origin.path not in {"","/"} or origin.query or origin.fragment or origin.username or origin.password:
            raise ValueError("CORS origin must be one exact HTTP(S) origin; wildcards and opaque origins are forbidden")
    context=ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    context.load_cert_chain(server_cert,server_key)
    context.load_verify_locations(cafile=client_ca)
    context.verify_mode=ssl.CERT_REQUIRED
    server=HTTPServer((listen,port),type("BoundNodeFabricHandler",(NodeFabricHandler,),{"fabric":fabric,"admin_fingerprint":admin_fingerprint}))
    server.socket=context.wrap_socket(server.socket,server_side=True)
    print(f"Chimera node fabric listening on https://{listen}:{port} (mutual TLS required)")
    server.serve_forever()

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--state",default=str(DEFAULT_STATE)); p.add_argument("--model-db",default=str(DEFAULT_MODEL_DB)); p.add_argument("--local-node-id"); p.add_argument("--client-cert",default=os.getenv("CHIMERA_NODE_CERT")); p.add_argument("--client-key",default=os.getenv("CHIMERA_NODE_KEY"))
    sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("add"); a.add_argument("node_id"); a.add_argument("name"); a.add_argument("endpoint"); a.add_argument("fingerprint"); a.add_argument("--scope",choices=["local","internet"],default="internet")
    a=sub.add_parser("approve"); a.add_argument("node_id"); a.add_argument("--allow-model-exchange",action="store_true")
    for cmd in ("connect","disconnect"): a=sub.add_parser(cmd); a.add_argument("node_id")
    a=sub.add_parser("share"); a.add_argument("node_id"); a.add_argument("kind",choices=sorted(ALLOWED_KINDS)); a.add_argument("json_file")
    a=sub.add_parser("accept"); a.add_argument("json_file"); a.add_argument("--peer-cert",required=True,help="PEM certificate pinned to the claimed origin node"); a.add_argument("--offline-operator-approved",action="store_true",help="confirm this offline import was explicitly approved by the local operator")
    sub.add_parser("map"); sub.add_parser("list"); s=sub.add_parser("serve"); s.add_argument("--listen",default="0.0.0.0"); s.add_argument("--port",type=int,default=9443); s.add_argument("--server-cert",required=True); s.add_argument("--server-key",required=True); s.add_argument("--client-ca",required=True); s.add_argument("--admin-cert-sha256",required=True)
    args=p.parse_args(); f=NodeFabric(args.state,args.model_db,args.local_node_id,args.client_cert,args.client_key)
    if args.cmd=="serve": serve(f,args.listen,args.port,args.server_cert,args.server_key,args.client_ca,args.admin_cert_sha256); return 0
    if args.cmd=="add": result=f.add(args.node_id,args.name,args.endpoint,args.fingerprint,args.scope)
    elif args.cmd=="approve": result=f.approve(args.node_id,args.allow_model_exchange)
    elif args.cmd=="connect": result=f.connect(args.node_id)
    elif args.cmd=="disconnect": result=f.disconnect(args.node_id)
    elif args.cmd=="share": result=f.share(args.node_id,args.kind,json.loads(Path(args.json_file).read_text()))
    elif args.cmd=="accept":
        if not args.offline_operator_approved: raise PermissionError("offline model import requires explicit local operator approval")
        peer_fingerprint=certificate_fingerprint_from_pem(Path(args.peer_cert).read_text(encoding="ascii"))
        result=f.accept(json.loads(Path(args.json_file).read_text(encoding="utf-8")),authenticated_peer_fingerprint=peer_fingerprint)
    elif args.cmd=="map": result=f.map()
    else: result=f.state
    print(json.dumps(result,indent=2)); return 0
if __name__=="__main__": raise SystemExit(main())
