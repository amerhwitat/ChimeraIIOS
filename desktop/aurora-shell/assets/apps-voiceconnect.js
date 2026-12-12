/* VoiceConnect — peer-to-peer voice, messaging and smart-model exchange for the
 * Aurora desktop. Transport rules live in voiceconnect-transport.js: no call is
 * placed without an operator-provisioned signalling endpoint, configured ICE
 * servers, an approved system node and an explicit user action.
 */
(function () {
  "use strict";
  const A = window.Aurora;
  const { el, row } = A;
  const T = window.VoiceConnectTransport;

  const SEED_DIRECTORY = [
    { id: "aurora-ops", name: "Aurora Ops", handle: "@aurora.ops" },
    { id: "koronos-team", name: "Koronos Team", handle: "@koronos" },
    { id: "jasper-design", name: "Jasper Design", handle: "@jasper.design" }
  ];

  const state = {
    tab: "calls",
    directory: A.load("voiceconnect.directory", SEED_DIRECTORY),
    selectedNode: null,
    turnOnly: false,
    busy: false,
    meterTimer: null,
    audioContext: null,
    lastError: "",
    context: null,
    body: null
  };

  function initials(name) {
    return String(name || "?").split(/\s+/).map((part) => part[0]).slice(0, 2).join("").toUpperCase();
  }

  function saveDirectory() {
    A.save("voiceconnect.directory", state.directory);
  }

  function currentNodes() {
    return T.nodes || [];
  }

  function selectedNode() {
    const nodes = currentNodes();
    if (!nodes.length) return null;
    return nodes.find((node) => node.node_id === state.selectedNode) || nodes[0];
  }

  function statusLine() {
    const config = T.publicConfig();
    const signaling = config.signaling_url_configured ? "signalling configured" : "signalling not configured";
    const ice = config.ice_server_count + " ICE server" + (config.ice_server_count === 1 ? "" : "s");
    const turn = config.turn_configured ? "TURN available" : "no TURN";
    return "VoiceConnect 3.0 · " + signaling + " · " + ice + " · " + turn + " · no auto-connect";
  }

  function stopMeter() {
    clearInterval(state.meterTimer);
    state.meterTimer = null;
    if (state.audioContext) {
      state.audioContext.close().catch(() => {});
      state.audioContext = null;
    }
  }

  function startMeter(bar, label) {
    stopMeter();
    const stream = T.stream;
    if (!stream) {
      label.textContent = "no local media stream";
      return;
    }
    const context = new (window.AudioContext || window.webkitAudioContext)();
    state.audioContext = context;
    const source = context.createMediaStreamSource(stream);
    const analyser = context.createAnalyser();
    analyser.fftSize = 512;
    source.connect(analyser);
    const data = new Uint8Array(analyser.frequencyBinCount);
    label.textContent = "microphone live · transmitted over the connected peer";
    state.meterTimer = setInterval(() => {
      analyser.getByteTimeDomainData(data);
      let peak = 0;
      for (const sample of data) peak = Math.max(peak, Math.abs(sample - 128) / 128);
      bar.style.width = Math.round(Math.min(1, peak * 2.2) * 100) + "%";
    }, 90);
  }

  function localProbe(bar, label) {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      label.textContent = "microphone API unavailable";
      return;
    }
    navigator.mediaDevices.getUserMedia({ audio: true }).then((stream) => {
      const context = new (window.AudioContext || window.webkitAudioContext)();
      const source = context.createMediaStreamSource(stream);
      const analyser = context.createAnalyser();
      analyser.fftSize = 512;
      source.connect(analyser);
      const data = new Uint8Array(analyser.frequencyBinCount);
      label.textContent = "local microphone test · not transmitted";
      const timer = setInterval(() => {
        analyser.getByteTimeDomainData(data);
        let peak = 0;
        for (const sample of data) peak = Math.max(peak, Math.abs(sample - 128) / 128);
        bar.style.width = Math.round(Math.min(1, peak * 2.2) * 100) + "%";
      }, 90);
      const finish = () => {
        clearInterval(timer);
        stream.getTracks().forEach((track) => track.stop());
        context.close().catch(() => {});
      };
      setTimeout(finish, 12000);
    }).catch((error) => { label.textContent = "microphone permission denied: " + error.message; });
  }

  function nodeMap(nodes) {
    const map = el("div");
    map.setAttribute("role", "img");
    map.setAttribute("aria-label", "Voice node map");
    map.style.cssText = "width:100%;min-height:190px;border-radius:14px;background:rgba(30,45,70,.16)";
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 720 260");
    svg.setAttribute("width", "100%");
    svg.style.height = "190px";
    const make = (name, attrs) => {
      const node = document.createElementNS("http://www.w3.org/2000/svg", name);
      Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, String(value)));
      return node;
    };
    const centerX = 360;
    const centerY = 122;
    svg.append(make("circle", { cx: centerX, cy: centerY, r: 34, fill: "#1b75d0", stroke: "#fff", "stroke-width": 3 }));
    const self = make("text", { x: centerX, y: centerY - 2, "text-anchor": "middle", fill: "#fff", "font-size": 11 });
    self.textContent = "THIS NODE";
    svg.append(self);
    const identity = make("text", { x: centerX, y: centerY + 13, "text-anchor": "middle", fill: "#dbe9ff", "font-size": 8 });
    identity.textContent = (T.identity && T.identity.node_id || "").slice(0, 18);
    svg.append(identity);
    const peers = nodes.length > 8 ? nodes.slice(0, 8) : nodes;
    peers.forEach((node, index) => {
      const angle = (Math.PI * 2 * index / Math.max(1, peers.length)) - Math.PI / 2;
      const x = centerX + Math.cos(angle) * 265;
      const y = centerY + Math.sin(angle) * 98;
      const connected = node.connection_state === "connected";
      const approved = node.trust_state === "approved";
      svg.append(make("line", {
        x1: centerX, y1: centerY, x2: x, y2: y,
        stroke: connected ? "#22c58b" : approved ? "#6ea8ff" : "#8392a5",
        "stroke-width": connected ? 3 : 1.5,
        "stroke-dasharray": connected ? "0" : "5 5"
      }));
      svg.append(make("circle", {
        cx: x, cy: y, r: 22,
        fill: connected ? "#16885f" : approved ? "#2f6fb5" : "#667085",
        stroke: "#fff", "stroke-width": 2
      }));
      const label = make("text", { x, y: y + 4, "text-anchor": "middle", fill: "#fff", "font-size": 10 });
      label.textContent = initials(node.name || node.node_id);
      svg.append(label);
      const name = make("text", { x, y: y + 36, "text-anchor": "middle", fill: "currentColor", "font-size": 10 });
      name.textContent = String(node.name || node.node_id).slice(0, 20);
      svg.append(name);
      const status = make("text", { x, y: y + 48, "text-anchor": "middle", fill: "currentColor", "font-size": 9 });
      status.textContent = connected ? "connected" : approved ? "approved" : "not approved";
      svg.append(status);
    });
    if (!peers.length) {
      const empty = make("text", { x: centerX, y: 220, "text-anchor": "middle", fill: "currentColor", "font-size": 12 });
      empty.textContent = "No system nodes returned by the node fabric";
      svg.append(empty);
    }
    map.appendChild(svg);
    return map;
  }

  function nodeRow(node) {
    const card = el("div", "card");
    card.appendChild(el("div", "name", (node.name || node.node_id) + " · " + node.node_id));
    card.appendChild(el("div", "meta", [node.scope || "unknown scope", node.trust_state || "discovered", node.connection_state || "disconnected"].join(" · ")));
    if (node.endpoint) card.appendChild(el("div", "meta", node.endpoint));
    const consent = document.createElement("label");
    consent.style.cssText = "display:flex;gap:6px;align-items:center;margin-top:6px;font-size:12px";
    const check = document.createElement("input");
    check.type = "checkbox";
    check.checked = Boolean(node.model_exchange_consent);
    check.addEventListener("change", () => {
      node.model_exchange_consent = check.checked;
      T.emit("consent", { node: node.node_id, model_exchange: check.checked });
      A.toast("Model-information consent for " + (node.name || node.node_id) + ": " + (check.checked ? "allowed" : "denied"));
    });
    consent.append(check, document.createTextNode("Allow smart-model information exchange with this node"));
    card.appendChild(consent);
    const actions = el("div", "toolbar");
    const connect = el("button", "btn primary", "Connect");
    connect.disabled = state.busy || node.connection_state === "connected" || node.trust_state !== "approved";
    if (node.trust_state !== "approved") connect.title = "Approve this node in the Trusted Node Fabric panel first.";
    connect.addEventListener("click", () => beginCall(node));
    const disco = el("button", "btn", "Disconnect");
    disco.disabled = node.connection_state !== "connected";
    disco.addEventListener("click", () => {
      T.disconnect();
      A.toast("Disconnected from " + (node.name || node.node_id));
    });
    actions.append(connect, disco);
    card.appendChild(actions);
    return card;
  }

  function beginCall(node) {
    const config = T.publicConfig();
    if (!config.signaling_url_configured) {
      A.toast("Signalling is not configured. Set signaling.url in voice/voiceconnect.json to your own wss:// relay.", 5200);
      state.tab = "diagnostics";
      render(state.body, state.context);
      return;
    }
    if (!config.ice_server_count) {
      A.toast("No ICE servers are configured. Add your own STUN/TURN servers to voice/voiceconnect.json.", 5200);
      state.tab = "diagnostics";
      render(state.body, state.context);
      return;
    }
    const policy = state.turnOnly ? "TURN-only (relay)" : "direct or relay";
    if (!window.confirm("Connect to " + (node.name || node.node_id) + "?\n\nSignalling: " + config.signaling_url + "\nICE policy: " + policy + "\n\nYour microphone will be requested. Nothing is transmitted until the peer connection reports connected.")) return;
    state.busy = true;
    state.lastError = "";
    A.toast("Connecting to " + (node.name || node.node_id) + "…");
    render(state.body, state.context);
    T.connect(node, { turnOnly: state.turnOnly }).then(() => {
      state.busy = false;
      node.connection_state = "connected";
      A.toast("Peer connection established with " + (node.name || node.node_id));
      render(state.body, state.context);
    }).catch((error) => {
      state.busy = false;
      state.lastError = (error.code ? error.code + ": " : "") + error.message;
      A.toast("Not connected — " + error.message, 7000);
      render(state.body, state.context);
    });
  }

  function renderCalls(main) {
    const node = selectedNode();
    const config = T.publicConfig();
    const card = el("div", "callcard");
    const avatar = el("span", "avatar", initials(node ? node.name || node.node_id : "?"));
    avatar.style.width = "54px";
    avatar.style.height = "54px";
    avatar.style.fontSize = "18px";
    if (node) {
      avatar.style.setProperty("--tile-a", "#4ea3ff");
      avatar.style.setProperty("--tile-b", "#1558b0");
    }
    const who = el("div");
    who.append(
      el("div", "who", node ? (node.name || node.node_id) : "No node selected"),
      el("div", "sub", node
        ? [node.endpoint || "no endpoint", node.trust_state || "discovered", T.state].join(" · ")
        : "The node fabric did not return a system node")
    );
    card.append(avatar, who);
    if (node) {
      const badge = el("span", "badge " + (T.state === "connected" ? "on" : "off"), T.state);
      card.appendChild(badge);
    }

    const meter = el("div", "meter");
    const bar = el("i");
    meter.appendChild(bar);
    const meterLabel = el("div", "sub", T.state === "connected" ? "negotiating meter" : "not connected");
    card.append(meter, meterLabel);
    if (T.state === "connected") startMeter(bar, meterLabel);
    else stopMeter();

    const controls = el("div");
    controls.style.cssText = "display:flex;gap:8px;flex-wrap:wrap";
    const call = el("button", "btn " + (T.state === "connected" ? "danger" : "primary"), T.state === "connected" ? "◼ End call" : "☎ Connect");
    call.disabled = state.busy || !node;
    call.addEventListener("click", () => {
      if (T.state === "connected") {
        T.disconnect();
        if (node) node.connection_state = "disconnected";
        stopMeter();
        A.toast("Call ended and media tracks stopped");
        render(state.body, state.context);
      } else {
        beginCall(node);
      }
    });
    const mute = el("button", "btn", T.state === "connected" ? "🎙 Mute" : "🎙 Mute (idle)");
    mute.disabled = T.state !== "connected";
    mute.addEventListener("click", () => {
      if (!T.stream) return;
      const live = T.stream.getAudioTracks().some((track) => track.enabled);
      T.stream.getAudioTracks().forEach((track) => { track.enabled = !live; });
      A.toast(live ? "Microphone muted" : "Microphone unmuted");
    });
    const share = el("button", "btn", "🖥 Share");
    share.addEventListener("click", () => A.toast("Screen sharing is not enabled in this image."));
    controls.append(call, mute, share);
    main.append(card, controls);

    main.appendChild(el("h4", "", "Directory (local, not live presence)"));
    const directory = el("div", "log");
    state.directory.forEach((contact) => {
      const item = el("div", "", contact.name + " · " + contact.handle);
      directory.appendChild(item);
    });
    main.appendChild(directory);

    if (state.lastError) {
      const error = el("div", "status", "Last connection error · " + state.lastError);
      error.style.color = "#ffb4b4";
      main.appendChild(error);
    }
    if (T.log.length) {
      main.appendChild(el("h4", "", "Session log"));
      const log = el("div", "log");
      T.log.slice(0, 8).forEach((entry) => {
        const text = entry.kind === "message"
          ? entry.at + " · " + entry.kind + " · " + entry.text
          : entry.at + " · " + entry.kind + " · " + (entry.name || entry.peer || "peer") + (entry.ice_policy ? " · " + entry.ice_policy : "");
        log.appendChild(el("div", "", text));
      });
      main.appendChild(log);
    }
  }

  function renderNodes(main) {
    const nodes = currentNodes();
    const intro = el("p", "", "The map and list are fed by the same Trusted Node Fabric service as the rest of the desktop. VoiceConnect never invents peers: if the service is unavailable the map stays empty.");
    const toolbar = el("div", "toolbar");
    const refresh = el("button", "btn", "Refresh from node fabric");
    refresh.addEventListener("click", () => {
      refresh.disabled = true;
      T.refreshNodes().then((result) => {
        refresh.disabled = false;
        A.toast(result.source === "native" ? result.nodes.length + " nodes returned" : "Node fabric unavailable: " + result.error, 5200);
        render(state.body, state.context);
      });
    });
    const hint = el("span", "sub", "API: " + ((T.config && T.config.node_map && T.config.node_map.api_base) || "not configured"));
    toolbar.append(refresh, hint);
    main.append(intro, nodeMap(nodes), toolbar);
    if (!nodes.length) {
      main.appendChild(el("div", "status", "No live nodes. Start the system manager / node fabric service, then refresh. No placeholder peers are shown."));
    }
    nodes.forEach((node) => main.appendChild(nodeRow(node)));

    main.appendChild(el("h4", "", "Discoverable internet rooms"));
    main.appendChild(el("p", "sub", "Only rooms explicitly published by their participants appear. The bearer token is used once and is never saved."));
    const directoryBar = el("div", "toolbar");
    const directoryUrl = el("input");
    directoryUrl.type = "url";
    directoryUrl.placeholder = "https://host/v1/discovery/rooms";
    directoryUrl.value = (T.config && T.config.directory && T.config.directory.url) || "";
    directoryUrl.setAttribute("aria-label", "HTTPS room directory URL");
    const roomIdInput = el("input");
    roomIdInput.placeholder = "Room ID to publish";
    roomIdInput.setAttribute("aria-label", "Room ID to publish");
    const directoryToken = el("input");
    directoryToken.type = "password";
    directoryToken.autocomplete = "off";
    directoryToken.placeholder = "Bearer token";
    directoryToken.setAttribute("aria-label", "Room directory bearer token");
    const discoverRooms = el("button", "btn", "Discover rooms");
    discoverRooms.addEventListener("click", () => {
      discoverRooms.disabled = true;
      T.discoverRooms({ url: directoryUrl.value, bearerToken: directoryToken.value })
        .then((rooms) => A.toast(rooms.length + " discoverable rooms received", 4500))
        .catch((error) => A.toast("Room discovery failed: " + error.message, 6000))
        .finally(() => {
          directoryToken.value = "";
          discoverRooms.disabled = false;
          render(state.body, state.context);
        });
    });
    const discoverPeers = el("button", "btn", "Discover internet peers");
    discoverPeers.addEventListener("click", () => {
      discoverPeers.disabled = true;
      T.discoverPeers({ url: directoryUrl.value, bearerToken: directoryToken.value })
        .then((peers) => A.toast(peers.length + " discoverable peers received", 4500))
        .catch((error) => A.toast("Peer discovery failed: " + error.message, 6000))
        .finally(() => {
          directoryToken.value = "";
          discoverPeers.disabled = false;
          render(state.body, state.context);
        });
    });
    const publishPeer = el("button", "btn", "Publish this device");
    publishPeer.addEventListener("click", () => {
      publishPeer.disabled = true;
      T.publishPeer({ url: directoryUrl.value, bearerToken: directoryToken.value, discoverable: true })
        .then((result) => A.toast("This device is discoverable until " + new Date(result.expiresAt).toLocaleTimeString(), 5000))
        .catch((error) => A.toast("Peer publication failed: " + error.message, 6000))
        .finally(() => {
          directoryToken.value = "";
          publishPeer.disabled = false;
          render(state.body, state.context);
        });
    });
    const withdrawPeer = el("button", "btn", "Stop publishing device");
    withdrawPeer.addEventListener("click", () => {
      withdrawPeer.disabled = true;
      T.publishPeer({ url: directoryUrl.value, bearerToken: directoryToken.value, discoverable: false })
        .then(() => A.toast("This device is no longer discoverable", 4500))
        .catch((error) => A.toast("Peer withdrawal failed: " + error.message, 6000))
        .finally(() => {
          directoryToken.value = "";
          withdrawPeer.disabled = false;
          render(state.body, state.context);
        });
    });
    const publishRoom = el("button", "btn", "Publish room");
    publishRoom.addEventListener("click", () => {
      publishRoom.disabled = true;
      const request = { url: directoryUrl.value, bearerToken: directoryToken.value, roomId: roomIdInput.value.trim() };
      T.publishRoom(request).then(async (result) => {
        await T.discoverRooms({ url: request.url, bearerToken: request.bearerToken });
        A.toast("Room published until " + new Date(result.expiresAt).toLocaleTimeString(), 5000);
      }).catch((error) => A.toast("Room publish failed: " + error.message, 6000))
        .finally(() => {
          directoryToken.value = "";
          publishRoom.disabled = false;
          render(state.body, state.context);
        });
    });
    const unpublishRoom = el("button", "btn", "Stop publishing");
    unpublishRoom.addEventListener("click", () => {
      unpublishRoom.disabled = true;
      const request = { url: directoryUrl.value, bearerToken: directoryToken.value, roomId: roomIdInput.value.trim(), discoverable: false };
      T.publishRoom(request).then(() => A.toast("Room is no longer discoverable", 4500))
        .catch((error) => A.toast("Room update failed: " + error.message, 6000))
        .finally(() => {
          directoryToken.value = "";
          unpublishRoom.disabled = false;
          render(state.body, state.context);
        });
    });
    const fetchTurn = el("button", "btn", "Fetch TURN credentials");
    fetchTurn.addEventListener("click", () => {
      fetchTurn.disabled = true;
      T.fetchTurnCredentials({ url: directoryUrl.value, bearerToken: directoryToken.value })
        .then((result) => A.toast("Temporary TURN credentials ready until " + new Date(result.expiresAt * 1000).toLocaleTimeString(), 5000))
        .catch((error) => A.toast("TURN credentials unavailable: " + error.message, 6000))
        .finally(() => {
          directoryToken.value = "";
          fetchTurn.disabled = false;
          render(state.body, state.context);
        });
    });
    directoryBar.append(directoryUrl, roomIdInput, directoryToken, discoverRooms, publishRoom, unpublishRoom, discoverPeers, publishPeer, withdrawPeer, fetchTurn);
    main.appendChild(directoryBar);
    const rooms = (T.rooms || []).filter((room) => room.expires_at > Date.now());
    if (!rooms.length) main.appendChild(el("div", "status", "No discoverable internet rooms cached."));
    rooms.forEach((room) => main.appendChild(el("div", "node-row",
      room.room_id + " · " + room.peer_count + " registered participants")));
    main.appendChild(el("h4", "", "Internet peers (unverified)"));
    const internetPeers = (T.discoveredPeers || []).filter((peer) => peer.expires_at > Date.now());
    if (!internetPeers.length) main.appendChild(el("div", "status", "No discoverable internet peers cached."));
    internetPeers.forEach((peer) => main.appendChild(el("div", "node-row",
      peer.display_name + " · " + peer.peer_id + " · Pending approval; identity not verified")));

  }

  function renderModel(main) {
    main.appendChild(el("h4", "", "Smart-model exchange"));
    main.appendChild(el("p", "", "Consent is required before any model description is requested or shared. Only the agreed fields are exchanged: name, version, family, parameters, capabilities and policy."));
    const consent = document.createElement("label");
    consent.style.cssText = "display:flex;gap:8px;align-items:center;margin:8px 0;font-size:12.5px";
    const check = document.createElement("input");
    check.type = "checkbox";
    check.checked = T.modelConsent;
    check.addEventListener("change", () => {
      T.setModelConsent(check.checked);
      A.toast("Model exchange consent: " + (check.checked ? "granted" : "withdrawn"));
    });
    consent.append(check, document.createTextNode("Allow model-information exchange on this connection"));
    main.appendChild(consent);
    const buttons = el("div", "toolbar");
    const request = el("button", "btn primary", "Request peer smart-model info");
    request.disabled = T.state !== "connected" || !T.modelConsent;
    request.addEventListener("click", () => {
      try {
        T.requestSmartModel();
        A.toast("Model request sent; waiting for the peer");
      } catch (error) {
        A.toast(error.message, 6000);
      }
    });
    const exportState = el("button", "btn", "Export JSON");
    exportState.addEventListener("click", () => {
      const blob = new Blob([T.exportJson()], { type: "application/json" });
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = "voiceconnect-state.json";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1500);
      A.toast("VoiceConnect state exported as JSON");
    });
    const importState = el("button", "btn", "Import JSON");
    importState.addEventListener("click", () => {
      const input = document.createElement("input");
      input.type = "file";
      input.accept = "application/json";
      input.addEventListener("change", () => {
        const file = input.files && input.files[0];
        if (!file) return;
        file.text().then((text) => {
          try {
            T.importJson(text);
            A.toast("VoiceConnect state imported");
            render(state.body, state.context);
          } catch (error) {
            A.toast("Import rejected: " + error.message, 6000);
          }
        });
      });
      input.click();
    });
    buttons.append(request, exportState, importState);
    main.appendChild(buttons);
    const models = Object.entries(T.models || {});
    if (!models.length) {
      main.appendChild(el("div", "status", "No peer model descriptions received. Nothing is fabricated locally."));
    }
    models.forEach(([peer, model]) => {
      const card = el("div", "card");
      card.appendChild(el("div", "name", (model.name || "model") + " · " + peer));
      card.appendChild(el("div", "meta", [model.version, model.family, model.parameters, model.received_at].filter(Boolean).join(" · ")));
      if (model.capabilities) card.appendChild(el("div", "meta", Array.isArray(model.capabilities) ? model.capabilities.join(", ") : String(model.capabilities)));
      main.appendChild(card);
    });
  }

  function renderDiagnostics(main) {
    const config = T.publicConfig();
    const checks = [
      ["Signalling endpoint", config.signaling_url_configured ? config.signaling_url : "not configured"],
      ["Auto-connect", config.auto_connect ? "REFUSED — explicit connect only" : "disabled"],
      ["Config source", config.source],
      ["ICE servers", String(config.ice_server_count)],
      ["STUN configured", config.stun_configured ? "yes" : "no"],
      ["TURN configured", config.turn_configured ? "yes" : "no"],
      ["TURN-only servers", String(config.turn_only_server_count)],
      ["WebRTC", config.webrtc_available ? "available" : "unavailable"],
      ["Secure context", config.secure_context ? "yes" : "no"],
      ["Microphone API", config.media_api_available ? "available" : "unavailable"],
      ["Transport state", T.state],
      ["Peer", T.peer ? T.peer.node_id : "none"],
      ["ICE state", T.stats.lastIceState]
    ];
    checks.forEach(([key, value]) => main.appendChild(row(key, value)));
    if (T.error) {
      const error = el("div", "status", "Last error · " + T.error.message);
      error.style.color = "#ffb4b4";
      main.appendChild(error);
    }
    const turn = document.createElement("label");
    turn.style.cssText = "display:flex;gap:8px;align-items:center;margin:10px 0;font-size:12.5px";
    const check = document.createElement("input");
    check.type = "checkbox";
    check.checked = state.turnOnly;
    check.addEventListener("change", () => { state.turnOnly = check.checked; A.toast("Connect policy: " + (check.checked ? "TURN-only relay" : "direct or relay")); });
    turn.append(check, document.createTextNode("Force TURN-only relay for the next connection (independent TURN qualification)"));
    main.appendChild(turn);
    const buttons = el("div", "toolbar");
    const probe = el("button", "btn", "Local microphone test");
    const probeBar = el("i");
    const probeMeter = el("div", "meter");
    probeMeter.appendChild(probeBar);
    const probeLabel = el("div", "sub", "idle");
    probe.addEventListener("click", () => localProbe(probeBar, probeLabel));
    buttons.appendChild(probe);
    main.append(buttons, probeMeter, probeLabel);
    main.appendChild(el("p", "sub", "A signalling endpoint and your own STUN/TURN servers must be provisioned before any call is possible. This build does not bundle a public relay and does not claim a connection without an RTCPeerConnection connected state."));
  }

  function render(body, ctx) {
    state.body = body;
    state.context = ctx;
    if (!body) return;
    const wrap = el("div", "vc");
    const aside = el("aside");
    const main = el("main");

    aside.appendChild(el("h4", "", "System nodes"));
    const nodes = currentNodes();
    if (!nodes.length) {
      aside.appendChild(el("div", "meta", "No nodes from the fabric"));
    }
    nodes.forEach((node) => {
      const item = el("div", "contact" + (selectedNode() && node.node_id === selectedNode().node_id ? " active" : ""));
      const avatar = el("span", "avatar", initials(node.name || node.node_id));
      avatar.style.setProperty("--tile-a", "#4ea3ff");
      avatar.style.setProperty("--tile-b", "#1558b0");
      item.append(avatar, el("span", "", node.name || node.node_id));
      item.addEventListener("click", () => { state.selectedNode = node.node_id; render(body, ctx); });
      aside.appendChild(item);
    });

    const tabs = el("div", "seg");
    [["calls", "Calls"], ["nodes", "Node map"], ["model", "Smart model"], ["diagnostics", "Diagnostics"]].forEach(([id, label]) => {
      const button = el("button", "btn small", label);
      button.type = "button";
      button.setAttribute("aria-pressed", String(state.tab === id));
      button.addEventListener("click", () => { state.tab = id; render(body, ctx); });
      tabs.appendChild(button);
    });
    main.appendChild(tabs);

    if (state.tab === "calls") renderCalls(main);
    else if (state.tab === "nodes") renderNodes(main);
    else if (state.tab === "model") renderModel(main);
    else renderDiagnostics(main);

    wrap.append(aside, main);
    body.replaceChildren(wrap);
    const status = el("div", "status", statusLine());
    body.appendChild(status);
  }

  let wired = false;
  function wireTransport() {
    if (wired) return;
    wired = true;
    ["state", "nodes", "model", "chat", "error", "config", "consent", "log", "imported", "disconnected"].forEach((event) => {
      T.addEventListener(event, () => {
        if (!state.body) return;
        render(state.body, state.context);
      });
    });
  }

  T.init().then(() => {
    wireTransport();
    return T.refreshNodes();
  }).then(() => {
    if (state.body) render(state.body, state.context);
  });

  A.registerApp({
    id: "voiceconnect",
    name: "VoiceConnect",
    glyph: "🎙",
    render(body, ctx) {
      wireTransport();
      render(body, ctx);
      T.refreshNodes().then(() => render(body, ctx));
      body.closest(".window").addEventListener("aurora:closed", () => stopMeter(), { once: true });
    }
  });

  A.registerPanel({ id: "voiceconnect", name: "VoiceConnect", glyph: "🎙", category: "communication" });
})();
