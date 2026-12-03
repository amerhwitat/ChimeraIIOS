/* VoiceConnect P2P: WebRTC media/data with authenticated optional WebSocket signaling.
 * Manual SDP remains available when no relay is configured. */
(() => {
  "use strict";
  const DEFAULT_ICE_SERVERS = [{ urls: "stun:stun.l.google.com:19302" }];
  function configuredIceServers() {
    const supplied = window.CHIMERA_VOICECONNECT_ICE_SERVERS;
    if (!Array.isArray(supplied)) return DEFAULT_ICE_SERVERS;
    const valid = supplied.filter(server => server && typeof server === "object" &&
      (typeof server.urls === "string" || (Array.isArray(server.urls) && server.urls.length > 0)) &&
      (Array.isArray(server.urls) ? server.urls : [server.urls]).every(url => /^(stun|stuns|turn|turns):/i.test(url)));
    return valid.length ? valid : DEFAULT_ICE_SERVERS;
  }
  function mount(root) {
    if (!root || root.dataset.voiceconnectMounted === "1") return root?._voiceconnectController;
    root.dataset.voiceconnectMounted = "1";
    const el = (tag, cls, value) => { const n = document.createElement(tag); if (cls) n.className = cls; if (value != null) n.textContent = value; return n; };
    const panel = el("section", "voiceconnect-p2p");
    const heading = el("h3", "", "VoiceConnect peer-to-peer");
    const note = el("p", "voiceconnect-p2p-note", "WebRTC encrypts peer media and data. Use a trusted WSS signaling relay for automatic offer/answer exchange, or use manual SDP below. A shared relay token controls room entry but is not a personal identity proof.");
    const status = el("p", "voiceconnect-p2p-status", "Not connected");
    const iceConfig = el("textarea"); iceConfig.rows = 3; iceConfig.placeholder = '[{"urls":"turn:relay.example:3478","username":"...","credential":"..."}]';
    const applyIce = el("button", "btn", "Apply STUN/TURN settings");
    const signalTitle = el("h4", "", "Signaling relay (optional)");
    const signalUrl = el("input"); signalUrl.type = "url"; signalUrl.placeholder = "ws://127.0.0.1:8780 (local) or wss://your-host/voiceconnect"; signalUrl.value = window.CHIMERA_VOICECONNECT_SIGNAL_URL || (window.location.protocol === "http:" && ["localhost", "127.0.0.1", "::1"].includes(window.location.hostname) ? "ws://127.0.0.1:8780" : "");
    const room = el("input"); room.value = "voiceconnect-room"; room.placeholder = "Private room name";
    const nick = el("input"); nick.value = "Koronos peer"; nick.placeholder = "Display name";
    const token = el("input"); token.type = "password"; token.placeholder = "Shared relay token (if configured)"; token.autocomplete = "off";
    const connect = el("button", "btn primary", "Connect to relay");
    const disconnect = el("button", "btn", "Disconnect relay"); disconnect.disabled = true;
    const peers = el("select"); peers.setAttribute("aria-label", "Available peers");
    const callPeer = el("button", "btn primary", "Call selected peer"); callPeer.disabled = true;
    const offer = el("button", "btn", "Create manual offer");
    const local = el("textarea", "voiceconnect-sdp-local");
    local.rows = 5; local.readOnly = true; local.placeholder = "Manual local SDP offer or answer";
    local.setAttribute("aria-label", "Local SDP offer or answer");
    const remote = el("textarea", "voiceconnect-sdp-remote");
    remote.rows = 5; remote.placeholder = "Paste remote SDP JSON when using manual signaling";
    remote.setAttribute("aria-label", "Remote SDP offer or answer");
    const apply = el("button", "btn", "Apply manual peer description");
    const stop = el("button", "btn danger", "End peer session");
    const camera = el("button", "btn", "Enable camera for next call");
    const localVideo = el("video"); localVideo.autoplay = true; localVideo.muted = true; localVideo.playsInline = true; localVideo.controls = true;
    const remoteVideo = el("video"); remoteVideo.autoplay = true; remoteVideo.muted = true; remoteVideo.playsInline = true; remoteVideo.controls = true;
    const audio = el("audio"); audio.autoplay = true; audio.controls = true; audio.playsInline = true;
    const chatLog = el("div", "voiceconnect-chat-log"); chatLog.setAttribute("aria-live", "polite");
    const message = el("input"); message.type = "text"; message.placeholder = "Message connected peer…";
    const send = el("button", "btn", "Send");
    const relayRow = el("div", "voiceconnect-p2p-actions");
    relayRow.append(connect, disconnect);
    const callRow = el("div", "voiceconnect-p2p-actions");
    callRow.append(peers, callPeer);
    const actions = el("div", "voiceconnect-p2p-actions"); actions.append(camera, offer, apply, stop);
    const chat = el("div", "voiceconnect-chat"); chat.append(chatLog, message, send);
    panel.append(heading, note, status, el("label", "", "ICE servers (optional JSON; TURN credentials stay in this page memory)"), iceConfig, applyIce, signalTitle, signalUrl, room, nick, token, relayRow, callRow,
      el("h4", "", "Manual SDP fallback"), actions, el("label", "", "Local camera preview (optional)"), localVideo, el("label", "", "Remote camera"), remoteVideo, el("label", "", "Local SDP (share with peer)"), local,
      el("label", "", "Remote SDP (paste peer response)"), remote, audio,
      el("h4", "", "Encrypted peer data channel"), chat);
    root.replaceChildren(panel);
    let pc = null, stream = null, channel = null, signalSocket = null, peerId = null, videoEnabled = false;
    const peerMap = new Map();
    const say = value => { status.textContent = value; };
    const log = (who, value) => { const line = el("p", "", who + ": " + value); chatLog.append(line); };
    const sendSignal = payload => {
      if (!signalSocket || signalSocket.readyState !== WebSocket.OPEN) throw new Error("signaling relay is not connected");
      signalSocket.send(JSON.stringify(payload));
    };
    const paintPeers = () => {
      const previous = peers.value;
      peers.replaceChildren();
      for (const [id, item] of peerMap) {
        const option = el("option", "", item.nick + " (" + id.slice(0, 8) + ")");
        option.value = id; peers.append(option);
      }
      if (peerMap.has(previous)) peers.value = previous;
      callPeer.disabled = peers.options.length === 0 || !signalSocket || signalSocket.readyState !== WebSocket.OPEN;
    };
    const waitForIce = async () => {
      if (!pc || pc.iceGatheringState === "complete") return true;
      return await new Promise(resolve => {
        const current = pc;
        const done = () => {
          if (current.iceGatheringState === "complete") {
            current.removeEventListener("icegatheringstatechange", done); resolve(true);
          }
        };
        current.addEventListener("icegatheringstatechange", done);
        setTimeout(() => { current.removeEventListener("icegatheringstatechange", done); resolve(current.iceGatheringState === "complete"); }, 20000);
      });
    };
    const attachChannel = candidate => {
      channel = candidate;
      channel.onopen = () => say("Encrypted peer data channel connected; media: " + (pc?.connectionState || "negotiating"));
      channel.onclose = () => say("Peer data channel closed");
      channel.onerror = () => say("Peer data channel error");
      channel.onmessage = event => log("Peer", String(event.data));
    };
    const ensurePeer = async caller => {
      if (pc) return pc;
      pc = new RTCPeerConnection({ iceServers: configuredIceServers() });
      pc.onconnectionstatechange = () => say("Peer connection: " + pc.connectionState);
      pc.oniceconnectionstatechange = () => { if (pc) say("ICE: " + pc.iceConnectionState); };
      pc.onicecandidateerror = event => say("ICE candidate error: " + (event.errorText || event.errorCode || "unknown"));
      pc.ontrack = event => {
        if (event.track.kind === "video") { remoteVideo.srcObject = event.streams[0]; remoteVideo.play().catch(() => {}); }
        else { audio.srcObject = event.streams[0]; audio.play().catch(() => {}); }
      };
      pc.ondatachannel = event => attachChannel(event.channel);
      if (caller) attachChannel(pc.createDataChannel("voiceconnect-chat", { ordered: true }));
      try {
        if (!navigator.mediaDevices?.getUserMedia) throw new Error("microphone API unavailable");
        try {
          stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: videoEnabled });
        } catch (mediaError) {
          if (!videoEnabled) throw mediaError;
          videoEnabled = false;
          camera.textContent = "Enable camera for next call";
          say("Camera unavailable; retrying audio-only: " + mediaError.message);
          stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
        }
        stream.getTracks().forEach(track => pc.addTrack(track, stream));
        if (videoEnabled) { localVideo.srcObject = stream; localVideo.play().catch(() => {}); }
      } catch (error) { say("Chat-only setup: microphone unavailable (" + error.message + ")"); }
      return pc;
    };
    const applyRemoteOffer = async (description, from) => {
      const peer = await ensurePeer(false);
      await peer.setRemoteDescription(description);
      const answer = await peer.createAnswer();
      await peer.setLocalDescription(answer);
      const complete = await waitForIce();
      if (from) sendSignal({ type: "answer", to: from, description: peer.localDescription });
      else local.value = JSON.stringify(peer.localDescription);
      say(complete ? "Answer sent; waiting for encrypted peer connection." : "Answer sent with incomplete ICE gathering; a TURN relay may be required.");
    };
    const handleSignal = async msg => {
      if (msg.type === "peers") {
        peerMap.clear(); (msg.peers || []).forEach(item => { if (item.id && item.id !== peerId) peerMap.set(item.id, item); });
        paintPeers(); say("Joined room " + msg.room + "; peers: " + peerMap.size); return;
      }
      if (msg.type === "presence") { if (msg.id && msg.id !== peerId) peerMap.set(msg.id, msg); paintPeers(); return; }
      if (msg.type === "leave") { peerMap.delete(msg.id); paintPeers(); return; }
      if (msg.type === "error") { say("Signaling error: " + msg.error); return; }
      if (msg.type === "offer") {
        try { await applyRemoteOffer(msg.description, msg.from); }
        catch (error) { say("Incoming call failed: " + error.message); }
        return;
      }
      if (msg.type === "answer") {
        try { if (!pc) throw new Error("no pending outgoing call"); await pc.setRemoteDescription(msg.description); say("Answer applied; checking ICE and peer connection."); }
        catch (error) { say("Could not apply answer: " + error.message); }
      }
    };
    applyIce.addEventListener("click", () => {
      try {
        if (pc) throw new Error("end the current peer session before changing ICE servers");
        const parsed = JSON.parse(iceConfig.value.trim());
        if (!Array.isArray(parsed) || parsed.length === 0) throw new Error("enter a non-empty array of RTCIceServer objects");
        const valid = parsed.filter(server => server && typeof server === "object" &&
          (typeof server.urls === "string" || (Array.isArray(server.urls) && server.urls.length > 0)) &&
          (Array.isArray(server.urls) ? server.urls : [server.urls]).every(url => /^(stun|stuns|turn|turns):/i.test(url)));
        if (valid.length !== parsed.length) throw new Error("each ICE server must use a stun:, stuns:, turn: or turns: URL");
        window.CHIMERA_VOICECONNECT_ICE_SERVERS = valid;
        iceConfig.value = "";
        say("STUN/TURN configuration accepted for the next peer session; entered credentials were cleared from the field.");
      } catch (error) { say("ICE configuration rejected: " + error.message); }
    });
    connect.addEventListener("click", () => {
      try {
        const endpoint = new URL(signalUrl.value.trim());
        const localOnly = ["localhost", "127.0.0.1", "[::1]"].includes(endpoint.hostname);
        if (endpoint.protocol !== "wss:" && !(endpoint.protocol === "ws:" && localOnly)) throw new Error("use WSS for remote signaling; plain WS is allowed only on loopback");
        if (signalSocket) signalSocket.close();
        signalSocket = new WebSocket(endpoint.toString());
        connect.disabled = true; say("Connecting to signaling relay…");
        signalSocket.onopen = () => {
          peerId = (window.crypto && crypto.randomUUID) ? crypto.randomUUID() : "peer-" + Math.random().toString(36).slice(2);
          sendSignal({ type: "join", room: room.value.trim() || "voiceconnect-room",
            peer: { id: peerId, nick: nick.value.trim() || "Koronos peer" }, token: token.value });
          disconnect.disabled = false; say("Connected to relay; joining room…");
        };
        signalSocket.onmessage = event => { try { handleSignal(JSON.parse(event.data)); } catch (error) { say("Signaling message error: " + error.message); } };
        signalSocket.onerror = () => say("Signaling WebSocket error");
        signalSocket.onclose = () => { connect.disabled = false; disconnect.disabled = true; callPeer.disabled = true; peerMap.clear(); paintPeers(); say("Signaling relay disconnected"); };
      } catch (error) { say("Cannot connect: " + error.message); }
    });
    disconnect.addEventListener("click", () => { if (signalSocket) signalSocket.close(); signalSocket = null; peerMap.clear(); paintPeers(); });
    callPeer.addEventListener("click", async () => {
      try {
        const target = peers.value;
        if (!target) throw new Error("select a peer first");
        const peer = await ensurePeer(true);
        const description = await peer.createOffer();
        await peer.setLocalDescription(description);
        const complete = await waitForIce();
        sendSignal({ type: "offer", to: target, description: peer.localDescription });
        say(complete ? "Offer sent; waiting for peer answer." : "Offer sent with incomplete ICE gathering; configure TURN if needed.");
      } catch (error) { say("Could not call peer: " + error.message); }
    });
    camera.addEventListener("click", () => {
      if (pc) { say("End the current peer session before changing camera mode."); return; }
      videoEnabled = !videoEnabled;
      camera.textContent = videoEnabled ? "Camera enabled for next call" : "Enable camera for next call";
      say(videoEnabled ? "Camera will be requested when the next peer session starts." : "Audio-only mode selected.");
    });
    offer.addEventListener("click", async () => {
      try {
        offer.disabled = true;
        const peer = await ensurePeer(true);
        const description = await peer.createOffer();
        await peer.setLocalDescription(description);
        const complete = await waitForIce();
        local.value = JSON.stringify(peer.localDescription);
        say(complete ? "Manual offer ready. Share it with your trusted peer." : "Manual offer ready, but ICE gathering timed out; TURN may be needed.");
      } catch (error) { say("Could not create offer: " + error.message); }
      finally { offer.disabled = false; }
    });
    apply.addEventListener("click", async () => {
      try {
        const description = JSON.parse(remote.value.trim());
        if (!description || !["offer", "answer"].includes(description.type) || typeof description.sdp !== "string") throw new Error("expected an SDP offer/answer JSON object");
        if (description.type === "offer") await applyRemoteOffer(description, null);
        else { if (!pc) throw new Error("create an offer before applying an answer"); await pc.setRemoteDescription(description); say("Answer applied; checking ICE and peer connection."); }
      } catch (error) { say("Could not apply peer description: " + error.message); }
    });
    const sendMessage = () => {
      const value = message.value.trim();
      if (!value) return;
      if (!channel || channel.readyState !== "open") { say("Peer data channel is not connected yet."); return; }
      channel.send(value); log("You", value); message.value = "";
    };
    send.addEventListener("click", sendMessage);
    message.addEventListener("keydown", event => { if (event.key === "Enter") sendMessage(); });
    stop.addEventListener("click", () => {
      if (pc) pc.close();
      pc = null; channel = null;
      if (stream) stream.getTracks().forEach(track => track.stop());
      stream = null; audio.srcObject = null; localVideo.srcObject = null; remoteVideo.srcObject = null; local.value = ""; remote.value = "";
      say("Peer session ended");
    });
    const controller = { close: () => { stop.click(); if (signalSocket) signalSocket.close(); }, get peerConnection() { return pc; } };
    root._voiceconnectController = controller;
    return controller;
  }
  window.VoiceConnectP2P = { mount };
})();
