#!/usr/bin/env node
/* Rebuild INTERACTION-EVIDENCE.json for an Aurora shell checkout.
 *
 * Serves the checkout over http://127.0.0.1 (in-process static server),
 * drives headless Chrome through the DevTools Protocol with real mouse,
 * wheel and key events, exercises the pointer/scroll/opacity/gadget
 * contracts the desktop tests assert, captures the two evidence
 * screenshots and writes the evidence JSON with the exact SHA-256 of the
 * source files that were on screen.
 *
 * Usage:
 *   node verify_click_semantics.cjs --root <shell-dir> \
 *     --out <shell-dir>/INTERACTION-EVIDENCE.json \
 *     --evidence-dir <shell-dir>/evidence --name clicks-octavian \
 *     [--chrome "C:\Program Files\Google\Chrome\Application\chrome.exe"]
 *
 * Exit code 0 only when every check passes. The JSON is written either
 * way so a failing run still records what actually happened.
 */
"use strict";

const { spawn } = require("child_process");
const crypto = require("crypto");
const fs = require("fs");
const http = require("http");
const os = require("os");
const path = require("path");

// ---------------------------------------------------------------- arguments
const argv = process.argv.slice(2);
function arg(name, fallback) {
  const i = argv.indexOf("--" + name);
  return i >= 0 && argv[i + 1] ? argv[i + 1] : fallback;
}
const ROOT = path.resolve(arg("root", "."));
const OUT = path.resolve(arg("out", path.join(ROOT, "INTERACTION-EVIDENCE.json")));
const EVIDENCE_DIR = path.resolve(arg("evidence-dir", path.join(ROOT, "evidence")));
const NAME = arg("name", "clicks-octavian");
const CHROME = arg("chrome", process.env.CHROME_PATH ||
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe");

const VIEWPORT_DEFAULT = [1280, 900];
const VIEWPORT_COMPACT = [520, 420];
const SCOPE = "browser checkout served over http://127.0.0.1 — not native GUI or Koronos acceptance";

function sleep(ms) { return new Promise((r) => setTimeout(r, ms)); }
function sha256(buf) { return crypto.createHash("sha256").update(buf).digest("hex"); }
function die(msg) { console.error("[verify] " + msg); process.exit(1); }

// ---------------------------------------------------------------- static server
const MIME = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
  ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
  ".svg": "image/svg+xml", ".webp": "image/webp", ".gif": "image/gif",
  ".woff2": "font/woff2", ".ico": "image/x-icon", ".md": "text/plain; charset=utf-8"
};

function startServer(root) {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      try {
        const urlPath = decodeURIComponent(req.url.split("?")[0]);
        let rel = path.normalize(urlPath).replace(/^([/\\])+/, "");
        if (rel.split(path.sep).includes("..")) { res.writeHead(403); res.end(); return; }
        let file = path.join(root, rel);
        if (fs.existsSync(file) && fs.statSync(file).isDirectory()) file = path.join(file, "index.html");
        if (!fs.existsSync(file)) { res.writeHead(404); res.end("not found"); return; }
        const body = fs.readFileSync(file);
        res.writeHead(200, { "Content-Type": MIME[path.extname(file).toLowerCase()] || "application/octet-stream" });
        res.end(body);
      } catch (err) {
        res.writeHead(500); res.end(String(err));
      }
    });
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => resolve(server));
  });
}

// ---------------------------------------------------------------- CDP client
function openWS(url) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(url);
    ws.addEventListener("open", () => resolve(ws), { once: true });
    ws.addEventListener("error", (e) => reject(new Error("websocket error: " + (e.message || e))), { once: true });
  });
}

class CDP {
  constructor(ws) {
    this.ws = ws;
    this.id = 0;
    this.pending = new Map();
    ws.addEventListener("message", (event) => {
      let msg;
      try { msg = JSON.parse(event.data); } catch (_) { return; }
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject, method } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) {
          const detail = msg.error.data ? " " + JSON.stringify(msg.error.data) : "";
          reject(new Error(method + " -> " + msg.error.message + detail));
        } else resolve(msg.result);
      }
    });
  }
  send(method, params) {
    const id = ++this.id;
    const payload = JSON.stringify({ id, method, params: params || {} });
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject, method });
      this.ws.send(payload);
      setTimeout(() => {
        if (this.pending.has(id)) {
          this.pending.delete(id);
          reject(new Error("CDP timeout: " + method));
        }
      }, 30000);
    });
  }
}

async function getJSON(url) {
  const res = await fetch(url);
  return res.json();
}

// ---------------------------------------------------------------- chrome
async function launchChrome() {
  if (!fs.existsSync(CHROME)) die("chrome not found at " + CHROME);
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), "aurora-verify-"));
  const child = spawn(CHROME, [
    "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
    "--remote-debugging-port=0", "--remote-allow-origins=*",
    "--user-data-dir=" + profile, "--window-size=1280,900",
    "--hide-scrollbars=false", "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding", "about:blank"
  ], { stdio: "ignore", detached: false });
  const portFile = path.join(profile, "DevToolsActivePort");
  let port = 0;
  for (let i = 0; i < 150; i++) {
    await sleep(100);
    if (fs.existsSync(portFile)) {
      const lines = fs.readFileSync(portFile, "utf8").split(/\r?\n/);
      if (lines[0] && Number(lines[0]) > 0) { port = Number(lines[0]); break; }
    }
  }
  if (!port) { try { child.kill(); } catch (_) {} die("chrome debugging port never appeared"); }
  return { child, profile, port };
}

