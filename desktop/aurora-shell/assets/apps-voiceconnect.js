/* VoiceConnect — launcher for the separately packaged P2P client.
 * The shell must not simulate calls or claim network connectivity. The actual
 * Electron/WebRTC client is optional and is opened through its registered URI.
 */
(function () {
  "use strict";
  const A = window.Aurora;
  const { el } = A;
  const CLIENT_URI = "voiceconnect-p2p://";
  const PROJECT_URL = "https://github.com/amerhwitat/test/tree/feat/voiceconnect-p2p-camera/voiceconnect-p2p";

  function render(body) {
    const wrap = el("section", "vc");
    const panel = el("main");
    const heading = el("h3", "", "VoiceConnect P2P");
    const description = el("p", "sub",
      "Launch the optional VoiceConnect desktop client for real peer-to-peer audio, video, contacts and messaging.");
    const status = el("p", "status",
      "The Aurora shell does not provide call transport. A separately installed VoiceConnect package and reachable signaling/STUN/TURN services are required.");
    const launch = el("button", "btn primary", "Open VoiceConnect");
    launch.type = "button";
    launch.addEventListener("click", () => {
      status.textContent = "Requesting the installed VoiceConnect desktop client…";
      window.location.href = CLIENT_URI;
      A.toast("If no application opens, install the VoiceConnect desktop package first.");
    });

    const project = document.createElement("a");
    project.href = PROJECT_URL;
    project.target = "_blank";
    project.rel = "noopener noreferrer";
    project.textContent = "View client, installation and network setup";
    project.className = "btn";

    const requirements = el("ul");
    [
      "Install the signed package for this operating system.",
      "Configure a reachable signaling endpoint and STUN/TURN service.",
      "Allow microphone and camera access when prompted.",
      "Use the Network diagnostics panel to verify ICE and relay connectivity."
    ].forEach((item) => requirements.appendChild(el("li", "", item)));

    panel.append(heading, description, status, launch, project, requirements);
    wrap.appendChild(panel);
    body.replaceChildren(wrap);
  }

  A.registerApp({
    id: "voiceconnect",
    name: "VoiceConnect",
    glyph: "🎙",
    render(body) { render(body); }
  });
  A.registerPanel({ id: "voiceconnect", name: "VoiceConnect", glyph: "🎙", category: "communication" });
})();
