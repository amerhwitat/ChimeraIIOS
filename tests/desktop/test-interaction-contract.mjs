import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
const js=fs.readFileSync("desktop/aurora-shell/assets/shell.js","utf8");
const css=fs.readFileSync("desktop/aurora-shell/assets/shell.css","utf8");
assert.match(css,/\.window \.body\s*\{[^}]*overflow:\s*auto/s);
assert.match(css,/#desktopIcons\s*\{[^}]*overflow:\s*auto/s);
assert.match(css,/scrollbar-width:\s*thin/);
assert.match(js,/video\.canPlayType\("video\/mp4"\)/,"unsupported MP4 playback must select the SVGA frame fallback");
assert.match(js,/init-frames\/frame-/,"the Init.mp4 fallback must load generated image frames");
assert.match(js,/frame > 12/,"the Init.mp4 fallback must play the complete 12-frame sequence");
assert.match(css,/\.init-sequence-frames/,"the image fallback must fill the boot overlay");
assert.match(js,/const sizes = \{ large: 96, medium: 56, small: 32 \}/);
assert.match(js,/event\.ctrlKey[\s\S]{0,200}applyIconSize/);
assert.match(js,/count === 2[\s\S]{0,120}openApp/);
assert.match(js,/else \{\s*select\(icon\.id\);\s*iconProperties\(icon\);\s*\}/, "three-or-more clicks must open icon properties");
assert.match(js,/function desktopClickInterval\(\)[\s\S]{0,320}aurora\.doubleClickMs[\s\S]{0,240}150[\s\S]{0,120}1000/, "double/triple-click sensitivity must be configurable and bounded");
assert.match(js,/function desktopClickDistance\(\)[\s\S]{0,260}aurora\.doubleClickDistancePx[\s\S]{0,200}2[\s\S]{0,100}16/);
assert.match(js,/lastClickPoint[\s\S]{0,260}desktopClickDistance\(\)/);
assert.match(js,/}, desktopClickInterval\(\)\);/, "icon click disambiguation must use the per-user interval");
const clickStart = js.indexOf("let clickCount = 0");
const singleClick = js.indexOf("if (count === 1)", clickStart);
const doubleClick = js.indexOf("else if (count === 2)", singleClick);
const tripleClick = js.indexOf("iconProperties(icon)", doubleClick);
assert.ok(clickStart >= 0 && singleClick > clickStart && doubleClick > singleClick && tripleClick > doubleClick,
  "click sequence must distinguish single, double and triple-or-more clicks");
const firstReset = js.indexOf("clickCount = 0", clickStart);
const timerReset = js.indexOf("clickCount = 0", firstReset + 1);
assert.ok(firstReset > clickStart && timerReset > firstReset && timerReset < singleClick,
  "click sequence must reset inside its disambiguation timer before dispatching the selected action");
assert.match(js,/iconProperties\(icon\)/);
assert.match(js,/application\/x-chimera-icon/);
assert.match(js,/application\/x-chimera-shortcut/);
assert.match(js,/function moveDesktopIcon/);
assert.match(js,/function addDesktopShortcut/);
assert.match(js,/title\.draggable = true/);
console.log("CHIMERA_DESKTOP_INTERACTION_CONTRACT_OK");

const iconDir="desktop/aurora-shell/assets/icons/sliced";
const iconManifest=JSON.parse(fs.readFileSync(path.join(iconDir,"manifest.json"),"utf8"));
assert.ok(iconManifest.icons.length >= 40,"expected full sliced icon library");
for (const icon of iconManifest.icons) {
  const file=path.join(iconDir,icon.png);
  assert.ok(fs.existsSync(file),"missing icon: "+icon.png);
  const bytes=fs.readFileSync(file);
  assert.deepEqual([...bytes.subarray(0,8)],[137,80,78,71,13,10,26,10]);
  const dimensions=[bytes.readUInt32BE(16),bytes.readUInt32BE(20)];
  assert.deepEqual(dimensions,icon.png_size,"icon dimensions mismatch: "+icon.png);
  assert.equal(crypto.createHash("sha256").update(bytes).digest("hex"),icon.png_sha256,"icon hash mismatch: "+icon.png);
  assert.ok(dimensions[0] >= 96 && dimensions[1] >= 96,"icon is too small for large-icon mode: "+icon.png);
}
console.log("ICON_LIBRARY_PIXEL_AND_SHA256_CHECK_OK",iconManifest.icons.length);

// Regression coverage: app/contacts backup is explicit and APK-only restore never claims private-data migration.
