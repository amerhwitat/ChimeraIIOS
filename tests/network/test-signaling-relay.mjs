import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { setTimeout as delay } from "node:timers/promises";

const require = createRequire(new URL("../../tools/network/package.json", import.meta.url));
const WebSocket = require("ws");
const serverPath = fileURLToPath(new URL("../../tools/network/signaling-server.mjs", import.meta.url));
const port = 18780;
const url = "ws://127.0.0.1:" + port;
const server = spawn(process.execPath, [serverPath], {
  env: { ...process.env, CHIMERA_SIGNAL_HOST: "127.0.0.1", CHIMERA_SIGNAL_PORT: String(port), CHIMERA_SIGNAL_TOKEN: "ci-shared-token" },
  stdio: "ignore"
});
const sockets = [];
function waitMessage(ws, predicate, timeout = 4000) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => { ws.off("message", onMessage); reject(new Error("timed out waiting for signaling message")); }, timeout);
    function onMessage(raw) {
      let message;
      try { message = JSON.parse(raw.toString()); } catch { return; }
      if (!predicate(message)) return;
      clearTimeout(timer); ws.off("message", onMessage); resolve(message);
    }
    ws.on("message", onMessage);
  });
}
async function connect(id, token = "ci-shared-token") {
  const ws = new WebSocket(url); sockets.push(ws);
  await new Promise((resolve, reject) => {
    ws.once("open", resolve); ws.once("error", reject);
  });
  ws.send(JSON.stringify({ type: "join", room: "voiceconnect-ci", peer: { id, nick: id }, token }));
  return ws;
}
try {
  let ready = false;
  for (let i = 0; i < 40; i++) {
    if (server.exitCode !== null) throw new Error("signaling server exited before listening");
    try {
      const probe = new WebSocket(url);
      await new Promise((resolve, reject) => { probe.once("open", resolve); probe.once("error", reject); });
      probe.close(); ready = true; break;
    } catch { await delay(100); }
  }
  assert.ok(ready, "signaling server did not listen");
  const alice = await connect("alice");
  await waitMessage(alice, m => m.type === "peers");
  const bob = await connect("bob");
  await waitMessage(bob, m => m.type === "peers" && m.peers.some(p => p.id === "alice"));
  await waitMessage(alice, m => m.type === "presence" && m.id === "bob");
  alice.send(JSON.stringify({ type: "offer", to: "bob", description: { type: "offer", sdp: "ci-sdp" } }));
  const offer = await waitMessage(bob, m => m.type === "offer");
  assert.equal(offer.from, "alice");
  assert.equal(offer.description.sdp, "ci-sdp");

  const bad = new WebSocket(url); sockets.push(bad);
  await new Promise((resolve, reject) => { bad.once("open", resolve); bad.once("error", reject); });
  const closed = new Promise(resolve => bad.once("close", (code) => resolve(code)));
  bad.send(JSON.stringify({ type: "join", room: "voiceconnect-ci", peer: { id: "intruder" }, token: "wrong-token" }));
  assert.equal(await closed, 1008, "unauthorized relay join must close with policy violation");
  console.log("PASS: VoiceConnect signaling join, presence, SDP relay and token rejection");
} finally {
  for (const ws of sockets) { try { ws.close(); } catch {} }
  server.kill("SIGTERM");
}
