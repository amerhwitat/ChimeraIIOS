/*
 * Headless behavioural check for assets/voiceconnect.html.
 *
 * It does NOT use a real browser or real WebRTC. It stubs document/RTCPeerConnection/WebSocket and
 * verifies the page's policy and protocol wiring:
 *   - nothing connects on load
 *   - startOperator() refuses a non-wss operator and opens no socket
 *   - a valid start opens the exact wss:// URL and sends a join frame for the approved node
 *   - an announced peer that does not match the approved node is rejected and the session stops
 *   - the self-test completes a DataChannel round-trip and reports success
 *
 * Real media, real ICE and real operator interop still require a device and a server.
 *
 * Usage: node check-voice-js.js <path-to-voiceconnect.html>
 */
'use strict';

const fs = require('fs');
const vm = require('vm');
const path = require('path');

const htmlPath = process.argv[2];
if (!htmlPath) {
  console.error('usage: node check-voice-js.js <voiceconnect.html>');
  process.exit(2);
}
const html = fs.readFileSync(htmlPath, 'utf8');
const scriptMatch = html.match(/<script>([\s\S]*?)<\/script>/);
if (!scriptMatch) {
  console.error('no <script> block found');
  process.exit(2);
}

let passed = 0;
const failures = [];
function check(name, condition, detail) {
  if (condition) { passed++; return; }
  failures.push(detail ? `${name} — ${detail}` : name);
}

function newElement(id) {
  return {
    id,
    textContent: '',
    className: '',
    style: {},
    disabled: false,
    srcObject: null,
    scrollTop: 0,
    scrollHeight: 0,
    childNodes: [],
    handlers: {},
    get firstChild() { return this.childNodes.length ? this.childNodes[0] : null; },
    addEventListener(type, fn) { this.handlers[type] = fn; },
    appendChild(child) { this.childNodes.push(child); return child; },
    removeChild(child) {
      const i = this.childNodes.indexOf(child);
      if (i >= 0) this.childNodes.splice(i, 1);
      return child;
    }
  };
}

function buildSandbox(configJson) {
  const elements = new Map();
  const doc = {
    getElementById(id) {
      if (!elements.has(id)) elements.set(id, newElement(id));
      return elements.get(id);
    },
    createElement() { return newElement('created'); }
  };

  const bridgeCalls = { log: [], status: [], selfTest: [], peerRejected: [] };
  const bridge = {
    log(m) { bridgeCalls.log.push(String(m)); },
    status(m) { bridgeCalls.status.push(String(m)); },
    selfTest(ok, detail) { bridgeCalls.selfTest.push({ ok: !!ok, detail: String(detail) }); },
    peerRejected(reason) { bridgeCalls.peerRejected.push(String(reason)); }
  };

  const pcs = [];
  const sockets = [];

  class FakePeerConnection {
    constructor(config) {
      this.config = config || {};
      this.connectionState = 'new';
      this.localDescription = null;
      this.remoteDescription = null;
      this.channels = [];
      this.tracks = [];
      pcs.push(this);
    }
    createDataChannel(label) {
      const channel = {
        label,
        readyState: 'connecting',
        sent: [],
        onopen: null,
        onmessage: null,
        onerror: null,
        send(data) { this.sent.push(String(data)); },
        close() { this.readyState = 'closed'; }
      };
      this.channels.push(channel);
      return channel;
    }
    createOffer() { return Promise.resolve({ type: 'offer', sdp: 'v=0\r\n' }); }
    createAnswer() { return Promise.resolve({ type: 'answer', sdp: 'v=0\r\n' }); }
    setLocalDescription(d) { this.localDescription = d; return Promise.resolve(); }
    setRemoteDescription(d) { this.remoteDescription = d; return Promise.resolve(); }
    addTrack(track) { this.tracks.push(track); }
    addIceCandidate(c) { this.candidates = (this.candidates || []).concat([c]); return Promise.resolve(); }
    close() { this.connectionState = 'closed'; }
  }

  class FakeWebSocket {
    constructor(url) {
      this.url = url;
      this.readyState = 0;
      this.sent = [];
      this.closed = false;
      sockets.push(this);
    }
    send(data) { this.sent.push(String(data)); }
    close(code, reason) { this.readyState = 3; this.closed = true; this.closeCode = code; }
  }

  const sandbox = {
    console,
    setTimeout,
    clearTimeout,
    performance: { now: () => Date.now() },
    navigator: {},
    document: doc,
    RTCPeerConnection: FakePeerConnection,
    WebSocket: FakeWebSocket
  };
  vm.createContext(sandbox);
  // In a browser window === globalThis; mirror that so `window.RTCPeerConnection` resolves and
  // `window.VC` lands on the global object the harness reads.
  sandbox.window = sandbox;
  sandbox.AndroidBridge = bridge;

  const code = scriptMatch[1].replace('__VC_CONFIG_JSON__', configJson);
  vm.runInContext(code, sandbox, { filename: 'voiceconnect-inline.js' });

  return { sandbox, elements, bridgeCalls, pcs, sockets };
}

