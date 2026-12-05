/* Aurora VoiceConnect integration.
 * Launches the separately packaged, real Electron/WebRTC client. This shell
 * panel deliberately does not fabricate contacts, call state, or media.
 */
(function () {
  "use strict";
  const A = window.Aurora;
  const { el, row } = A;

  function render(body) {
    const wrap = el("section", "vc");
    const title = el("h2", "", "VoiceConnect P2P");
    const lead = el("p", "sub", "Peer-to-peer voice, camera, chat and contact exchange");
    const note = el("p", "status",
      "The full client is a separate Electron application. Calls are not simulated in this desktop panel.");
    const launch = el("a", "btn primary", "Open VoiceConnect P2P");
    launch.href = "voiceconnect-p2p://open";
    launch.setAttribute("aria-label", "Launch the VoiceConnect P2P desktop application");
    const details = el("div", "callcard");
    details.append(
      row("Client", "Electron + WebRTC"),
      row("Network default", "IPv4 signaling; IPv6 is opt-in"),
      row("Camera / microphone", "User permission required"),
      row("Discovery", "Invited rooms and consent-based peer directory"),
      row("NAT traversal", "STUN/TURN; configure a reachable TURN service")
    );
    const help = el("p", "sub",
      "If the launcher is unavailable, install the optional VoiceConnect P2P desktop package and reopen this panel.");
    wrap.append(title, lead, note, launch, details, help);
    body.replaceChildren(wrap);
  }

  A.registerApp({
    id: "voiceconnect",
    name: "VoiceConnect P2P",
    glyph: "🎙",
    render(body) { render(body); }
  });
  A.registerPanel({
    id: "voiceconnect",
    name: "VoiceConnect P2P",
    glyph: "🎙",
    category: "communication"
  });
})();
