(()=>{'use strict';
const dict={
'Koronos Desktop':'سطح مكتب كورونوس','Desktop':'سطح المكتب','Choose desktop profile':'اختر نمط سطح المكتب',
'Applications':'التطبيقات','System Manager':'مدير النظام','Desktop Settings':'إعدادات سطح المكتب',
'Mobile Flash Tool':'أداة تفليش الهاتف','Files':'الملفات','Browser':'المتصفح','Terminal':'الطرفية',
'File Manager':'مدير الملفات','Web Browser':'متصفح الويب','VoiceConnect':'الاتصال الصوتي',
'Appearance':'المظهر','Large icons':'أيقونات كبيرة','Small icons':'أيقونات صغيرة','Icon size':'حجم الأيقونة',
'Window opacity':'شفافية النافذة','Interface direction':'اتجاه الواجهة','Automatic':'تلقائي',
'Left to right':'من اليسار إلى اليمين','Right to left':'من اليمين إلى اليسار',
'Wallpaper':'خلفية الشاشة','Use an image from your device':'استخدم صورة من جهازك',
'Preview session · native Koronos compositor not connected':'جلسة معاينة · لم يتم توصيل مدير نوافذ كورونوس الأصلي',
'Process controls':'عناصر التحكم بالعمليات','Stop, restart and terminate actions are disabled until a trusted native process service is connected.':'إجراءات الإيقاف وإعادة التشغيل والإنهاء معطلة حتى توصيل خدمة عمليات أصلية موثوقة.',
'System Manager · backend adapter status: unavailable in this preview.':'مدير النظام · موائم النظام الخلفي غير متاح في هذه المعاينة.',
'Recovery/terminal backend is not connected. This preview will not fake command execution.':'لم يتم توصيل نظام الطرفية/الاسترداد. لن تحاكي هذه المعاينة تنفيذ الأوامر.',
'Web browser launcher placeholder. A browser package and secure URL-opening service must be installed.':'عنصر تشغيل المتصفح تجريبي. يجب تثبيت حزمة متصفح وخدمة آمنة لفتح الروابط.',
'File manager backend is not connected. No host files are exposed by this preview.':'لم يتم توصيل مدير الملفات. لا تعرض هذه المعاينة ملفات الجهاز المضيف.',
'English':'English','العربية':'العربية'
};
const reverse=Object.fromEntries(Object.entries(dict).map(([a,b])=>[b,a]));
function apply(lang,persist=true){lang=lang==='ar'?'ar':'en';const root=document.documentElement;root.lang=lang;document.documentElement.dir=lang==='ar'?'rtl':'ltr';const map=lang==='ar'?dict:reverse;
const walk=node=>{const w=document.createTreeWalker(node,NodeFilter.SHOW_TEXT);while(w.nextNode()){const n=w.currentNode,k=n.nodeValue.trim();if(map[k])n.nodeValue=n.nodeValue.replace(k,map[k]);}
node.querySelectorAll?.('[title],[aria-label],[placeholder]').forEach(el=>['title','aria-label','placeholder'].forEach(a=>{const v=el.getAttribute(a);if(v&&map[v])el.setAttribute(a,map[v]);}));};
walk(document.body);if(persist)try{localStorage.setItem('koronos.uiLanguage',lang)}catch(_){}
const sel=document.querySelector('#ui-language');if(sel)sel.value=lang;document.dispatchEvent(new CustomEvent('koronos:languagechange',{detail:{language:lang,direction:root.dir}}));}
function boot(){let lang='en';try{lang=localStorage.getItem('koronos.uiLanguage')||((navigator.language||'').toLowerCase().startsWith('ar')?'ar':'en')}catch(_){}
const nav=document.querySelector('.topbar nav');if(nav&&!document.querySelector('#ui-language')){const label=document.createElement('label');label.className='language-picker';label.textContent='Language / اللغة ';const select=document.createElement('select');select.id='ui-language';select.setAttribute('aria-label','Desktop language');[['en','English'],['ar','العربية']].forEach(([v,t])=>{const o=document.createElement('option');o.value=v;o.textContent=t;select.append(o)});select.addEventListener('change',()=>apply(select.value));label.append(select);nav.append(label);}
apply(lang,false);new MutationObserver(records=>{const map=document.documentElement.lang==='ar'?dict:reverse;for(const r of records)for(const n of r.addedNodes)if(n.nodeType===1){const w=document.createTreeWalker(n,NodeFilter.SHOW_TEXT);while(w.nextNode()){const k=w.currentNode.nodeValue.trim();if(map[k])w.currentNode.nodeValue=w.currentNode.nodeValue.replace(k,map[k]);}}}).observe(document.body,{childList:true,subtree:true});
// Global language shortcut: Alt+Shift+L.
document.addEventListener('keydown',e=>{if(e.altKey&&e.shiftKey&&e.code==='KeyL'){e.preventDefault();apply(document.documentElement.lang==='ar'?'en':'ar')}});}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',boot,{once:true});else boot();
window.KoronosI18n={setLanguage:apply};
})();