const flush = () => new Promise((resolve) => setImmediate(resolve));

const goodConfig = JSON.stringify({
  operatorUrl: 'wss://operator.example.com/signal',
  approvedNode: 'peer-01',
  room: 'lobby',
  displayName: 'Koronos Mobile',
  iceServers: [{ urls: ['stun:stun.l.google.com:19302'] }],
  iceTransportPolicy: 'all',
  bundlePolicy: 'max-bundle'
});

const badConfig = JSON.stringify({
  operatorUrl: 'ws://operator.example.com/signal',
  approvedNode: 'peer-01',
  room: 'lobby',
  displayName: 'Koronos Mobile',
  iceServers: [{ urls: ['stun:stun.l.google.com:19302'] }]
});

(async function main() {
  // ---- valid configuration: nothing auto-connects
  {
    const run = buildSandbox(goodConfig);
    check('VC is exposed', run.sandbox.window.VC && typeof run.sandbox.window.VC.startOperator === 'function');
    check('no socket created on load', run.sockets.length === 0, `sockets=${run.sockets.length}`);
    check('no peer connection created on load', run.pcs.length === 0, `pcs=${run.pcs.length}`);
    const stateEl = run.elements.get('state');
    check('idle on load', !stateEl || stateEl.textContent !== 'connecting', stateEl && stateEl.textContent);

    run.sandbox.window.VC.startOperator();
    check('start creates one socket', run.sockets.length === 1, `sockets=${run.sockets.length}`);
    check('socket uses wss url', run.sockets[0].url === 'wss://operator.example.com/signal', run.sockets[0].url);
    check('start creates one peer connection', run.pcs.length === 1, `pcs=${run.pcs.length}`);

    run.sockets[0].readyState = 1;
    run.sockets[0].onopen();
    const join = JSON.parse(run.sockets[0].sent[0]);
    check('join frame type', join.type === 'join', join.type);
    check('join frame node', join.node === 'peer-01', String(join.node));
    check('join frame room', join.room === 'lobby', String(join.room));
    check('join frame protocol', join.protocol === 'koronos-signal-v1', String(join.protocol));
    await flush();

    run.sockets[0].onmessage({ data: JSON.stringify({ type: 'peer', node: 'other-node' }) });
    check('mismatched peer rejected', run.bridgeCalls.peerRejected.length === 1, `rejects=${run.bridgeCalls.peerRejected.length}`);
    check('mismatched peer stops socket', run.sockets[0].closed === true);

    run.sandbox.window.VC.stop('test');
    check('stop is idempotent', true);
  }

  // ---- insecure configuration: refused before any socket
  {
    const run = buildSandbox(badConfig);
    check('insecure config disables connect', run.elements.get('btnConnect').disabled === true);
    run.sandbox.window.VC.startOperator();
    check('insecure start opens no socket', run.sockets.length === 0, `sockets=${run.sockets.length}`);
    check('insecure start logs refusal', run.bridgeCalls.log.some((l) => l.includes('refusing to start')),
      run.bridgeCalls.log.slice(-3).join(' | '));
  }

  // ---- self-test round-trip (no real WebRTC)
  {
    const run = buildSandbox(goodConfig);
    run.sandbox.window.VC.selfTest();
    await flush();
    check('self-test creates two peer connections', run.pcs.length === 2, `pcs=${run.pcs.length}`);
    const channel = run.pcs[0] && run.pcs[0].channels[0];
    check('self-test creates a data channel', !!channel);
    if (channel) {
      channel.onopen();
      const probe = channel.sent[0];
      check('self-test sends a probe', typeof probe === 'string' && probe.startsWith('koronos-selftest-'), probe);
      channel.onmessage({ data: 'ACK:' + probe });
      const report = run.bridgeCalls.selfTest[run.bridgeCalls.selfTest.length - 1];
      check('self-test reported pass', report && report.ok === true, JSON.stringify(report));
      check('self-test detail mentions round-trip', report && report.detail.includes('round-trip'), report && report.detail);
    }
    run.sandbox.window.VC.stop('cleanup');
  }

  console.log(`PASSED=${passed} FAILED=${failures.length}`);
  for (const f of failures) console.log('FAIL: ' + f);
  if (failures.length === 0) console.log('VOICE-JS RESULT: PASS');
  else {
    console.log('VOICE-JS RESULT: FAIL');
    process.exit(1);
  }
})().catch((err) => {
  console.error('harness error: ' + (err && err.stack ? err.stack : err));
  process.exit(2);
});
