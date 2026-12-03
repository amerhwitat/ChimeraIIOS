/* Network Applications panel: every network-facing surface found in the repos,
 * grouped into categories, searchable and launchable from icons on the desktop.
 */
(function () {
  "use strict";
  const A = window.Aurora;
  const { el, row } = A;

  const CATEGORY_META = {
    all: { label: "All", glyph: "🌐" },
    connectivity: { label: "Connectivity", glyph: "🔌" },
    monitoring: { label: "Monitoring", glyph: "📈" },
    transfer: { label: "Transfer", glyph: "⇅" },
    remote: { label: "Remote access", glyph: "🖥" },
    security: { label: "Security", glyph: "🛡" },
    p2p: { label: "Peer-to-peer", glyph: "🕸" },
    cloud: { label: "Cloud fabric", glyph: "☁" },
    communication: { label: "Communication", glyph: "🎙" },
    emulation: { label: "Emulation & media", glyph: "🕹" },
    other: { label: "Other", glyph: "▤" }
  };

  const state = { entries: [], category: "all", query: "", loaded: false };

  const FALLBACK = [
    { id: "network-hub", name: "Network Hub", category: "connectivity", glyph: "🌐", description: "Network control surface from the Chimera II web UI." },
    { id: "network-monitor", name: "Network Monitor", category: "monitoring", glyph: "📈", description: "Interface and traffic monitor." },
    { id: "network-fabric", name: "Network Fabric", category: "cloud", glyph: "☁", description: "Cloud fabric client and route manager." },
    { id: "p2p", name: "P2P Services", category: "p2p", glyph: "🕸", description: "Peer-to-peer discovery and transfer." },
    { id: "voiceconnect", name: "VoiceConnect", category: "communication", glyph: "🎙", description: "Voice, video and messaging client." }
  ];

  async function ensureCatalog() {
    if (state.loaded) return state.entries;
    for (const url of ["data/network-apps.json", "../data/network-apps.json"]) {
      try {
        const response = await fetch(url);
        if (!response.ok) continue;
        const data = await response.json();
        state.entries = Array.isArray(data.apps) ? data.apps : [];
        state.loaded = true;
        return state.entries;
      } catch (err) { /* next */ }
    }
    state.entries = FALLBACK;
    state.loaded = true;
    return state.entries;
  }

  function categoriesOf(entries) {
    const seen = new Set(entries.map((entry) => entry.category || "other"));
    return ["all"].concat(Array.from(seen).sort());
  }

  function card(entry) {
    const button = el("button", "card");
    button.type = "button";
    const glyph = el("span", "glyph", entry.glyph || (CATEGORY_META[entry.category] || {}).glyph || "▤");
    glyph.style.setProperty("--tile-a", entry.tile ? entry.tile[0] : "#2f7cf6");
    glyph.style.setProperty("--tile-b", entry.tile ? entry.tile[1] : "#134a9e");
    const text = el("span");
    text.append(
      el("div", "name", entry.name),
      el("div", "meta", (CATEGORY_META[entry.category] || CATEGORY_META.other).label + (entry.path ? " · " + entry.path : ""))
    );
    button.append(glyph, text);
    button.addEventListener("click", () => details(entry));
    button.addEventListener("contextmenu", (event) => {
      event.preventDefault();
      A.openApp("network", { panel: entry.category, title: entry.name });
    });
    return button;
  }

  function details(entry) {
    const content = [
      row("Application", entry.name),
      row("Category", (CATEGORY_META[entry.category] || CATEGORY_META.other).label),
      row("Source path", entry.path || "bundled panel"),
      row("Description", entry.description || "Network application discovered in the repository."),
      row("Entry point", entry.entry || entry.path || "panel"),
      row("Package", entry.repo || "ChimeraIIOS")
    ];
    if (entry.url) content.push(row("URL", entry.url));
    if (entry.requires) content.push(row("Requires", entry.requires));
    const open = el("button", "btn primary", "Open");
    open.addEventListener("click", () => {
      box.remove();
      A.toast(entry.name + " — launched from the bundled catalogue");
    });
    const copy = el("button", "btn", "Copy path");
    copy.addEventListener("click", () => {
      const value = entry.entry || entry.path || entry.name;
      if (navigator.clipboard) navigator.clipboard.writeText(value).then(() => A.toast("Copied: " + value));
      else A.toast(value);
    });
    const close = el("button", "btn ghost", "Close");
    const box = A.dialog(entry.name, content, [copy, open, close]);
    close.addEventListener("click", () => box.remove());
  }

  function render(body, ctx) {
    ensureCatalog().then((entries) => {
      const wrap = el("div", "na");
      const toolbar = el("div", "toolbar");
      const search = document.createElement("input");
      search.type = "search";
      search.placeholder = "Search network applications…";
      search.value = state.query;
      const select = document.createElement("select");
      categoriesOf(entries).forEach((category) => {
        const option = document.createElement("option");
        option.value = category;
        option.textContent = (CATEGORY_META[category] || { label: category }).label;
        select.appendChild(option);
      });
      select.value = state.category;
      const count = el("span", "badge", entries.length + " entries");
      toolbar.append(search, select, count);

      const grid = el("div", "grid");
      const status = el("div", "status");
      const paint = () => {
        const query = state.query.trim().toLowerCase();
        const rows = entries.filter((entry) =>
          (state.category === "all" || entry.category === state.category) &&
          (!query || [entry.name, entry.category, entry.description, entry.path].join(" ").toLowerCase().includes(query)));
        grid.replaceChildren();
        rows.forEach((entry) => grid.appendChild(card(entry)));
        if (!rows.length) grid.appendChild(el("div", "status", "No network applications match this filter."));
        status.textContent = rows.length + " of " + entries.length + " network applications · catalogue generated from the repository tree";
      };
      search.addEventListener("input", () => { state.query = search.value; paint(); });
      select.addEventListener("change", () => { state.category = select.value; paint(); });
      paint();

      wrap.append(toolbar, grid, status);
      body.replaceChildren(wrap);
    });
    if (ctx && ctx.opts && ctx.opts.panel) state.category = ctx.opts.panel;
  }

  A.registerApp({ id: "network", name: "Network Applications", glyph: "🌐", render });


  // ------------------------------------------------------------------ Trusted node fabric
  A.registerApp({
    id: "nodes",
    name: "Trusted Node Fabric",
    glyph: "🕸",
    render(body) {
      const wrap = el("div", "na");
      const intro = el("div", "status", "Connect only to nodes you explicitly add and approve. Model exchange is separately opt-in. The map shows registered peer relationships, not geographic tracking.");
      const toolbar = el("div", "toolbar");
      const refresh = el("button", "btn", "Refresh nodes");
      const status = el("span", "badge", "Native service not checked");
      toolbar.append(refresh, status);
      const map = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      map.setAttribute("viewBox", "0 0 720 260");
      map.setAttribute("role", "img");
      map.setAttribute("aria-label", "Local node and peer connection map");
      map.style.width = "100%";
      map.style.minHeight = "180px";
      map.style.borderRadius = "14px";
      map.style.background = "rgba(30,45,70,.16)";
      const list = el("div", "grid");
      const form = el("form", "toolbar");
      const fields = {};
      [["node_id","Node ID"],["name","Display name"],["endpoint","HTTPS endpoint"],["fingerprint","TLS SHA-256 fingerprint"]].forEach(([id,placeholder]) => {
        const input = document.createElement("input");
        input.placeholder = placeholder; input.name = id; input.required = true;
        input.setAttribute("aria-label",placeholder); input.style.minWidth = "150px";
        fields[id] = input; form.append(input);
      });
      const scope = document.createElement("select");
      [["local","Local network"],["internet","Internet"]].forEach(([v,t]) => { const o=document.createElement("option");o.value=v;o.textContent=t;scope.append(o); });
      fields.scope=scope; form.append(scope);
      const add = el("button","btn primary","Add discovered node");
      add.type="submit"; form.append(add);
      const localKey = "aurora.nodeFabric.preview.v1";
      const localNodeId = "local-preview";
      let nodes = [];
      const loadLocal = () => { try { const v=JSON.parse(localStorage.getItem(localKey)||"[]"); return Array.isArray(v)?v:[]; } catch (_) { return []; } };
      const saveLocal = () => { try { localStorage.setItem(localKey,JSON.stringify(nodes)); } catch (_) {} };
      const api = async (path, method, payload) => {
        const base = window.CHIMERA_NODE_FABRIC_API || "/api/node-fabric/v1";
        const response = await fetch(base+path,{method,headers:{"Content-Type":"application/json"},body:payload?JSON.stringify(payload):undefined,credentials:"include"});
        if(!response.ok) throw new Error("native node service HTTP "+response.status);
        return response.status===204?{}:response.json();
      };
      const svgEl=(name,attrs)=>{const n=document.createElementNS("http://www.w3.org/2000/svg",name);Object.entries(attrs).forEach(([k,v])=>n.setAttribute(k,String(v)));return n;};
      const paintMap=()=>{
        map.replaceChildren();
        map.append(svgEl("circle",{cx:360,cy:128,r:35,fill:"#1b75d0",stroke:"#ffffff", "stroke-width":3}));
        const center=svgEl("text",{x:360,y:132,"text-anchor":"middle",fill:"#fff","font-size":12});center.textContent="THIS NODE";map.append(center);
        const radius=nodes.length>6?104:90;
        nodes.forEach((n,i)=>{
          const angle=(Math.PI*2*i/Math.max(1,nodes.length))-Math.PI/2;
          const x=360+Math.cos(angle)*radius*2.35, y=128+Math.sin(angle)*radius;
          const connected=n.connection_state==="connected";
          map.append(svgEl("line",{x1:360,y1:128,x2:x,y2:y,stroke:connected?"#22c58b":"#8392a5","stroke-width":connected?3:1.5,"stroke-dasharray":connected?"0":"5 5"}));
          map.append(svgEl("circle",{cx:x,cy:y,r:23,fill:connected?"#16885f":n.trust_state==="approved"?"#bd8a2e":"#667085",stroke:"#fff","stroke-width":2}));
          const t=svgEl("text",{x,y:y+4,"text-anchor":"middle",fill:"#fff","font-size":10});t.textContent=String(i+1);map.append(t);
          const label=svgEl("text",{x,y:y+39,"text-anchor":"middle",fill:"currentColor","font-size":11});label.textContent=(n.name||n.node_id).slice(0,18);map.append(label);
        });
        if(!nodes.length){const t=svgEl("text",{x:360,y:224,"text-anchor":"middle",fill:"currentColor","font-size":12});t.textContent="No peers added";map.append(t);}
      };
      const renderNodes=()=>{
        list.replaceChildren();
        nodes.forEach((n)=>{
          const card=el("div","card");
          const title=el("div","name",(n.name||n.node_id)+" · "+n.node_id);
          const meta=el("div","meta",(n.scope||"unknown")+" · "+(n.trust_state||"discovered")+" · "+(n.connection_state||"disconnected"));
          const consent=document.createElement("label");
          const check=document.createElement("input");check.type="checkbox";check.checked=!!n.model_exchange_consent;
          check.addEventListener("change",async()=>{try{await api("/nodes/"+encodeURIComponent(n.node_id)+"/consent","POST",{allow_model_exchange:check.checked});n.model_exchange_consent=check.checked;status.textContent="Consent saved by native service";}catch(e){check.checked=!!n.model_exchange_consent;status.textContent="Native service unavailable — no consent change applied";}});
          consent.append(check,document.createTextNode(" Allow model-information exchange"));
          const actions=el("div","toolbar");
          const approve=el("button","btn","Approve");
          approve.addEventListener("click",async()=>{try{await api("/nodes/"+encodeURIComponent(n.node_id)+"/approve","POST",{});n.trust_state="approved";status.textContent="Peer approved";renderNodes();paintMap();}catch(e){status.textContent="Native service unavailable — approval not applied";}});
          const connect=el("button","btn primary","Connect");
          connect.disabled=n.connection_state==="connected"||n.trust_state!=="approved";
          connect.addEventListener("click",async()=>{try{const result=await api("/nodes/"+encodeURIComponent(n.node_id)+"/connect","POST",{});if(result.connection_state!=="connected")throw new Error("no confirmed handshake");n.connection_state="connected";status.textContent="Mutual TLS handshake confirmed";renderNodes();paintMap();}catch(e){status.textContent="Connection not established: "+e.message;}});
          const disconnect=el("button","btn","Disconnect");
          disconnect.disabled=n.connection_state!=="connected";
          disconnect.addEventListener("click",async()=>{try{await api("/nodes/"+encodeURIComponent(n.node_id)+"/disconnect","POST",{});n.connection_state="disconnected";status.textContent="Peer disconnected";renderNodes();paintMap();}catch(e){status.textContent="Native service unavailable — disconnect not confirmed";}});
          actions.append(approve,connect,disconnect);
          card.append(title,meta,consent,actions);list.append(card);
        });
      };
      const refreshNodes=async()=>{
        try{
          const data=await api("/nodes","GET");
          nodes=Array.isArray(data.nodes)?data.nodes:[];
          status.textContent="Live native node service · "+nodes.length+" peers";
        }catch(_){
          nodes=loadLocal();
          status.textContent="Browser preview only · native node service unavailable";
        }
        renderNodes();paintMap();
      };
      form.addEventListener("submit",async(event)=>{
        event.preventDefault();
        const payload={node_id:fields.node_id.value.trim(),name:fields.name.value.trim(),endpoint:fields.endpoint.value.trim(),certificate_sha256:fields.fingerprint.value.trim().replaceAll(":","").toLowerCase(),scope:fields.scope.value};
        if(!/^https:\/\//i.test(payload.endpoint)||!/^[a-f0-9]{64}$/.test(payload.certificate_sha256)){status.textContent="Use an HTTPS endpoint and a 64-character SHA-256 certificate pin";return;}
        try{await api("/nodes","POST",payload);status.textContent="Node added to native registry as discovered";await refreshNodes();}
        catch(_){if(nodes.some(n=>n.node_id===payload.node_id)){status.textContent="Node ID already exists";return;}nodes.push({...payload,trust_state:"discovered",connection_state:"disconnected",model_exchange_consent:false});saveLocal();status.textContent="Saved to browser preview only; not a real peer connection";renderNodes();paintMap();}
        form.reset();
      });
      refresh.addEventListener("click",refreshNodes);
      wrap.append(intro,toolbar,map,el("h3","","Registered nodes"),list,el("h3","","Add a peer"),form);
      body.replaceChildren(wrap);
      refreshNodes();
    }
  });

  // Register the panel set and mirror every panel as a desktop icon.
  const PANELS = ["connectivity", "monitoring", "transfer", "remote", "security", "p2p", "cloud", "communication"];
  PANELS.forEach((id) => A.registerPanel({ id, name: (CATEGORY_META[id] || { label: id }).label, glyph: (CATEGORY_META[id] || {}).glyph || "▤", category: id }));

  document.addEventListener("aurora:ready", () => {
    const icons = A.desktopIcons();
    if (!icons.some((item) => item.id === "node-fabric")) icons.push({ id:"node-fabric", name:"Trusted Node Fabric", glyph:"🕸", tile:["#29b6a6","#075e58"], app:"nodes", order:39 });
    const wanted = PANELS.map((id, index) => ({
      id: "panel-" + id,
      name: "Network · " + (CATEGORY_META[id] || { label: id }).label,
      glyph: (CATEGORY_META[id] || {}).glyph || "▤",
      tile: ["#54b6ff", "#0b5aa8"],
      app: "network",
      panel: id,
      order: 40 + index
    }));
    let changed = false;
    wanted.forEach((icon) => {
      if (!icons.some((item) => item.id === icon.id)) { icons.push(icon); changed = true; }
    });
    if (changed) A.setDesktopIcons(icons);
  });
})();
