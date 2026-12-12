/* VoiceConnect transport — explicit, consent-gated WebRTC with a standards-based
 * signalling socket. Nothing here connects on its own: a signalling endpoint and
 * ICE servers must be provisioned by the operator, and the user must press
 * Connect. "connected" is reported only after RTCPeerConnection itself reaches
 * the connected state; a socket handshake alone is never treated as a call.
 */
(function (global) {
  "use strict";

  const SCHEMA = "CHM-VOICECONNECT-STATE-1";
  const CONFIG_CANDIDATES = [
    "../../../voice/voiceconnect.json",
    "../../voice/voiceconnect.json",
    "../voice/voiceconnect.json",
    "/voice/voiceconnect.json",
    "voice/voiceconnect.json"
  ];
  const SIGNAL_TIMEOUT = 15000;

  class VoiceConnectError extends Error {
    constructor(code, message) {
      super(message);
      this.name = "VoiceConnectError";
      this.code = code;
    }
  }

  function nowIso() {
    return new Date().toISOString();
  }

  function makeId(prefix) {
    if (global.crypto && typeof global.crypto.randomUUID === "function") {
      return prefix + global.crypto.randomUUID();
    }
    const bytes = new Uint8Array(16);
    if (global.crypto && global.crypto.getRandomValues) {
      global.crypto.getRandomValues(bytes);
    } else {
      for (let i = 0; i < bytes.length; i += 1) bytes[i] = Math.floor(Math.random() * 256);
    }
    return prefix + Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
  }

  function readJson(key, fallback) {
    try {
      const raw = global.localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (_) {
      return fallback;
    }
  }

  function writeJson(key, value) {
    try {
      global.localStorage.setItem(key, JSON.stringify(value));
      return true;
    } catch (_) {
      return false;
    }
  }

  function normaliseServer(server) {
    if (!server || typeof server !== "object") return null;
    const urls = typeof server.urls === "string" ? [server.urls] : server.urls;
    if (!Array.isArray(urls) || !urls.length) return null;
    const clean = urls.filter((url) => /^(stun|stuns|turn|turns):/i.test(String(url)));
    if (!clean.length) return null;
    const result = { urls: clean };
    if (server.username) result.username = String(server.username);
    if (server.credential) result.credential = String(server.credential);
    return result;
  }

  function publicServer(server) {
    return { urls: server.urls, has_credentials: Boolean(server.username || server.credential) };
  }

  class Transport extends EventTarget {
    constructor() {
      super();
      this.config = null;
      this.configSource = "none";
      this.identity = null;
      this.state = "idle";
      this.peer = null;
      this.error = null;
      this.nodes = [];
      this.rooms = [];
      this.discoveredPeers = [];
      this.turnCredentials = null;
      this.serviceToken = "";
      this.directoryUrl = "";
      this.log = [];
      this.models = {};
      this.modelConsent = false;
      this.pc = null;
      this.ws = null;
      this.stream = null;
      this.pending = null;
      this.pendingCandidates = [];
      this.remoteAudio = null;
      this.isOfferer = false;
      this.stats = { connectedAt: 0, bytesSent: 0, bytesReceived: 0, lastIceState: "new" };
    }

    emit(type, detail) {
      this.dispatchEvent(new CustomEvent(type, { detail }));
    }

    setState(next, detail) {
      this.state = next;
      this.emit("state", Object.assign({ state: next, peer: this.peer, error: this.error }, detail || {}));
    }

    async init() {
      this.identity = readJson("aurora.voiceconnect.identity.v1", null);
      if (!this.identity || !this.identity.node_id) {
        this.identity = {
          node_id: makeId("vc-"),
          display_name: "Aurora node",
          created_at: nowIso()
        };
        writeJson("aurora.voiceconnect.identity.v1", this.identity);
      }
      const saved = readJson("aurora.voiceconnect.state.v1", null);
      if (saved && saved.schema === SCHEMA) {
        this.log = Array.isArray(saved.log) ? saved.log.slice(0, 100) : [];
        this.models = saved.models && typeof saved.models === "object" ? saved.models : {};
        this.modelConsent = Boolean(saved.modelConsent);
        if (saved.config) this.configOverride = saved.config;
      }
      await this.loadConfig();
      const cachedPeers = readJson("aurora.voiceconnect.peers.v1", null);
      if (cachedPeers && cachedPeers.schema === "VC-PEER-CACHE-1" && Array.isArray(cachedPeers.peers)) {
        this.discoveredPeers = cachedPeers.peers.filter((peer) => peer && Number(peer.expires_at) > Date.now());
      }
      const cachedRooms = readJson("aurora.voiceconnect.rooms.v1", null);
      if (cachedRooms && cachedRooms.schema === "VC-ROOM-CACHE-1" && Array.isArray(cachedRooms.rooms)) {
        this.rooms = cachedRooms.rooms.filter((room) => room && Number(room.expires_at) > Date.now());
      }
      this.emit("ready", { identity: this.identity, config: this.publicConfig() });
      return this;
    }

    async loadConfig() {
      const override = readJson("aurora.voiceconnect.config.v1", null);
      let loaded = null;
      for (const url of CONFIG_CANDIDATES) {
        try {
          const response = await fetch(url, { cache: "no-store" });
          if (!response.ok) continue;
          loaded = await response.json();
          this.configSource = url;
          break;
        } catch (_) {
          /* try the next candidate */
        }
      }
      if (!loaded) {
        this.configSource = "embedded-defaults";
        loaded = {
          signaling: { url: "", auto_connect: false, requires_explicit_connect: true, handshake_timeout_ms: SIGNAL_TIMEOUT },
          ice: { ice_transport_policy: "all", ice_servers: [], turn_only_profile: { ice_transport_policy: "relay", ice_servers: [] } },
          media: { audio: true, video: false, echo_cancellation: true, noise_suppression: true },
          identity: { storage_key: "aurora.voiceconnect.identity.v1", node_id_prefix: "vc-" },
          persistence: { storage_key: "aurora.voiceconnect.state.v1", format: SCHEMA },
          model_exchange: { requires_consent: true, default_consent: false },
          node_map: { api_base: "https://127.0.0.1:9443/api/node-fabric/v1", requires_approved_trust: true }
        };
      }
      if (override && typeof override === "object") {
        loaded = Object.assign({}, loaded, override, {
          signaling: Object.assign({}, loaded.signaling, override.signaling || {}),
          ice: Object.assign({}, loaded.ice, override.ice || {})
        });
        this.configSource = "local-override";
      }
      const signaling = loaded.signaling || {};
      if (signaling.auto_connect) {
        /* Refuse an unsafe config rather than silently starting a call. */
        signaling.auto_connect = false;
        signaling.warning = "auto_connect was disabled: VoiceConnect never connects without an explicit user action.";
      }
      this.config = loaded;
      return loaded;
    }

    async configure(patch) {
      const next = Object.assign({}, this.config || {}, patch || {});
      this.config = next;
      writeJson("aurora.voiceconnect.config.v1", {
        signaling: next.signaling,
        ice: next.ice
      });
      this.emit("config", this.publicConfig());
      return this.publicConfig();
    }

    publicConfig() {
      const config = this.config || {};
      const signalingUrl = (config.signaling && config.signaling.url) || "";
      const allServers = ((config.ice && config.ice.ice_servers) || []).map(normaliseServer).filter(Boolean);
      const turnServers = ((config.ice && config.ice.turn_only_profile && config.ice.turn_only_profile.ice_servers) || [])
        .map(normaliseServer)
        .filter(Boolean);
      return {
        source: this.configSource,
        signaling_url_configured: Boolean(signalingUrl),
        directory_configured: Boolean(config.directory && config.directory.url),
        signaling_url: signalingUrl,
        auto_connect: Boolean(config.signaling && config.signaling.auto_connect),
        ice_server_count: allServers.length,
        ice_servers: allServers.map(publicServer),
        turn_only_server_count: turnServers.length,
        turn_only_servers: turnServers.map(publicServer),
        stun_configured: allServers.some((server) => server.urls.some((url) => /^stuns?:/i.test(url))),
        turn_configured: allServers.some((server) => server.urls.some((url) => /^turns?:/i.test(url))),
        secure_context: Boolean(global.isSecureContext),
        webrtc_available: typeof global.RTCPeerConnection === "function",
        media_api_available: Boolean(global.navigator && global.navigator.mediaDevices && global.navigator.mediaDevices.getUserMedia),
        model_consent_required: !(config.model_exchange && config.model_exchange.requires_consent === false)
      };
    }

    async refreshNodes() {
      const base = (this.config && this.config.node_map && this.config.node_map.api_base)
        || global.CHIMERA_NODE_FABRIC_API
        || "https://127.0.0.1:9443/api/node-fabric/v1";
      try {
        const response = await fetch(base + "/nodes", { credentials: "include", cache: "no-store" });
        if (!response.ok) throw new VoiceConnectError("node_fabric_http", "node fabric HTTP " + response.status);
        const data = await response.json();
        this.nodes = Array.isArray(data.nodes) ? data.nodes : [];
        this.emit("nodes", { source: "native", nodes: this.nodes, api: base });
        return { source: "native", nodes: this.nodes, api: base };
      } catch (error) {
        this.nodes = [];
        this.emit("nodes", { source: "unavailable", nodes: [], api: base, error: error.message });
        return { source: "unavailable", nodes: [], api: base, error: error.message };
      }
    }

    async _openSocket(url, protocols) {
      if (!this.config.ice || !Array.isArray(this.config.ice.ice_servers) || !this.config.ice.ice_servers.length) {
        throw new VoiceConnectError("ice_not_configured", "No ICE servers are configured. Add your own STUN/TURN entries to voice/voiceconnect.json (ice.ice_servers).");
      }
      if (typeof global.RTCPeerConnection !== "function") {
        throw new VoiceConnectError("webrtc_unavailable", "This image does not expose RTCPeerConnection.");
      }
      return new Promise((resolve, reject) => {
        let socket;
        try {
          socket = protocols && protocols.length ? new WebSocket(url, protocols) : new WebSocket(url);
        } catch (error) {
          reject(new VoiceConnectError("signaling_open_failed", "Signalling socket could not be created: " + error.message));
          return;
        }
        const timer = setTimeout(() => {
          try { socket.close(); } catch (_) {}
          reject(new VoiceConnectError("signaling_timeout", "Signalling handshake timed out after " + SIGNAL_TIMEOUT + " ms."));
        }, SIGNAL_TIMEOUT);
        socket.addEventListener("open", () => { clearTimeout(timer); resolve(socket); });
        socket.addEventListener("error", () => {
          clearTimeout(timer);
          reject(new VoiceConnectError("signaling_unreachable", "Signalling endpoint is unreachable: " + url));
        });
        socket.addEventListener("close", () => {
          clearTimeout(timer);
          if (this.state === "connecting") reject(new VoiceConnectError("signaling_closed", "Signalling socket closed before the call was established."));
        });
      });
    }

    _iceConfig(turnOnly) {
      const ice = this.config.ice || {};
      const dynamic = this.turnCredentials && this.turnCredentials.expiresAt > Math.floor(Date.now() / 1000)
        ? this.turnCredentials.iceServers : [];
      if (turnOnly) {
        const profile = ice.turn_only_profile || {};
        const servers = (profile.ice_servers || []).map(normaliseServer).filter(Boolean).concat(dynamic);
        if (!servers.length || !servers.some((server) => server.urls.some((url) => /^turns?:/i.test(url)))) {
          throw new VoiceConnectError("turn_not_configured", "TURN-only qualification needs configured or freshly issued TURN credentials.");
        }
        return { iceServers: servers, iceTransportPolicy: "relay" };
      }
      const servers = (ice.ice_servers || []).map(normaliseServer).filter(Boolean).concat(dynamic);
      if (!servers.length) {
        throw new VoiceConnectError("ice_not_configured", "No ICE servers are configured. Add STUN and/or TURN servers or fetch short-lived TURN credentials.");
      }
      return { iceServers: servers, iceTransportPolicy: ice.ice_transport_policy === "relay" ? "relay" : "all" };
    }

    async publishRoom(options) {
      const opts = options || {};
      const configured = (this.config && this.config.directory) || {};
      const sourceUrl = String(opts.url || configured.url || "");
      const token = String(opts.bearerToken || "");
      const roomId = String(opts.roomId || "");
      if (!/^[A-Za-z0-9_.-]{1,64}$/.test(roomId))
        throw new VoiceConnectError("room_id_invalid", "Room ID must be 1–64 letters, digits, dots, underscores or hyphens.");
      let endpoint;
      try {
        endpoint = new URL(sourceUrl);
        if (endpoint.protocol !== "https:" || endpoint.username || endpoint.password)
          throw new Error("unsafe URL");
        endpoint.pathname = "/v1/discovery/rooms";
        endpoint.search = "";
        endpoint.hash = "";
      } catch (_) {
        throw new VoiceConnectError("directory_https_required", "Room publishing requires a valid HTTPS directory URL.");
      }
      if (token.length < 32 || token.length > 4096 || /[\\r\\n]/.test(token))
        throw new VoiceConnectError("directory_token_invalid", "A valid bearer token is required.");
      this.serviceToken = token;
      this.directoryUrl = sourceUrl;
      const response = await fetch(endpoint.href, {
        method: "POST",
        redirect: "error",
        cache: "no-store",
        signal: AbortSignal.timeout(8000),
        headers: {
          Authorization: "Bearer " + token,
          Accept: "application/json",
          "Content-Type": "application/json",
          "Cache-Control": "no-store"
        },
        body: JSON.stringify({
          room: roomId,
          clientId: this.identity && this.identity.node_id,
          discoverable: opts.discoverable !== false
        })
      });
      if (!response.ok) throw new VoiceConnectError("directory_publish_http", "Room publish service HTTP " + response.status);
      const result = await response.json();
      this.emit("room-published", { roomId, discoverable: opts.discoverable !== false, expiresAt: result.expiresAt });
      return result;
    }

    async fetchTurnCredentials(options) {
      const opts = options || {};
      const configured = (this.config && this.config.directory) || {};
      const sourceUrl = String(opts.url || configured.url || "");
      const token = String(opts.bearerToken || "");
      let endpoint;
      try {
        endpoint = new URL(sourceUrl);
        if (endpoint.protocol !== "https:" || endpoint.username || endpoint.password)
          throw new Error("unsafe URL");
        endpoint.pathname = "/v1/turn-credentials";
        endpoint.search = "";
        endpoint.hash = "";
      } catch (_) {
        throw new VoiceConnectError("turn_endpoint_invalid", "Configure a valid HTTPS rendezvous URL.");
      }
      if (token.length < 32 || token.length > 4096 || /[\\r\\n]/.test(token))
        throw new VoiceConnectError("turn_token_invalid", "A valid bearer token is required.");
      this.serviceToken = token;
      this.directoryUrl = sourceUrl;
      const response = await fetch(endpoint.href, {
        method: "POST",
        redirect: "error",
        cache: "no-store",
        signal: AbortSignal.timeout(8000),
        headers: {
          Authorization: "Bearer " + token,
          Accept: "application/json",
          "Content-Type": "application/json",
          "Cache-Control": "no-store"
        },
        body: JSON.stringify({ clientId: this.identity && this.identity.node_id })
      });
      if (!response.ok) throw new VoiceConnectError("turn_credentials_http", "TURN credential service HTTP " + response.status);
      const declared = Number(response.headers.get("content-length") || 0);
      if (declared > 65536) throw new VoiceConnectError("turn_credentials_large", "TURN credential response is too large.");
      const document = await response.json();
      const now = Math.floor(Date.now() / 1000);
      if (!Number.isSafeInteger(document.expiresAt) || document.expiresAt <= now ||
          document.expiresAt > now + 3600 || !Array.isArray(document.iceServers) || !document.iceServers.length) {
        throw new VoiceConnectError("turn_credentials_invalid", "TURN credential response is invalid or expired.");
      }
      const servers = document.iceServers.map(normaliseServer).filter(Boolean);
      if (!servers.length || !servers.some((server) => server.urls.some((url) => /^turns?:/i.test(url)))) {
        throw new VoiceConnectError("turn_credentials_invalid", "No TURN relay URL was returned.");
      }
      this.turnCredentials = { iceServers: servers, expiresAt: document.expiresAt };
      this.emit("turn-credentials", { expiresAt: document.expiresAt, serverCount: servers.length });
      return { expiresAt: document.expiresAt, serverCount: servers.length };
    }

    async discoverPeers(options) {
      const opts = options || {};
      const configured = (this.config && this.config.directory) || {};
      const url = String(opts.url || configured.url || "");
      const token = String(opts.bearerToken || "");
      let endpoint;
      try {
        endpoint = new URL(url);
        if (endpoint.protocol !== "https:" || endpoint.username || endpoint.password) throw new Error("unsafe URL");
        endpoint.pathname = "/v1/discovery/peers";
        endpoint.search = "";
        endpoint.hash = "";
      } catch (_) {
        throw new VoiceConnectError("peer_directory_https_required", "Peer discovery requires a valid HTTPS directory URL.");
      }
      if (token.length < 32 || token.length > 4096 || /[\\r\\n]/.test(token))
        throw new VoiceConnectError("directory_token_invalid", "A valid bearer token is required.");
      this.serviceToken = token;
      this.directoryUrl = url;
      const response = await fetch(endpoint.href, {
        method: "GET",
        redirect: "error",
        cache: "no-store",
        signal: AbortSignal.timeout(8000),
        headers: { Authorization: "Bearer " + token, Accept: "application/json", "Cache-Control": "no-store" }
      });
      if (!response.ok) throw new VoiceConnectError("peer_directory_http", "Peer directory HTTP " + response.status);
      const body = await response.text();
      if (new TextEncoder().encode(body).length > 1024 * 1024)
        throw new VoiceConnectError("peer_directory_large", "Peer directory response exceeds 1 MiB.");
      const document = JSON.parse(body);
      if (!document || document.version !== 1 || !Array.isArray(document.peers) || document.peers.length > 10000)
        throw new VoiceConnectError("peer_directory_schema", "Peer directory schema is invalid.");
      this.discoveredPeers = document.peers.map((peer) => {
        if (!peer || !/^[A-Za-z0-9_-]{1,64}$/.test(peer.peerId) ||
            typeof peer.displayName !== "string" || peer.displayName.length > 128 ||
            !Number.isSafeInteger(peer.expiresAt) || peer.expiresAt <= Date.now()) {
          throw new VoiceConnectError("peer_directory_entry", "Peer directory contains an invalid or expired entry.");
        }
        return {
          peer_id: peer.peerId,
          display_name: peer.displayName,
          last_seen_at: peer.lastSeenAt,
          expires_at: peer.expiresAt,
          trust_state: "pending"
        };
      });
      writeJson("aurora.voiceconnect.peers.v1", {
        schema: "VC-PEER-CACHE-1",
        updated_at: Date.now(),
        peers: this.discoveredPeers.map(({ peer_id, display_name, last_seen_at, expires_at, trust_state }) =>
          ({ peer_id, display_name, last_seen_at, expires_at, trust_state }))
      });
      this.emit("internet-peers", { peers: this.discoveredPeers.slice() });
      return this.discoveredPeers.slice();
    }

    async publishPeer(options) {
      const opts = options || {};
      const configured = (this.config && this.config.directory) || {};
      const sourceUrl = String(opts.url || configured.url || "");
      const token = String(opts.bearerToken || "");
      let endpoint;
      try {
        endpoint = new URL(sourceUrl);
        if (endpoint.protocol !== "https:" || endpoint.username || endpoint.password) throw new Error("unsafe URL");
        endpoint.pathname = "/v1/discovery/peers";
        endpoint.search = "";
        endpoint.hash = "";
      } catch (_) {
        throw new VoiceConnectError("peer_publish_https_required", "Peer publication requires a valid HTTPS directory URL.");
      }
      if (token.length < 32 || token.length > 4096 || /[\\r\\n]/.test(token))
        throw new VoiceConnectError("directory_token_invalid", "A valid bearer token is required.");
      this.serviceToken = token;
      this.directoryUrl = sourceUrl;
      const peerId = this.identity.node_id;
      const response = await fetch(endpoint.href, {
        method: "POST",
        redirect: "error",
        cache: "no-store",
        signal: AbortSignal.timeout(8000),
        headers: {
          Authorization: "Bearer " + token, Accept: "application/json",
          "Content-Type": "application/json", "Cache-Control": "no-store"
        },
        body: JSON.stringify({
          peerId, clientId: peerId,
          displayName: this.identity.display_name || this.identity.nickname || peerId,
          discoverable: opts.discoverable !== false
        })
      });
      if (!response.ok) throw new VoiceConnectError("peer_publish_http", "Peer publication HTTP " + response.status);
      return response.json();
    }

    async discoverRooms(options) {
      const opts = options || {};
      const configured = (this.config && this.config.directory) || {};
      const url = String(opts.url || configured.url || "");
      const token = String(opts.bearerToken || "");
      let parsed;
      try { parsed = new URL(url); } catch (_) {
        throw new VoiceConnectError("directory_url_invalid", "Configure a valid HTTPS room directory URL.");
      }
      if (parsed.protocol !== "https:" || parsed.username || parsed.password) {
        throw new VoiceConnectError("directory_https_required", "Room directory must use HTTPS without embedded credentials.");
      }
      if (token.length < 32 || token.length > 4096 || /[\\r\\n]/.test(token)) {
        throw new VoiceConnectError("directory_token_invalid", "A valid bearer token is required for room discovery.");
      }
      this.serviceToken = token;
      this.directoryUrl = parsed.href;
      const response = await fetch(parsed.href, {
        method: "GET",
        redirect: "error",
        cache: "no-store",
        signal: AbortSignal.timeout(8000),
        headers: {
          Authorization: "Bearer " + token,
          Accept: "application/json",
          "Cache-Control": "no-store"
        }
      });
      if (!response.ok) throw new VoiceConnectError("directory_http", "Room directory HTTP " + response.status);
      const declared = Number(response.headers.get("content-length") || 0);
      if (declared > 1024 * 1024) throw new VoiceConnectError("directory_too_large", "Room directory response exceeds 1 MiB.");
      const body = await response.text();
      if (new TextEncoder().encode(body).length > 1024 * 1024)
        throw new VoiceConnectError("directory_too_large", "Room directory response exceeds 1 MiB.");
      let document;
      try { document = JSON.parse(body); } catch (_) {
        throw new VoiceConnectError("directory_invalid_json", "Room directory returned invalid JSON.");
      }
      if (!document || document.version !== 1 || !Array.isArray(document.rooms) || document.rooms.length > 4096)
        throw new VoiceConnectError("directory_schema_invalid", "Room directory schema is not supported.");
      const now = Date.now();
      const rooms = document.rooms.map((room) => {
        if (!room || typeof room.room !== "string" || !/^[A-Za-z0-9_.-]{1,64}$/.test(room.room) ||
            !Number.isSafeInteger(room.updatedAt) || room.updatedAt <= 0 ||
            !Number.isInteger(room.peerCount) || room.peerCount < 0 || room.peerCount > 65535) {
          throw new VoiceConnectError("directory_entry_invalid", "Room directory contains an invalid room entry.");
        }
        return {
          room_id: room.room,
          peer_count: Math.min(64, room.peerCount),
          updated_at: room.updatedAt,
          last_seen_at: now,
          expires_at: now + 300000
        };
      });
      this.rooms = rooms;
      writeJson("aurora.voiceconnect.rooms.v1", {
        schema: "VC-ROOM-CACHE-1",
        updated_at: now,
        rooms
      });
      this.emit("rooms", { rooms: this.rooms.slice(), source: "authenticated-directory" });
      return this.rooms.slice();
    }

    async _fetchSignalingTicket() {
      if (!this.serviceToken || !this.directoryUrl)
        throw new VoiceConnectError("signaling_ticket_missing", "Authenticate once in the room directory panel before connecting.");
      const endpoint = new URL(this.directoryUrl);
      endpoint.pathname = "/v1/signaling-ticket";
      endpoint.search = "";
      endpoint.hash = "";
      const signalingUrl = new URL(this.config.signaling && this.config.signaling.url || "");
      if (signalingUrl.hostname !== endpoint.hostname || signalingUrl.port !== endpoint.port)
        throw new VoiceConnectError("signaling_endpoint_mismatch", "Signaling and discovery endpoints must share the same host and port for ticket validation.");
      const response = await fetch(endpoint.href, {
        method: "POST",
        redirect: "error",
        cache: "no-store",
        signal: AbortSignal.timeout(8000),
        headers: {
          Authorization: "Bearer " + this.serviceToken,
          Accept: "application/json",
          "Content-Type": "application/json",
          "Cache-Control": "no-store"
        },
        body: JSON.stringify({ clientId: this.identity.node_id })
      });
      if (!response.ok) throw new VoiceConnectError("signaling_ticket_http", "Signaling ticket service HTTP " + response.status);
      const result = await response.json();
      if (typeof result.ticket !== "string" || !/^[A-Za-z0-9_-]{32,64}$/.test(result.ticket) ||
          !Number.isSafeInteger(result.expiresAt) || result.expiresAt <= Date.now() ||
          result.expiresAt > Date.now() + 60000) {
        throw new VoiceConnectError("signaling_ticket_invalid", "Signaling ticket response is invalid or expired.");
      }
      return result.ticket;
    }

    async connect(node, options) {
      const opts = options || {};
      if (this.state === "connecting" || this.state === "connected") {
        throw new VoiceConnectError("already_connected", "Disconnect the current call before starting another.");
      }
      const url = this.config && this.config.signaling && this.config.signaling.url;
      if (!url) {
        throw new VoiceConnectError("signaling_not_configured", "No signalling endpoint is provisioned. Set signaling.url in voice/voiceconnect.json (or the local override) before connecting.");
      }
      if (!/^wss?:\/\//i.test(url)) {
        throw new VoiceConnectError("signaling_insecure", "The signalling URL must start with wss:// (or ws:// on an isolated test bench).");
      }
      const target = node && node.node_id;
      if (!target) throw new VoiceConnectError("target_missing", "Choose a system node before connecting.");
      if (this.config.node_map && this.config.node_map.requires_approved_trust && node.trust_state !== "approved") {
        throw new VoiceConnectError("target_untrusted", "The node has not been approved in the Trusted Node Fabric panel.");
      }
      if (!global.navigator.mediaDevices || !global.navigator.mediaDevices.getUserMedia) {
        throw new VoiceConnectError("media_unavailable", "No microphone API is available in this image.");
      }

      let ice;
      try {
        ice = this._iceConfig(Boolean(opts.turnOnly));
      } catch (error) {
        this.error = error;
        this.peer = null;
        this.setState("idle", { error: error.message });
        throw error;
      }
      this.error = null;
      this.peer = node;
      // Both endpoints may press Connect. Derive a stable offerer from the
      // node IDs so the peers do not create simultaneous competing offers.
      this.isOfferer = String(this.identity.node_id) < String(target);
      this.setState("connecting");
      let pc = null;
      let ws = null;
      try {
        this.stream = await global.navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: this.config.media.echo_cancellation !== false,
            noiseSuppression: this.config.media.noise_suppression !== false
          },
          video: false
        });
      } catch (error) {
        this.error = new VoiceConnectError("media_denied", "Microphone permission was not granted: " + error.message);
        this.peer = null;
        this.setState("idle", { error: this.error.message });
        throw this.error;
      }

      try {
        pc = new RTCPeerConnection(ice);
        this.pc = pc;
        this.pendingCandidates = [];
        pc.addEventListener("track", (event) => {
          const incoming = event.streams && event.streams[0]
            ? event.streams[0]
            : new MediaStream([event.track]);
          if (!this.remoteAudio) {
            this.remoteAudio = global.document.createElement("audio");
            this.remoteAudio.autoplay = true;
            this.remoteAudio.playsInline = true;
            this.remoteAudio.setAttribute("aria-label", "VoiceConnect remote audio");
            this.remoteAudio.style.display = "none";
            (global.document.body || global.document.documentElement).appendChild(this.remoteAudio);
          }
          this.remoteAudio.srcObject = incoming;
          const playback = this.remoteAudio.play();
          if (playback && typeof playback.catch === "function") {
            playback.catch((error) => this.emit("error", {
              code: "remote_audio_playback",
              message: "Remote audio arrived but playback was blocked: " + error.message
            }));
          }
          this.emit("remote-track", { kind: event.track.kind, stream: incoming });
        });
        this.stream.getTracks().forEach((track) => pc.addTrack(track, this.stream));
        pc.addEventListener("icecandidate", (event) => {
          if (event.candidate && ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ v: 1, type: "ice", candidate: event.candidate }));
          }
        });
        pc.addEventListener("iceconnectionstatechange", () => {
          this.stats.lastIceState = pc.iceConnectionState;
          this.emit("ice", { state: pc.iceConnectionState });
        });
        pc.addEventListener("connectionstatechange", () => {
          if (pc.connectionState === "connected") {
            this.stats.connectedAt = Date.now();
            this.state = "connected";
            this.setState("connected", { transport: "webrtc", ice_policy: ice.iceTransportPolicy });
          } else if (pc.connectionState === "failed" || pc.connectionState === "closed") {
            this.error = new VoiceConnectError("peer_failed", "Peer connection state: " + pc.connectionState);
            this.setState("failed", { error: this.error.message });
          }
        });

        const ticket = await this._fetchSignalingTicket();
        const protocols = ((this.config.signaling && this.config.signaling.protocols) || ["chm-vc-signal-1"]).slice();
        if (!protocols.includes("chm-vc-signal-1")) protocols.unshift("chm-vc-signal-1");
        protocols.push("vc-ticket." + ticket);
        ws = await this._openSocket(url, protocols);
        this.ws = ws;
        const connected = new Promise((resolve, reject) => {
          const onState = () => {
            if (pc.connectionState === "connected") {
              clearTimeout(timer);
              this.removeEventListener("state", onState);
              resolve(true);
            }
            if (pc.connectionState === "failed" || pc.connectionState === "closed") {
              clearTimeout(timer);
              this.removeEventListener("state", onState);
              reject(new VoiceConnectError("peer_failed", "Peer connection failed."));
            }
          };
          const timer = setTimeout(() => {
            this.removeEventListener("state", onState);
            reject(new VoiceConnectError("call_timeout", "The peer did not reach a connected state within " + SIGNAL_TIMEOUT + " ms."));
          }, SIGNAL_TIMEOUT);
          this.addEventListener("state", onState);
        });

        ws.addEventListener("message", (event) => this._onSignal(event, pc, target).catch((error) => {
          this.error = error;
          this.emit("error", { code: error.code || "signal_error", message: error.message });
        }));
        ws.addEventListener("close", () => {
          if (this.state === "connected") {
            this.error = new VoiceConnectError("signaling_closed", "Signalling socket closed; the media path may still be active until disconnected.");
            this.emit("error", { code: this.error.code, message: this.error.message });
          }
        });

        ws.send(JSON.stringify({
          v: 1,
          type: "hello",
          schema: "chm-vc-signal-1",
          from: this.identity.node_id,
          display_name: this.identity.display_name,
          target,
          capabilities: ["audio", "chat", "smart-model"],
          model_consent: this.modelConsent
        }));

        // This client is the explicit offerer. Without createOffer/setLocalDescription
        // neither peer can establish a media path, even though the signalling socket
        // and ICE gathering appear healthy.
        if (this.isOfferer) await this._sendOffer(pc);
        await connected;
        this.addLog({ kind: "outgoing", peer: target, name: node.name || target, at: nowIso(), ice_policy: ice.iceTransportPolicy });
        return { state: this.state, peer: target, ice_policy: ice.iceTransportPolicy };
      } catch (error) {
        this.error = error instanceof VoiceConnectError ? error : new VoiceConnectError("connect_failed", error.message);
        this._cleanup();
        this.peer = null;
        this.setState("idle", { error: this.error.message });
        throw this.error;
      }
    }

    async _onSignal(event, pc, target) {
      let message;
      try {
        message = JSON.parse(event.data);
      } catch (_) {
        return;
      }
      if (!message || message.v !== 1) return;
      if (message.from && message.from !== target) return;
      if (message.type === "answer" && message.sdp) {
        await pc.setRemoteDescription({ type: "answer", sdp: message.sdp });
        await this._flushRemoteCandidates(pc);
        return;
      }
      if (message.type === "offer" && message.sdp) {
        await pc.setRemoteDescription({ type: "offer", sdp: message.sdp });
        await this._flushRemoteCandidates(pc);
        const answer = await pc.createAnswer();
        await pc.setLocalDescription(answer);
        this.ws.send(JSON.stringify({ v: 1, type: "answer", sdp: answer.sdp }));
        return;
      }
      if (message.type === "ice" && message.candidate) {
        if (!pc.remoteDescription) {
          this.pendingCandidates.push(message.candidate);
          return;
        }
        try { await pc.addIceCandidate(message.candidate); } catch (error) {
          this.emit("error", { code: "ice_candidate", message: error.message });
        }
        return;
      }
      if (message.type === "smart-model" && message.model) {
        this.recordModel(message.from || target, message.model);
        return;
      }
      if (message.type === "chat" && typeof message.text === "string") {
        this.addLog({ kind: "message", peer: message.from || target, text: message.text.slice(0, 2000), at: nowIso() });
        this.emit("chat", { peer: message.from || target, text: message.text });
        return;
      }
      if (message.type === "bye") {
        this.error = new VoiceConnectError("peer_closed", "The peer ended the call.");
        this._cleanup();
        this.setState("idle", { error: this.error.message });
      }
    }

    async _flushRemoteCandidates(pc) {
      const queued = this.pendingCandidates.splice(0);
      for (const candidate of queued) {
        try { await pc.addIceCandidate(candidate); } catch (error) {
          this.emit("error", { code: "ice_candidate", message: error.message });
        }
      }
    }

    async _sendOffer(pc) {
      if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
        throw new VoiceConnectError("signaling_not_ready", "Cannot send an SDP offer before signalling is open.");
      }
      const offer = await pc.createOffer({ offerToReceiveAudio: true });
      await pc.setLocalDescription(offer);
      this.ws.send(JSON.stringify({ v: 1, type: "offer", sdp: offer.sdp }));
    }

    async startOffer() {
      if (!this.isOfferer || !this.pc || !this.ws || this.ws.readyState !== WebSocket.OPEN) return;
      await this._sendOffer(this.pc);
    }

    sendChat(text) {
      const clean = String(text || "").trim().slice(0, 2000);
      if (!clean) return false;
      if (this.state !== "connected" || !this.ws || this.ws.readyState !== WebSocket.OPEN) {
        throw new VoiceConnectError("not_connected", "Chat requires an established peer connection.");
      }
      this.ws.send(JSON.stringify({ v: 1, type: "chat", text: clean }));
      this.addLog({ kind: "message", peer: this.peer && this.peer.node_id, text: clean, at: nowIso() });
      return true;
    }

    setModelConsent(value) {
      this.modelConsent = Boolean(value);
      this.save();
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        this.ws.send(JSON.stringify({ v: 1, type: "consent", model_exchange: this.modelConsent }));
      }
      this.emit("consent", { model_exchange: this.modelConsent });
    }

    requestSmartModel() {
      if (this.state !== "connected" || !this.ws || this.ws.readyState !== WebSocket.OPEN) {
        throw new VoiceConnectError("not_connected", "Smart-model exchange requires an established peer connection.");
      }
      if (!this.modelConsent) {
        throw new VoiceConnectError("consent_required", "Grant model-information consent before requesting peer model details.");
      }
      this.ws.send(JSON.stringify({ v: 1, type: "smart-model-request" }));
      return true;
    }

    recordModel(peer, model) {
      const clean = {};
      ["name", "version", "family", "parameters", "capabilities", "policy"].forEach((key) => {
        if (model[key] !== undefined) clean[key] = model[key];
      });
      this.models[peer] = Object.assign({ received_at: nowIso() }, clean);
      this.save();
      this.emit("model", { peer, model: clean });
    }

    addLog(entry) {
      this.log.unshift(entry);
      this.log = this.log.slice(0, 100);
      this.save();
      this.emit("log", entry);
    }

    save() {
      const persisted = {
        schema: SCHEMA,
        saved_at: nowIso(),
        log: this.log,
        models: this.models,
        modelConsent: this.modelConsent
      };
      writeJson("aurora.voiceconnect.state.v1", persisted);
    }

    snapshot() {
      const config = this.publicConfig();
      return {
        schema: SCHEMA,
        exported_at: nowIso(),
        identity: this.identity,
        state: this.state,
        peer: this.peer ? { node_id: this.peer.node_id, name: this.peer.name || null } : null,
        config: {
          source: config.source,
          signaling_url: config.signaling_url,
          auto_connect: config.auto_connect,
          ice_servers: config.ice_servers,
          turn_only_servers: config.turn_only_servers
        },
        modelConsent: this.modelConsent,
        models: this.models,
        log: this.log
      };
    }

    exportJson() {
      return JSON.stringify(this.snapshot(), null, 2);
    }

    importJson(text) {
      const data = JSON.parse(text);
      if (!data || data.schema !== SCHEMA) throw new VoiceConnectError("bad_import", "Expected " + SCHEMA + ".");
      if (data.identity && data.identity.node_id) {
        this.identity = data.identity;
        writeJson("aurora.voiceconnect.identity.v1", this.identity);
      }
      this.log = Array.isArray(data.log) ? data.log.slice(0, 100) : [];
      this.models = data.models && typeof data.models === "object" ? data.models : {};
      this.modelConsent = Boolean(data.modelConsent);
      this.save();
      this.emit("imported", this.snapshot());
      return this.snapshot();
    }

    _cleanup() {
      if (this.ws) {
        try { this.ws.close(); } catch (_) {}
        this.ws = null;
      }
      if (this.pc) {
        try { this.pc.close(); } catch (_) {}
        this.pc = null;
      }
      if (this.stream) {
        this.stream.getTracks().forEach((track) => track.stop());
        this.stream = null;
      }
      if (this.remoteAudio) {
        try { this.remoteAudio.pause(); } catch (_) {}
        this.remoteAudio.srcObject = null;
        if (this.remoteAudio.parentNode) this.remoteAudio.parentNode.removeChild(this.remoteAudio);
        this.remoteAudio = null;
      }
      this.pendingCandidates = [];
      this.isOfferer = false;
      this.pending = null;
    }

    disconnect() {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        try { this.ws.send(JSON.stringify({ v: 1, type: "bye" })); } catch (_) {}
      }
      const peer = this.peer;
      this._cleanup();
      this.peer = null;
      this.error = null;
      this.setState("idle");
      if (peer) this.emit("disconnected", { peer: peer.node_id });
    }
  }

  const transport = new Transport();
  global.VoiceConnectTransport = transport;
  global.VoiceConnectError = VoiceConnectError;
  global.VoiceConnect = {
    version: "3.0",
    transport,
    init: () => transport.init()
  };
})(window);
