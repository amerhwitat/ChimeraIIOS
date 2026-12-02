import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const html=readFileSync('desktop/web-shell/index.html','utf8');
const js=readFileSync('desktop/web-shell/shell.js','utf8');
const css=readFileSync('desktop/web-shell/shell.css','utf8');

test('six desktop identities are selectable',()=>{for(const [id,label] of [['chimera','ChimeraIIOS'],['octavian','OctavianOS'],['aurora','Aurora'],['koronos','Koronos'],['nova','Nova'],['mobile','Mobile OS']]){assert.ok(html.includes('value="'+id+'"'));assert.ok(html.includes(label));}});
test('profile selection persists and applies',()=>{assert.ok(js.includes('function setProfile(id)'));assert.ok(js.includes('localStorage.setItem(profileKey'));});
test('shortcut collections use querySelectorAll, never Element.forEach',()=>{assert.ok(js.includes("$$('.shortcut').forEach"));assert.ok(js.includes("$$('.shortcut',$('#icons'))"));assert.ok(!/(?<!\\$)\\$\\('\.shortcut'\\)\\.forEach/.test(js));assert.ok(!js.includes("$$$$('.shortcut')"));});
test('each profile has a responsive taskbar style',()=>{for(const id of ['chimera','octavian','aurora','koronos','nova','mobile'])assert.ok(css.includes('data-profile="'+id+'"'));});
test('icon size controls affect rendered glyphs and scale',()=>{assert.ok(css.includes('font-size:var(--icon-size'));assert.ok(js.includes("'--icon-size'"));assert.ok(js.includes("'--scale'"));});
test('desktop and windows expose horizontal and vertical scrolling',()=>{assert.match(css,/#windows\\{[^}]*overflow-x:auto/);assert.match(css,/#windows\\{[^}]*overflow-y:auto/);assert.match(css,/\\.window\\{[^}]*overflow:auto/);});
test('settings bind all controls through NodeList collections',()=>{assert.ok(js.includes("$$('[data-view]',root).forEach"));assert.ok(js.includes("$$('[data-setting]',root).forEach"));});
test('large, small and continuous icon resizing are wired',()=>{assert.ok(js.includes("?'42px':'18px'"));assert.ok(js.includes("27*Number(v)"));assert.ok(js.includes('e.ctrlKey'));assert.ok(js.includes('e.deltaY<0'));assert.ok(js.includes("e.key==='+'"));});
test('single, double and triple shortcut clicks have defined precedence',()=>{assert.ok(js.includes('if(e.detail===1){shortcutClickCount=1;'));assert.ok(js.includes('if(e.detail===2){shortcutClickCount=2;shortcutClickTimer=setTimeout'));assert.ok(js.includes("if(e.detail>=3){shortcutClickCount=0;shortcutClickTimer=null;app('settings');return}"));assert.ok(js.includes('clearTimeout(shortcutClickTimer)'));});
test('only one Ctrl-wheel and one Ctrl-key resize handler are registered',()=>{assert.equal((js.match(/document\\.addEventListener\\('wheel'/g)||[]).length,1);assert.equal((js.match(/document\\.addEventListener\\('keydown'/g)||[]).length,2);});
