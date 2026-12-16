#!/usr/bin/env python3
"""Bounded, robots-aware, provenance-preserving research crawler for Chimera."""
from __future__ import annotations
import argparse, hashlib, json, re, time, urllib.parse, urllib.request, urllib.robotparser
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "knowledge" / "research_sources.json"
DATABASE = ROOT / "data" / "neural" / "knowledge_database.json"

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(); self.title=[]; self.parts=[]; self.links=[]
        self._title=False; self._skip=0; self._capture=0
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag == "title": self._title=True
        if tag in {"script","style","noscript","svg","nav","footer","header"}: self._skip+=1
        if tag in {"main","article","p","li","h1","h2","h3"}: self._capture+=1
        if tag == "a" and a.get("href"): self.links.append(a["href"])
    def handle_endtag(self, tag):
        if tag == "title": self._title=False
        if tag in {"script","style","noscript","svg","nav","footer","header"}: self._skip=max(0,self._skip-1)
        if tag in {"main","article","p","li","h1","h2","h3"}: self._capture=max(0,self._capture-1)
    def handle_data(self, data):
        value=re.sub(r"\s+"," ",data).strip()
        if not value or self._skip: return
        if self._title: self.title.append(value)
        if self._capture: self.parts.append(value)

def canonical(url):
    p=urllib.parse.urlsplit(url)
    if p.scheme != "https" or not p.hostname: return None
    path=re.sub(r"/{2,}","/",p.path or "/")
    return urllib.parse.urlunsplit(("https",p.netloc.lower(),path,"",""))

def allowed(url, host):
    p=urllib.parse.urlsplit(url)
    return p.scheme=="https" and (p.hostname or "").lower()==host

def robots_allowed(url, agent, cache):
    host=urllib.parse.urlsplit(url).netloc
    if host not in cache:
        rp=urllib.robotparser.RobotFileParser()
        rp.set_url("https://"+host+"/robots.txt")
        try: rp.read()
        except Exception: return False
        cache[host]=rp
    return cache[host].can_fetch(agent,url)

def fetch_page(url, cfg, robots):
    agent=cfg["user_agent"]
    if not robots_allowed(url,agent,robots): return None
    req=urllib.request.Request(url,headers={"User-Agent":agent,"Accept":"text/html"})
    with urllib.request.urlopen(req,timeout=cfg["timeout_seconds"]) as response:
        final=canonical(response.geturl())
        if not final or urllib.parse.urlsplit(final).hostname != urllib.parse.urlsplit(url).hostname: return None
        if "text/html" not in response.headers.get("Content-Type","").lower(): return None
        data=response.read(cfg["max_bytes_per_page"]+1)
        if len(data)>cfg["max_bytes_per_page"]: return None
        charset=response.headers.get_content_charset() or "utf-8"
        text=data.decode(charset,errors="replace")
    parser=PageParser(); parser.feed(text)
    body=re.sub(r"\s+"," "," ".join(parser.parts)).strip()
    title=" ".join(parser.title).strip()[:240]
    links=[]
    for href in parser.links:
        absolute=canonical(urllib.parse.urljoin(final,href))
        if absolute: links.append(absolute)
    return final,title,body,links

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--run",action="store_true",help="explicitly authorize this bounded network crawl")
    ap.add_argument("--max-pages",type=int,default=None)
    args=ap.parse_args()
    if not args.run: raise SystemExit("network access disabled: rerun with --run")
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    if not manifest.get("enabled"): raise SystemExit("research crawler disabled in manifest")
    cfg=manifest["crawler"]
    page_limit=max(1,min(args.max_pages or cfg["max_pages_per_run"],cfg["max_pages_per_run"]))
    db=json.loads(DATABASE.read_text(encoding="utf-8"))
    seen={e.get("source_url","")+"#"+e.get("content_sha256","") for e in db.get("entries",[])}
    queue=[]
    for source in manifest["sources"]:
        seed=canonical(source["url"])
        if seed: queue.append((seed,0,source))
    visited=set(); robots={}; last_host={}; added=0; scanned=0
    while queue and scanned<page_limit:
        url,depth,source=queue.pop(0)
        if url in visited: continue
        visited.add(url)
        host=urllib.parse.urlsplit(url).hostname
        if not allowed(url,host): continue
        delay=float(cfg["delay_seconds"]); wait=delay-(time.monotonic()-last_host.get(host,0))
        if wait>0: time.sleep(wait)
        last_host[host]=time.monotonic()
        try: page=fetch_page(url,cfg,robots)
        except Exception as exc:
            print("skip",url,str(exc)[:180]); continue
        scanned+=1
        if not page: continue
        final,title,body,links=page
        if len(body)>=100:
            excerpt=body[:cfg["max_excerpt_chars"]]
            digest=hashlib.sha256(excerpt.encode("utf-8")).hexdigest()
            key=final+"#"+digest
            if key not in seen:
                db.setdefault("entries",[]).append({
                    "id":"web:"+hashlib.sha256(key.encode()).hexdigest()[:24],
                    "category":"research","title":title or final,"summary":excerpt[:500],
                    "content":excerpt,"source_id":source["id"],"source_url":final,"source":final,
                    "publisher":source["id"],"retrieved_at":datetime.now(timezone.utc).isoformat(),
                    "language":"und","license_status":source.get("license_status","unknown; verify before reuse"),
                    "tags":source.get("topics",[]),"subject":source.get("topics",[]),"content_hash":digest,"classification":"research","confidence":0.55,
                    "evidence_type":"crawler_excerpt","review_status":"quarantine",
                    "content_sha256":digest,"depth":depth
                })
                seen.add(key); added+=1
        if depth<int(cfg["max_depth"]):
            for link in links:
                if allowed(link,host) and link not in visited: queue.append((link,depth+1,source))
    db["generated_at"]=datetime.now(timezone.utc).isoformat()
    db.setdefault("statistics",{})["entry_count"]=len(db.get("entries",[]))
    db["statistics"]["crawler_imported_count"]=sum(1 for e in db["entries"] if e.get("evidence_type")=="crawler_excerpt")
    db["statistics"]["last_crawl"]={"scanned":scanned,"added":added,"max_depth":cfg["max_depth"]}
    tmp=DATABASE.with_suffix(".json.tmp"); tmp.write_text(json.dumps(db,ensure_ascii=False,indent=2)+"\n",encoding="utf-8"); tmp.replace(DATABASE)
    print(json.dumps({"status":"completed","scanned":scanned,"added_to_quarantine":added,"database":str(DATABASE)}))
if __name__=="__main__": main()
