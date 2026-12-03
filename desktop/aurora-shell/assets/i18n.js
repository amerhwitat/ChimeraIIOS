/* Arabic/English runtime locale switch for the Aurora shell. */
(function () {
  "use strict";
  const strings = {
    "File":"ملف","Edit":"تحرير","View":"عرض","Go":"انتقال","Window":"نافذة","Help":"مساعدة",
    "Applications":"التطبيقات","Panels":"اللوحات","Windows":"النوافذ","Launcher":"مشغّل التطبيقات",
    "Start":"ابدأ","Search":"بحث","Network":"الشبكة","Taskbar":"شريط المهام",
    "Search apps, panels and settings…":"ابحث عن التطبيقات واللوحات والإعدادات…",
    "Files":"الملفات","Browser":"المتصفح","Web Browser":"متصفح الويب","Terminal":"الطرفية","Settings":"الإعدادات","System Panel":"لوحة النظام","System Manager":"مدير النظام","Desktop":"سطح المكتب","Desktop Settings":"إعدادات سطح المكتب",
    "Media Deck":"مركز الوسائط","App Center":"مركز التطبيقات","About":"حول","Documentation":"التوثيق",
    "Network Applications":"تطبيقات الشبكة","VoiceConnect":"الاتصال الصوتي",
    "Right-click the desktop for properties and settings":"انقر بزر الفأرة الأيمن على سطح المكتب للخصائص والإعدادات",
    "Taskbar flipped to vertical":"تم تحويل شريط المهام إلى عمودي",
    "Taskbar flipped to horizontal":"تم تحويل شريط المهام إلى أفقي"
  };
  const reverse = Object.fromEntries(Object.entries(strings).map(([en, ar]) => [ar, en]));
  const map = {ar: strings, en: reverse};
  function translateTree(root, language) {
    const dict = map[language] || {};
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    for (const node of nodes) {
      const key = node.nodeValue.trim();
      if (dict[key]) node.nodeValue = node.nodeValue.replace(key, dict[key]);
    }
    root.querySelectorAll?.("[title],[aria-label],[placeholder]").forEach((node) => {
      for (const attr of ["title", "aria-label", "placeholder"]) {
        const value = node.getAttribute(attr);
        if (value && dict[value]) node.setAttribute(attr, dict[value]);
      }
    });
  }
  function installBidiRules() {\n    if (document.getElementById('aurora-bidi-isolation')) return;\n    const style = document.createElement('style'); style.id = 'aurora-bidi-isolation';\n    style.textContent = '[dir=rtl] :is(code,pre,kbd,samp,.technical-value,[data-bidi=ltr]){direction:ltr;unicode-bidi:isolate;text-align:left}[dir=rtl] :is(input[type=url],input[type=email],input[data-bidi=ltr]){direction:ltr;unicode-bidi:isolate;text-align:left}bdi{unicode-bidi:isolate}';\n    document.head.append(style);\n  }\n  function setLanguage(language, persist) {
    language = language === "ar" ? "ar" : "en";
    const root = document.documentElement;
    root.lang = language === "ar" ? "ar" : "en";
    root.dir = language === "ar" ? "rtl" : "ltr";
    root.dataset.language = language;\n    installBidiRules();
    if (persist !== false) {
      try { localStorage.setItem("aurora.uiLanguage", language); localStorage.setItem("aurora.direction", root.dir); } catch (_) {}
    }
    translateTree(document.body, language);
    document.dispatchEvent(new CustomEvent("aurora:languagechange", {detail:{language, direction:root.dir}}));
    return language;
  }
  function installSelector() {
    const bar = document.querySelector("#taskbar");
    if (!bar || document.querySelector("#tbLanguage")) return;
    const wrap = document.createElement("div");
    wrap.className = "tb-group tb-language";
    const select = document.createElement("select");
    select.id = "tbLanguage";
    select.className = "tb-language-select";
    select.setAttribute("aria-label", "Desktop language");
    select.title = "Desktop language / لغة سطح المكتب";
    for (const [value, label] of [["en","English"],["ar","العربية"]]) {
      const option = document.createElement("option"); option.value = value; option.textContent = label; select.append(option);
    }
    select.value = document.documentElement.lang === "ar" ? "ar" : "en";
    select.addEventListener("change", () => setLanguage(select.value, true));
    wrap.append(select);
    const right = bar.querySelector(".tb-right");
    (right || bar).prepend(wrap);
  }
  function boot() {
    let saved = "en";
    try { saved = localStorage.getItem("aurora.uiLanguage") || ((navigator.language || "").toLowerCase().startsWith("ar") ? "ar" : "en"); } catch (_) {}
    setLanguage(saved, false);
    installSelector();
    document.addEventListener("aurora:ready", installSelector);
    document.addEventListener("aurora:languagechange", (event) => {
      const select = document.querySelector("#tbLanguage");
      if (select) select.value = event.detail.language;
    });
    // Global language shortcut: Alt+Shift+L.
    document.addEventListener("keydown", (event) => {
      if (event.altKey && event.shiftKey && event.code === "KeyL") {
        event.preventDefault();
        setLanguage(document.documentElement.lang === "ar" ? "en" : "ar", true);
        const select = document.querySelector("#tbLanguage"); if (select) select.value = document.documentElement.lang;
      }
    });
    new MutationObserver((records) => {
      const lang = document.documentElement.lang === "ar" ? "ar" : "en";
      for (const record of records) for (const node of record.addedNodes) if (node.nodeType === 1) translateTree(node, lang);
    }).observe(document.body, {childList:true,subtree:true});
  }
  window.ChimeraI18n = {setLanguage, boot, installBidiRules};
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot, {once:true}); else boot();
})();