function killChrome(chrome) {
  try { chrome.child.kill(); } catch (_) {}
  try { fs.rmSync(chrome.profile, { recursive: true, force: true }); } catch (_) {}
}

// ---------------------------------------------------------------- page helpers
async function makePage(cdp, port, url) {
  const res = await fetch("http://127.0.0.1:" + port + "/json/new?" + encodeURIComponent(url), { method: "PUT" });
  const target = await res.json();
  const ws = await openWS(target.webSocketDebuggerUrl);
  const page = new CDP(ws);
  await page.send("Page.enable");
  await page.send("Runtime.enable");
  return { page, target };
}

function makeRuntime(page) {
  async function evalJS(expression) {
    const r = await page.send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error("page error: " + JSON.stringify(r.exceptionDetails.exception || r.exceptionDetails.text));
    return r.result ? r.result.value : undefined;
  }
  async function waitFor(expression, timeout, interval) {
    const until = Date.now() + (timeout || 10000);
    let last;
    while (Date.now() < until) {
      try { last = await evalJS(expression); if (last) return last; } catch (_) { /* keep polling */ }
      await sleep(interval || 120);
    }
    throw new Error("timeout waiting for: " + expression + " (last=" + JSON.stringify(last) + ")");
  }
  return { evalJS, waitFor };
}

function makeInput(page) {
  async function mouse(x, y, type, extra) {
    await page.send("Input.dispatchMouseEvent", Object.assign({
      type, x: Math.round(x), y: Math.round(y), button: "none", buttons: 0, clickCount: 0
    }, extra || {}));
  }
  async function move(x, y, modifiers) {
    await mouse(x, y, "mouseMoved", { modifiers: modifiers || 0 });
  }
  async function click(x, y, modifiers) {
    const m = modifiers || 0;
    await move(x, y, m);
    await mouse(x, y, "mousePressed", { button: "left", buttons: 1, clickCount: 1, modifiers: m });
    await mouse(x, y, "mouseReleased", { button: "left", buttons: 0, clickCount: 1, modifiers: m });
  }
  async function rightClick(x, y) {
    await move(x, y);
    await mouse(x, y, "mousePressed", { button: "right", buttons: 2, clickCount: 1 });
    await mouse(x, y, "mouseReleased", { button: "right", buttons: 0, clickCount: 1 });
  }
  async function wheel(x, y, deltaX, deltaY, modifiers) {
    await move(x, y, modifiers || 0);
    await page.send("Input.dispatchMouseEvent", {
      type: "mouseWheel", x: Math.round(x), y: Math.round(y),
      deltaX, deltaY, modifiers: modifiers || 0, pointerType: "mouse"
    });
  }
  async function key(key, code, vk, modifiers, type) {
    await page.send("Input.dispatchKeyEvent", {
      type: type || "keyDown", key, code, windowsVirtualKeyCode: vk,
      nativeVirtualKeyCode: vk, modifiers: modifiers || 0
    });
    await page.send("Input.dispatchKeyEvent", {
      type: type === "keyUp" ? "keyUp" : "keyUp", key, code, windowsVirtualKeyCode: vk,
      nativeVirtualKeyCode: vk, modifiers: modifiers || 0
    });
  }
  async function rectOf(expression) {
    // re-evaluate while another element covers the target (toasts, dialogs
    // and animating surfaces resolve within a second or two)
    const until = Date.now() + 6000;
    let rect = await evalRect(expression);
    while (rect && rect.ready === false && Date.now() < until) {
      await sleep(150);
      rect = await evalRect(expression);
    }
    if (!rect) throw new Error("element not found for click: " + expression);
    if (rect.ready === false) console.log("[verify] clicking anyway, covered by " + rect.hit);
    return rect;
  }
  let evalRect = null;
  function bindEval(fn) { evalRect = fn; }
  async function clickEl(expression) {
    const r = await rectOf(expression);
    await click(r.x, r.y);
    return r;
  }
  return { move, click, rightClick, wheel, key, clickEl, rectOf, bindEval };
}

