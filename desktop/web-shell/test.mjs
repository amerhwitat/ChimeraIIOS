import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const html=readFileSync('desktop/web-shell/index.html','utf8');
const js=readFileSync('desktop/web-shell/shell.js','utf8');
const css=readFileSync('desktop/web-shell/shell.css','utf8');

test('six desktop identities are selectable',()=>{for(const [id,label] of [['chimera','ChimeraIIOS'],['octavian','OctavianOS'],['aurora','Aurora'],['koronos','Koronos'],['nova','Nova'],['mobile','Mobile OS']]){assert.ok(html.includes('value="'+id+'"'));assert.ok(html.includes(label));}});
test('mobile upgrade app has a dedicated shortcut glyph and GUI entry',()=>{assert.ok(js.includes("flash:'📱'"));assert.ok(js.includes('mobile-flash.html'));});
test('profile selection persists and applies',()=>{assert.ok(js.includes('function setProfile(id)'));assert.ok(js.includes('localStorage.setItem(profileKey'));});
test('shortcut collection and drag binding use the querySelectorAll helper',()=>{assert.ok(js.includes("$$('.shortcut').forEach(bindIconDrag)"));assert.ok(js.includes("$$('.shortcut',$('#icons'))"));assert.ok(!js.includes("$$$$('.shortcut')"));});
test('each profile has a responsive taskbar style',()=>{for(const id of ['chimera','octavian','aurora','koronos','nova','mobile'])assert.ok(css.includes('data-profile="'+id+'"'));});
test('icon size controls affect rendered glyphs and scale',()=>{assert.ok(css.includes('font-size:var(--icon-size'));assert.ok(js.includes("'--icon-size'"));assert.ok(js.includes("'--scale'"));});
test('desktop and windows expose horizontal and vertical scrolling',()=>{assert.ok(css.includes('#windows{overflow:auto;overflow-x:auto;overflow-y:auto;'));assert.ok(css.includes('.window{overflow:auto;overflow-x:auto;overflow-y:auto;'));});
test('settings bind all controls through NodeList collections',()=>{assert.ok(js.includes("$$('[data-view]',root).forEach"));assert.ok(js.includes("$$('[data-setting]',root).forEach"));});
test('large, small and continuous icon resizing are wired',()=>{assert.ok(js.includes("?'42px':'18px'"));assert.ok(js.includes("27*Number(v)"));assert.ok(js.includes('e.ctrlKey'));assert.ok(js.includes('e.deltaY<0'));assert.ok(js.includes("e.key==='+'"));});
test('single, double and triple shortcut clicks have defined precedence',()=>{assert.ok(js.includes('if(e.detail===1){shortcutClickCount=1;'));assert.ok(js.includes('if(e.detail===2){shortcutClickCount=2;shortcutClickTimer=setTimeout'));assert.ok(js.includes("if(e.detail>=3){shortcutClickCount=0;shortcutClickTimer=null;app('settings');return}"));assert.ok(js.includes('clearTimeout(shortcutClickTimer)'));});
test('only one Ctrl-wheel handler and two keyboard handlers are registered',()=>{assert.equal(js.split("document.addEventListener('wheel'").length-1,1);assert.equal(js.split("document.addEventListener('keydown'").length-1,2);});

test('window title can be dragged to the desktop as an app shortcut',()=>{assert.ok(js.includes("title.className='window-shortcut'"));assert.ok(js.includes("title.draggable=true"));assert.ok(js.includes("e.dataTransfer.effectAllowed='copy'"));assert.ok(css.includes('.window header .window-shortcut{cursor:grab'));});

test('icon sizing also scales application launcher icons',()=>{assert.ok(js.includes("'--launcher-icon-size'"));assert.ok(css.includes('#launcher .appgrid button{font-size:var(--launcher-icon-size'));});
test('wallpaper picker accepts validated local image files',()=>{assert.ok(js.includes('data-setting=\"wallpaper-file\"'));assert.ok(js.includes('URL.createObjectURL(file)'));assert.ok(js.includes('file.size>8*1024*1024'));assert.ok(js.includes('URL.revokeObjectURL(wallpaperObjectUrl)'));});
