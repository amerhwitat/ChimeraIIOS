/* VoiceConnect peer-to-peer WebRTC module.
 * Manual SDP exchange avoids a bundled rendezvous server. WebRTC encrypts media
 * and data in transit; this module does not provide identity verification or TURN.
 */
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
    const heading = el("h3", "", "Peer-to-peer audio and chat");
    const note = el("p", "voiceconnect-p2p-note", "Create an offer, exchange the SDP text with a trusted peer, then apply their answer. STUN assists NAT traversal; a TURN relay is not bundled, so some networks may not connect.");
    const status = el("p", "voiceconnect-p2p-status", "Not connected");
    const offer = el("button", "btn primary", "Create offer");
    const local = el("textarea", "voiceconnect-sdp-local");
    local.rows = 6; local.readOnly = true; local.placeholder = "Your local offer or answer appears here";
    local.setAttribute("aria-label", "Local SDP offer or answer");
    const remote = el("textarea", "voiceconnect-sdp-remote");
    remote.rows = 6; remote.placeholder = "Paste the peer's SDP offer or answer JSON here";
    remote.setAttribute("aria-label", "Remote SDP offer or answer");
    const apply = el("button", "btn", "Apply peer description");
    const stop = el("button", "btn danger", "End peer session");
    const audio = el("audio"); audio.autoplay = true; audio.controls = true; audio.playsInline = true;
    const chatLog = el("div", "voiceconnect-chat-log");
    chatLog.setAttribute("aria-live", "polite");
    const message = el("input"); message.type = "text"; message.placeholder = "Message connected peer…";
    const send = el("button", "btn", "Send");
    const actions = el("div", "voiceconnect-p2p-actions");
    actions.append(offer, apply, stop);
    const chat = el("div", "voiceconnect-chat");
    chat.append(chatLog, message, send);
    panel.append(heading, note, status, actions, el("label", "", "Local SDP (share with peer)"), local,
      el("label", "", "Remote SDP (paste peer response)"), remote, audio, el("h4", "", "Encrypted peer data channel"), chat);
    root.replaceChildren(panel);
    let pc = null, stream = null, channel = null;
    const say = (value) => { status.textContent = value; };
    const log = (who, value) => { const line = el("p", "", who + ": " + value); chatLog.append(line); };
    const waitForIce = async () => {
      if (!pc || pc.iceGatheringState === "complete") return;
      await new Promise(resolve => {
        const done = () => { if (pc && pc.iceGatheringState === "complete") { pc.removeEventListener("icegatheringstatechange", done); resolve(); } };
        pc.addEventListener("icegatheringstatechange", done);
        setTimeout(() => { if (pc) pc.removeEventListener("icegatheringstatechange", done); resolve(); }, 15000);
      });
    };
    const attachChannel = (candidate) => {
      channel = candidate;
      channel.onopen = () => say("Peer data channel connected; media state: " + (pc?.connectionState || "negotiating"));
      channel.onclose = () => say("Peer data channel closed");
      channel.onerror = () => say("Peer data channel error");
      channel.onmessage = event => log("Peer", String(event.data));
    };
    const ensurePeer = async (caller) => {
      if (pc) return pc;
      pc = new RTCPeerConnection({ iceServers: configuredIceServers() });
      pc.onconnectionstatechange = () => say("Peer connection: " + pc.connectionState);
      pc.oniceconnectionstatechange = () => { if (pc) say("ICE: " + pc.iceConnectionState); };
      pc.onicecandidateerror = event => say("ICE candidate error: " + (event.errorText || event.errorCode || "unknown"));
      pc.ontrack = event => { audio.srcObject = event.streams[0]; audio.play().catch(() => {}); };
      pc.ondatachannel = event => attachChannel(event.channel);
      if (caller) attachChannel(pc.createDataChannel("voiceconnect-chat", { ordered: true }));
      try {
        if (!navigator.mediaDevices?.getUserMedia) throw new Error("microphone API unavailable");
        stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
        stream.getAudioTracks().forEach(track => pc.addTrack(track, stream));
      } catch (error) {
        say("Chat-only setup: microphone unavailable (" + error.message + ")");
      }
      return pc;
    };
    offer.addEventListener("click", async () => {
      try {
        offer.disabled = true;
        const peer = await ensurePeer(true);
        const description = await peer.createOffer();
        await peer.setLocalDescription(description);
        await waitForIce();
        local.value = JSON.stringify(peer.localDescription);
        say("Offer ready. Send the local SDP to your peer and apply their answer here.");
      } catch (error) { say("Could not create offer: " + error.message); }
      finally { offer.disabled = false; }
    });
    apply.addEventListener("click", async () => {
      try {
        const description = JSON.parse(remote.value.trim());
        if (!description || !["offer", "answer"].includes(description.type) || typeof description.sdp !== "string") throw new Error("expected an SDP offer/answer JSON object");
        const peer = await ensurePeer(false);
        await peer.setRemoteDescription(description);
        if (description.type === "offer") {
          const answer = await peer.createAnswer();
          await peer.setLocalDescription(answer);
          await waitForIce();
          local.value = JSON.stringify(peer.localDescription);
          say("Answer ready. Send the local SDP answer back to the caller.");
        } else {
          say("Answer applied. Waiting for peer connection and ICE checks.");
        }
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
      stream = null; audio.srcObject = null; local.value = ""; remote.value = "";
      say("Peer session ended");
    });
    const controller = { close: () => stop.click(), get peerConnection() { return pc; } };
    root._voiceconnectController = controller;
    return controller;
  }
  window.VoiceConnectP2P = { mount };
})();