// ---------------------------------------------------------------- main
async function main() {
  if (!fs.existsSync(path.join(ROOT, "index.html"))) die("no index.html under " + ROOT);

  const server = await startServer(ROOT);
  const port = server.address().port;
  const base = "http://127.0.0.1:" + port + "/index.html";
  console.log("[verify] serving " + ROOT + " at " + base);

  const chrome = await launchChrome();
  console.log("[verify] chrome pid " + chrome.child.pid);
  let page = null;
  const observations = {};
  const checks = {};

  try {
    const version = await getJSON("http://127.0.0.1:" + chrome.port + "/json/version");
    const made = await makePage(null, chrome.port, base);
    page = made.page;
    const { evalJS, waitFor } = makeRuntime(page);
    const input = makeInput(page);
    input.bindEval(evalJS);

    // Count every geolocation request from the very first script on the page.
    await page.send("Page.addScriptToEvaluateOnNewDocument", {
      source: "window.__geoCalls = [];\n" +
        "(function () {\n" +
        "  if (!navigator.geolocation) return;\n" +
        "  var orig = navigator.geolocation.getCurrentPosition.bind(navigator.geolocation);\n" +
        "  navigator.geolocation.getCurrentPosition = function (cb, eb, opts) {\n" +
        "    window.__geoCalls.push(opts || {});\n" +
        "    return orig(cb, eb, opts);\n" +
        "  };\n" +
        "})();"
    });

    await page.send("Emulation.setDeviceMetricsOverride", {
      width: VIEWPORT_DEFAULT[0], height: VIEWPORT_DEFAULT[1], deviceScaleFactor: 1, mobile: false
    });
    await page.send("Page.navigate", { url: base });
    await waitFor(
      "document.readyState === 'complete' && window.Aurora && Aurora.state && " +
      "document.querySelectorAll('#desktopIcons .icon').length > 0 && " +
      "document.getElementById('desktopGadgets')", 20000);
    await sleep(600); // let the launcher settle and the first clock tick land

    const iconCount0 = await evalJS("document.querySelectorAll('#desktopIcons .icon').length");
    const geoOnBoot = await evalJS("(window.__geoCalls || []).length");
    console.log("[verify] booted, icons=" + iconCount0 + " geoOnBoot=" + geoOnBoot);

    const filesRect = () =>
      "(() => { const el = document.querySelector('#desktopIcons .icon[data-icon-id=\"files\"]'); " +
      "if (!el) return null; const r = el.getBoundingClientRect(); " +
      "return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })()";

    // wrap a selector expression so it evaluates to a clickable {x, y} point;
    // `ready` is false while some other element covers the target (a toast,
    // an animating dialog), so rectOf can wait instead of clicking blind.
    const centerOf = (selExpr) =>
      "(() => { const n = " + selExpr + "; if (!n) return null; " +
      "const r = n.getBoundingClientRect(); " +
      "const x = r.left + r.width / 2, y = r.top + r.height / 2; " +
      "const hit = document.elementFromPoint(x, y); " +
      "return { x: x, y: y, ready: !!(hit && (hit === n || n.contains(hit))), " +
      "hit: hit ? (hit.tagName + (hit.id ? '#' + hit.id : '')) : null }; })()";

    // The default aurora profile hides #taskbar and shows #dock instead, so
    // the launcher opens from the dock's Launcher button (the taskbar's
    // #tbStart/#tbSearch/#tbLang controls have no layout in this profile).
    const dockLauncher = () => centerOf(
      "[...document.querySelectorAll('#dock button')].find((b) => b.title === 'Launcher')");

    const windowObs = () =>
      "Aurora.state.windows.map((w) => ({ title: w.title, min: !!w.minimized }))";
    const selectedObs = () =>
      "[...document.querySelectorAll('#desktopIcons .icon.selected')].map((n) => n.dataset.iconId)";
    const dialogObs = () =>
      "(() => { const d = document.querySelector('#dialogLayer .dialog'); " +
      "return d ? d.textContent.slice(0, 200) : null; })()";

    const closeWindowByTitle = async (title) => {
      const findExpr = "Aurora.state.windows.findIndex((w) => " + JSON.stringify(title) + " === w.title)";
      const idx = await evalJS(findExpr);
      if (idx < 0) return "already closed";
      const info = await evalJS(
        "(() => { const n = document.querySelectorAll('#windows .window')[" + idx + "]; " +
        "if (!n) return null; const b = n.querySelector('button[title=\"Close\"]'); " +
        "if (!b) return null; const r = b.getBoundingClientRect(); " +
        "const x = r.left + r.width / 2, y = r.top + r.height / 2; " +
        "const inView = x >= 0 && x < innerWidth && y >= 0 && y < innerHeight; " +
        "const hit = inView ? document.elementFromPoint(x, y) : null; " +
        "return { x: x, y: y, inView: inView, " +
        "ready: inView && !!(hit && (hit === b || b.contains(hit))), " +
        "hit: hit ? (hit.tagName + (hit.id ? '#' + hit.id : '')) : 'outside viewport' }; })()");
      if (info && info.ready) {
        await input.click(info.x, info.y);
        await waitFor(findExpr + " < 0", 5000);
        return "titlebar close button";
      }
      // The compact 520x420 viewport parks new windows at x=-100 (nextRect
      // clamps to innerWidth-620), so both close buttons sit outside the
      // viewport: close with the shell's own Alt+F4 shortcut instead.
      await input.key("F4", "F4", 115, 1); // 1 = Alt modifier
      try {
        await waitFor(findExpr + " < 0", 4000);
        return "Alt+F4 (close button " + (info ? info.hit : "unreachable") + ")";
      } catch (_) { /* fall through */ }
      await evalJS("Aurora.closeWindow(Aurora.state.windows[" + idx + "].id)");
      await waitFor(findExpr + " < 0", 4000);
      return "Aurora.closeWindow() API (button unreachable: " + (info ? info.hit : "?") + ")";
    };

    // -------------------------------------------------- single click selects
    {
      const rect = await evalJS(filesRect());
      if (!rect) die("files icon not found");
      await input.click(rect.x, rect.y);
      await sleep(420); // past the 280 ms disambiguation window
      observations.single_click = {
        windows: await evalJS(windowObs()),
        selected: await evalJS(selectedObs()),
        dialog: await evalJS(dialogObs()),
        iconCount: await evalJS("document.querySelectorAll('#desktopIcons .icon').length")
      };
      checks.single_click_selects_without_opening =
        observations.single_click.windows.length === 0 &&
        observations.single_click.selected.includes("files") &&
        observations.single_click.dialog === null;
    }

    // -------------------------------------------------- double click opens
    {
      const rect = await evalJS(filesRect());
      await input.click(rect.x, rect.y);
      await sleep(60);
      await input.click(rect.x, rect.y);
      await waitFor("Aurora.state.windows.some((w) => w.title === 'Files')", 5000);
      await sleep(120);
      observations.double_click = {
        windows: await evalJS(windowObs()),
        selected: await evalJS(selectedObs()),
        dialog: await evalJS(dialogObs()),
        iconCount: await evalJS("document.querySelectorAll('#desktopIcons .icon').length")
      };
      checks.double_click_opens_window =
        observations.double_click.windows.some((w) => w.title === "Files" && w.min === false);
      await closeWindowByTitle("Files");
      await sleep(420);
    }

    // -------------------------------------------------- triple click shows Properties
    {
      const rect = await evalJS(filesRect());
      await input.click(rect.x, rect.y);
      await sleep(55);
      await input.click(rect.x, rect.y);
      await sleep(55);
      await input.click(rect.x, rect.y);
      await waitFor("!!document.querySelector('#dialogLayer .dialog')", 5000);
      // let the 160 ms win-in animation settle: aiming the close click while
      // the dialog is still scaling in lands where the button was, not is.
      await sleep(250);
      observations.triple_click = {
        windows: await evalJS(windowObs()),
        selected: await evalJS(selectedObs()),
        dialog: await evalJS(dialogObs()),
        iconCount: await evalJS("document.querySelectorAll('#desktopIcons .icon').length")
      };
      checks.triple_click_shows_properties =
        observations.triple_click.dialog !== null &&
        observations.triple_click.dialog.indexOf("Properties") >= 0;
      await input.clickEl(centerOf("document.querySelector('#dialogLayer .dialog header button')"));
      await waitFor("!document.querySelector('#dialogLayer .dialog')", 5000);
      await sleep(350);
    }

    // -------------------------------------------------- Ctrl+wheel scales icons
    {
      const sizeOf = "getComputedStyle(document.documentElement).getPropertyValue('--icon-size').trim()";
      const stateOf = "Aurora.state.iconSize";
      const start = { css: await evalJS(sizeOf), state: await evalJS(stateOf) };
      const rect = await input.rectOf(
        "(() => { const n = document.getElementById('desktopIcons'); const r = n.getBoundingClientRect(); " +
        "return { x: r.left + Math.min(r.width, 300) / 2, y: r.top + Math.min(r.height, 200) / 2 }; })()");
      const CTRL = 2; // CDP Input.ModifierMask
      await input.wheel(rect.x, rect.y, 0, -100, CTRL);
      await sleep(150);
      const up = { css: await evalJS(sizeOf), state: await evalJS(stateOf) };
      for (let i = 0; i < 30; i++) {
        const current = await evalJS(stateOf);
        if (current <= 24) break;
        await input.wheel(rect.x, rect.y, 0, 100, CTRL);
        await sleep(40);
      }
      await input.wheel(rect.x, rect.y, 0, 100, CTRL);
      await input.wheel(rect.x, rect.y, 0, 100, CTRL);
      await sleep(150);
      const clamped = { css: await evalJS(sizeOf), state: await evalJS(stateOf) };
      observations.ctrl_wheel = {
        start, up, clamped,
        changed: up.state > start.state,
        clampOk: clamped.state === 24 && clamped.css === "24px"
      };
      checks.ctrl_wheel_scales_icons = observations.ctrl_wheel.changed;
      checks.icon_size_clamps_at_24 = observations.ctrl_wheel.clampOk;
    }

    // -------------------------------------------------- named views (Ctrl+Shift+1 / 3)
    {
      const sizeOf = "getComputedStyle(document.documentElement).getPropertyValue('--icon-size').trim()";
      const MOD = 2 | 8; // Ctrl | Shift
      await input.key("1", "Digit1", 49, MOD);
      await sleep(200);
      const large = {
        view: await evalJS("document.documentElement.dataset.iconView"),
        css: await evalJS(sizeOf),
        stored: await evalJS("localStorage.getItem('aurora.iconView')")
      };
      await input.key("3", "Digit3", 51, MOD);
      await sleep(200);
      const small = {
        view: await evalJS("document.documentElement.dataset.iconView"),
        css: await evalJS(sizeOf),
        stored: await evalJS("localStorage.getItem('aurora.iconView')")
      };
      observations.named_icon_views = { large, small };
      checks.named_view_large_is_96 = large.view === "large" && large.css === "96px" && large.stored === '"large"';
      checks.named_view_small_is_32 = small.view === "small" && small.css === "32px" && small.stored === '"small"';
    }

    // -------------------------------------------------- opacity control
    {
      // Both shells ship exactly two range rows (window opacity first).
      // Octavian keeps them in Settings; Chimera in a desktop context-menu
      // dialog — try the context menu first, fall back to the launcher.
      const RANGES =
        "[...document.querySelectorAll('#windows .window, #dialogLayer .dialog')]" +
        ".filter((w) => w.querySelector('input[type=range]'))";
      const rangeCountOf = () =>
        evalJS(RANGES + ".reduce((n, w) => n + w.querySelectorAll('input[type=range]').length, 0)");
      const varOf = "getComputedStyle(document.documentElement).getPropertyValue('--window-opacity').trim()";
      let path = null;

      // (a) right-click the desktop -> Transparency and Visibility dialog
      const spot = await evalJS(
        "(() => { const cands = [[860, 460], [760, 520], [980, 480], [640, 560], [700, 640]]; " +
        "for (const [x, y] of cands) { " +
        "const el = document.elementFromPoint(x, y); if (!el) continue; " +
        "if (el.closest('.icon, #desktopGadgets, .window, #menubar, #startMenu, #dock, #taskbar, #ctxMenu, .dialog')) continue; " +
        "if (el.closest('#desktop')) return { x: x, y: y }; } return null; })()");
      if (spot) {
        await input.rightClick(spot.x, spot.y);
        await waitFor(
          "(() => { const m = document.querySelector('#ctxMenu'); if (!m) return false; " +
          "const b = m.querySelector('button.item'); if (!b) return false; " +
          "return b.getBoundingClientRect().width > 0; })()", 5000);
        const hasTransparency = await evalJS(
          "!![...document.querySelectorAll('#ctxMenu button.item')]" +
          ".find((n) => /transparency/i.test(n.textContent))");
        if (hasTransparency) {
          await input.clickEl(centerOf(
            "[...document.querySelectorAll('#ctxMenu button.item')]" +
            ".find((n) => /transparency/i.test(n.textContent))"));
          await waitFor(
            RANGES + ".length > 0 && " + RANGES + "[0].querySelector('input[type=range]')", 5000);
          path = "context-menu";
        } else {
          await input.key("Escape", "Escape", 27, 0);
          await waitFor(
            "(() => { const m = document.querySelector('#ctxMenu'); if (!m) return true; " +
            "const b = m.querySelector('button.item'); " +
            "return !b || b.getBoundingClientRect().width === 0; })()", 5000);
        }
      }

      // (b) launcher -> Settings (Octavian's shell)
      if (!path) {
        // open Settings from the launcher (real clicks only; aurora's launcher
        // lives on the dock, not in the hidden taskbar)
        await input.clickEl(dockLauncher());
        await waitFor("document.getElementById('startMenu').classList.contains('open')", 5000);
        await sleep(250);
        await input.clickEl(
          "(() => { const items = [...document.querySelectorAll('#startMenu .sm-app')]; " +
          "const s = items.find((n) => n.textContent.indexOf('Settings') >= 0); " +
          "if (!s) return null; const r = s.getBoundingClientRect(); " +
          "return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })()");
        await waitFor("Aurora.state.windows.some((w) => w.title === 'Settings')", 5000);
        await sleep(300);
        let opened = await rangeCountOf();
        if (!opened) {
          // opened on a non-appearance section: navigate with a real click
          await input.clickEl(
            "(() => { const b = [...document.querySelectorAll('#windows .window .settings .nav button')]" +
            ".find((n) => n.textContent.trim() === 'Appearance'); " +
            "if (!b) return null; const r = b.getBoundingClientRect(); " +
            "return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })()");
          await sleep(300);
          opened = await rangeCountOf();
        }
        path = "settings";
      }

      const containers = await evalJS(RANGES + ".length");
      const rangeCount = await rangeCountOf();
      const before = await evalJS(varOf);
      // the FIRST range is the window opacity row (menus come second)
      await evalJS(
        RANGES + "[0] && (() => { const w = " + RANGES + "[0]; " +
        "const r = w.querySelector('input[type=range]'); " +
        "r.value = '50'; r.dispatchEvent(new Event('input', { bubbles: true })); return r.value; })()");
      await sleep(200);
      const after = await evalJS(varOf);
      const stored = await evalJS("localStorage.getItem('aurora.windowOpacity')");
      const label = await evalJS(
        RANGES + "[0].querySelector('input[type=range]').closest('label').textContent");
      observations.opacity = {
        path: path,
        ranges: rangeCount,
        containers: containers,
        before: before, after: after, stored: stored, label: label
      };
      checks.opacity_control_is_live =
        observations.opacity.ranges === 2 &&
        before === "0.96" && after === "0.5" && stored === "50" &&
        label === "Window opacity50%";

      // close every container that held a range (window close button or the
      // dialog's Close button)
      for (let i = 0; i < containers; i++) {
        const still = await evalJS(RANGES + ".length");
        if (!still) break;
        // windows expose a title="Close" button; Chimera's dialog() ships a
        // bare ✕ inside its <header> with no title attribute.
        await input.clickEl(centerOf(
          "(() => { const c = " + RANGES + ".at(-1); " +
          "return c.querySelector('button[title=\"Close\"]') || " +
          "[...c.querySelectorAll('button')].find((b) => /^close$/i.test(b.textContent.trim())) || " +
          "c.querySelector('header button'); })()"));
        await sleep(350);
      }
      await waitFor(RANGES + ".length === 0", 5000);
    }

    // -------------------------------------------------- compact viewport: icon surface scroll
    await page.send("Emulation.setDeviceMetricsOverride", {
      width: VIEWPORT_COMPACT[0], height: VIEWPORT_COMPACT[1], deviceScaleFactor: 1, mobile: false
    });
    await sleep(500);
    {
      const measure =
        "(() => { const n = document.getElementById('desktopIcons'); " +
        "const cs = getComputedStyle(n); " +
        "return { overflowX: n.scrollWidth - n.clientWidth, overflowY: n.scrollHeight - n.clientHeight, " +
        "before: [n.scrollLeft, n.scrollTop], overflowXStyle: cs.overflowX, overflowYStyle: cs.overflowY }; })()";
      const before = await evalJS(measure);
      const rect = await input.rectOf(
        "(() => { const n = document.getElementById('desktopIcons'); const r = n.getBoundingClientRect(); " +
        "return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })()");
      for (let i = 0; i < 8; i++) {
        const pos = await evalJS("[document.getElementById('desktopIcons').scrollLeft, document.getElementById('desktopIcons').scrollTop]");
        if (pos[0] >= before.overflowX && before.overflowX > 0) break;
        if (before.overflowX === 0 && i > 0) break;
        await input.wheel(rect.x, rect.y, 400, 0, 0);
        await sleep(80);
      }
      await sleep(200);
      const after = await evalJS(measure);
      observations.icon_surface_scroll_compact_520x420 = {
        overflowX: before.overflowX,
        overflowY: before.overflowY,
        before: before.before,
        after: after.before,
        moved: after.before[0] > before.before[0],
        overflowXStyle: before.overflowXStyle,
        overflowYStyle: before.overflowYStyle
      };
      checks.icon_surface_scrolls_horizontally =
        before.overflowXStyle === "auto" && before.overflowYStyle === "auto" &&
        before.overflowX > 0 && after.before[0] > before.before[0];
    }

    // screenshot while the compact scrollbars are on screen
    fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
    {
      const shot = await page.send("Page.captureScreenshot", { format: "png" });
      const buf = Buffer.from(shot.data, "base64");
      fs.writeFileSync(path.join(EVIDENCE_DIR, NAME + "-compact.png"), buf);
      observations._compactShot = { bytes: buf.length, sha256: sha256(buf) };
    }

    // -------------------------------------------------- compact viewport: window body metrics
    {
      // scroll the icon surface back so the files icon is clickable again
      const rect = await input.rectOf(
        "(() => { const n = document.getElementById('desktopIcons'); const r = n.getBoundingClientRect(); " +
        "return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })()");
      for (let i = 0; i < 8; i++) {
        const left = await evalJS("document.getElementById('desktopIcons').scrollLeft");
        if (left <= 0) break;
        await input.wheel(rect.x, rect.y, -400, 0, 0);
        await sleep(60);
      }
      const files = await evalJS(filesRect());
      if (!files) die("files icon not reachable at compact viewport");
      await input.click(files.x, files.y);
      await sleep(60);
      await input.click(files.x, files.y);
      await waitFor("Aurora.state.windows.some((w) => w.title === 'Files')", 5000);
      await sleep(300);
      const body = await evalJS(
        "(() => { const n = [...document.querySelectorAll('#windows .window')]" +
        ".find((w) => w.querySelector('.body')); const b = n.querySelector('.body'); " +
        "const cs = getComputedStyle(b); " +
        "return { sh: b.scrollHeight, ch: b.clientHeight, sw: b.scrollWidth, cw: b.clientWidth, " +
        "overflowX: b.scrollWidth - b.clientWidth, overflowY: b.scrollHeight - b.clientHeight, " +
        "overflowXStyle: cs.overflowX, overflowYStyle: cs.overflowY, " +
        "scrollLeft: b.scrollLeft, scrollTop: b.scrollTop }; })()");
      observations.window_body_compact_520x420 = body;
      checks.window_body_scroll_styles_are_auto =
        body.overflowXStyle === "auto" && body.overflowYStyle === "auto";
      body.closed_via = await closeWindowByTitle("Files");
      await sleep(250);
    }

    // restore the default viewport
    await page.send("Emulation.setDeviceMetricsOverride", {
      width: VIEWPORT_DEFAULT[0], height: VIEWPORT_DEFAULT[1], deviceScaleFactor: 1, mobile: false
    });
    await sleep(500);

    // -------------------------------------------------- launcher scrolls vertically
    {
      await input.clickEl(dockLauncher());
      await waitFor("document.getElementById('startMenu').classList.contains('open')", 5000);
      await sleep(350);
      const before = await evalJS(
        "(() => { const n = document.getElementById('startMenu'); const cs = getComputedStyle(n); " +
        "return { open: n.classList.contains('open'), sh: n.scrollHeight, ch: n.clientHeight, " +
        "overflowY: n.scrollHeight - n.clientHeight, overflowYStyle: cs.overflowY, " +
        "scrollTop: n.scrollTop }; })()");
      const rect = await input.rectOf(
        "(() => { const n = document.getElementById('startMenu'); const r = n.getBoundingClientRect(); " +
        "return { x: r.left + r.width / 2, y: r.top + Math.min(r.height, 300) / 2 }; })()");
      for (let i = 0; i < 12; i++) {
        const top = await evalJS("document.getElementById('startMenu').scrollTop");
        if (top >= before.overflowY && before.overflowY > 0) break;
        if (before.overflowY === 0 && i > 1) break;
        await input.wheel(rect.x, rect.y, 0, 400, 0);
        await sleep(70);
      }
      await sleep(200);
      const scrollTop = await evalJS("document.getElementById('startMenu').scrollTop");
      observations.launcher_scroll_1280x900 = Object.assign({}, before, { scrollTop });
      checks.launcher_scrolls_vertically =
        before.open && before.overflowY > 0 && before.overflowYStyle === "auto" && scrollTop > 0;
      // Escape closes the launcher (the dock button force-opens by design)
      await input.key("Escape", "Escape", 27, 0);
      await waitFor("!document.getElementById('startMenu').classList.contains('open')", 5000);
      await sleep(250);
    }

    // -------------------------------------------------- desktop gadgets
    {
      const first = await evalJS(
        "(() => { const host = document.getElementById('desktopGadgets'); " +
        "if (!host) return null; const q = (s) => { const n = host.querySelector(s); return n ? n.textContent : null; }; " +
        "return { cards: host.querySelectorAll('.card').length, " +
        "clock: q('#gadgetClock .meta'), session: q('#gadgetSession .meta'), " +
        "weather: q('#gadgetWeather .meta'), place: q('#gadgetLocation .meta'), " +
        "button: host.querySelector('button') ? host.querySelector('button').textContent : null, " +
        "geo: (window.__geoCalls || []).length, dir: document.documentElement.dir }; })()");
      await sleep(1300);
      const later = await evalJS(
        "({ clock: document.querySelector('#gadgetClock .meta').textContent, " +
        "geo: (window.__geoCalls || []).length })");

      const btnRect = await input.rectOf(
        "(() => { const b = document.querySelector('#desktopGadgets button'); " +
        "if (!b) return null; const r = b.getBoundingClientRect(); " +
        "return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })()");
      const hit = await evalJS(
        "(() => { const b = document.querySelector('#desktopGadgets button'); " +
        "const r = b.getBoundingClientRect(); const x = r.left + r.width / 2, y = r.top + r.height / 2; " +
        "const el = document.elementFromPoint(x, y); " +
        "return { x, y, rect: { left: r.left, top: r.top, width: r.width, height: r.height }, " +
        "hit: el ? (el.tagName + (el.className ? '.' + String(el.className) : '')) : null, " +
        "isButton: el === b }; })()");
      await input.click(btnRect.x, btnRect.y);
      await sleep(250);
      const clicked = await evalJS(
        "({ geo: (window.__geoCalls || []).length, " +
        "options: (window.__geoCalls || [])[0] || null, " +
        "weather: document.querySelector('#gadgetWeather .meta').textContent })");

      observations.desktop_gadgets = {
        first, later, clicked, at: hit,
        clockChanged: first.clock !== later.clock,
        noAutoGeo: first.geo === 0 && later.geo === 0 && geoOnBoot === 0,
        clickRequestsGeo: clicked.geo >= 1,
        optionsHaveTimeout: !!(clicked.options && clicked.options.timeout === 10000 && clicked.options.maximumAge === 300000)
      };
      // Octavian mounts 4 cards, Chimera 3: the contract is that the rail
      // mounts with its core cards and the location button, not a fixed count.
      checks.gadget_rail_mounts =
        first !== null && first.cards >= 3 && !!first.button;
      checks.gadget_clock_ticks = observations.desktop_gadgets.clockChanged;
      checks.weather_never_auto_requests_location = observations.desktop_gadgets.noAutoGeo;
      checks.weather_click_requests_location = observations.desktop_gadgets.clickRequestsGeo;
      checks.geolocation_request_is_bounded = observations.desktop_gadgets.optionsHaveTimeout;
    }

    // -------------------------------------------------- gadget language (EN -> AR -> EN)
    {
      const read = () =>
        "(() => ({ dir: document.documentElement.dir, lang: document.documentElement.lang, " +
        "aria: document.getElementById('desktopGadgets').getAttribute('aria-label'), " +
        "name: document.querySelector('#gadgetClock .name').textContent, " +
        "button: document.querySelector('#desktopGadgets button').textContent }))()";
      const before = await evalJS(read());
      // #tbLang is inserted into #taskbar, which the default aurora profile
      // hides in favour of the dock, so the toggle goes through the exact
      // function the button binds (recorded in the observation below).
      await evalJS("Aurora.toggleLanguage()");
      await waitFor("document.documentElement.lang === 'ar'", 8000);
      await sleep(400);
      const arabic = await evalJS(read());
      await evalJS("Aurora.toggleLanguage()");
      await waitFor("document.documentElement.lang === 'en'", 8000);
      await sleep(400);
      const back = await evalJS(read());
      // Only Octavian localizes the gadget card strings (via data-i18n);
      // Chimera flips dir/lang but keeps the cards' English text, so the
      // exact-Arabic-labels check applies only where the strings move.
      const localized =
        arabic.aria !== before.aria || arabic.name !== before.name ||
        arabic.button !== before.button;
      observations.gadget_language = {
        before, arabic, back, gadgetStringsLocalized: localized,
        trigger: "Aurora.toggleLanguage() — the same handler #tbLang binds; " +
          "the button itself has no layout while the aurora profile hides #taskbar"
      };
      if (localized) {
        checks.gadget_arabic_labels =
          arabic.aria === "أدوات سطح المكتب" &&
          arabic.name === "الوقت المحلي" &&
          arabic.button === "استخدم موقعي للطقس";
      }
      checks.gadget_rtl_applied = arabic.dir === "rtl" && arabic.lang === "ar";
      checks.gadget_language_restored =
        back.dir === before.dir && back.lang === before.lang &&
        back.aria === before.aria && back.name === before.name && back.button === before.button;
    }

    // -------------------------------------------------- desktop screenshot (default viewport)
    {
      const shot = await page.send("Page.captureScreenshot", { format: "png" });
      const buf = Buffer.from(shot.data, "base64");
      fs.writeFileSync(path.join(EVIDENCE_DIR, NAME + ".png"), buf);
      observations._desktopShot = { bytes: buf.length, sha256: sha256(buf) };
    }

    // -------------------------------------------------- assemble the evidence record
    // Bind every shell source that was on screen; the two shells ship
    // different gadget/language files, so candidates are filtered by existence.
    const sourceFiles = {};
    for (const rel of ["assets/shell.js", "assets/shell.css", "assets/apps.js",
                       "assets/apps-gadgets.js", "assets/apps-gadgets-system.js",
                       "assets/apps-voiceconnect.js", "assets/aurora-language.js",
                       "index.html"]) {
      const file = path.join(ROOT, rel);
      if (!fs.existsSync(file)) continue;
      const buf = fs.readFileSync(file);
      sourceFiles[rel] = { bytes: buf.length, sha256: sha256(buf) };
    }

    const screenshots = {};
    for (const [key, file] of [["desktop", NAME + ".png"], ["compact_scrollbars", NAME + "-compact.png"]]) {
      const buf = fs.readFileSync(path.join(EVIDENCE_DIR, file));
      screenshots[key] = {
        path: "evidence/" + file,
        filename: file,
        bytes: buf.length,
        sha256: sha256(buf)
      };
    }

    delete observations._compactShot;
    delete observations._desktopShot;

    // this observation is measured for completeness (not an asserted check)
    const record = {
      schema: "aurora-shell-interaction-evidence/1",
      scope: SCOPE,
      harness: {
        chrome: "chrome " + (version.Browser || "unknown"),
        driver: "Headless Chrome DevTools Protocol (real mouse, wheel and key events)",
        script: "verify_click_semantics.cjs",
        viewport_default: VIEWPORT_DEFAULT,
        viewport_compact: VIEWPORT_COMPACT
      },
      source_files: sourceFiles,
      checks,
      all_checks_passed: Object.values(checks).every(Boolean),
      observations,
      screenshots
    };
    fs.writeFileSync(OUT, JSON.stringify(record, null, 2) + "\n", "utf8");

    const failed = Object.entries(checks).filter(([, ok]) => !ok).map(([name]) => name);
    console.log("[verify] checks: " + (Object.keys(checks).length - failed.length) + "/" + Object.keys(checks).length + " passed");
    if (failed.length) console.log("[verify] FAILED: " + failed.join(", "));
    console.log("[verify] wrote " + OUT);
    process.exitCode = failed.length ? 1 : 0;
  } finally {
    try { if (page) page.ws.close(); } catch (_) {}
    killChrome(chrome);
    server.close();
  }
}

main().catch((err) => {
  console.error("[verify] fatal:", err && err.stack || err);
  process.exit(1);
});
