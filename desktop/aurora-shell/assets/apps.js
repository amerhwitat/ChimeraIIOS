/* Core applications for the Aurora desktop shell. */
(function () {
  "use strict";
  const A = window.Aurora;
  const { el, row } = A;

  const SYSTEM_INFO = {
    product: "Aurora Desktop Shell",
    version: "2.0.0",
    shell: "WebKit2GTK kiosk · X11",
    kernel: "Linux 6.12 (live image)",
    native: "Koronos microkernel sources ship in /opt/aurora/repo/kernel (not in the boot path)",
    profiles: "Jasper (Windows 12) · Gates (macOS) · Aurora (Linux 7.x) · Marine (Windows 10)"
  };

  // ------------------------------------------------------------------ Files
  A.registerApp({
    id: "files",
    name: "Files",
    glyph: "🗂",
    render(body) {
      const wrap = el("div", "files");
      const sidebar = el("div", "sidebar");
      const listing = el("div", "listing");
      const places = [
        { name: "Home", path: "/home/live", glyph: "🏠" },
        { name: "Desktop payload", path: "/opt/aurora/desktop", glyph: "🧩" },
        { name: "Artwork", path: "/opt/aurora/wallpapers", glyph: "🖼" },
        { name: "Source snapshot", path: "/opt/aurora/repo", glyph: "📦" },
        { name: "Reports", path: "/opt/aurora/reports", glyph: "📄" },
        { name: "System", path: "/usr/share/backgrounds", glyph: "🖥" }
      ];
      const entries = [
        { name: "desktop", type: "folder", size: "—", modified: "image" },
        { name: "wallpapers", type: "folder", size: "—", modified: "image" },
        { name: "repo", type: "folder", size: "—", modified: "image" },
        { name: "PROJECT.md", type: "file", size: "1.4 KB", modified: "build" },
        { name: "README.txt", type: "file", size: "0.6 KB", modified: "build" },
        { name: "build-report.json", type: "file", size: "12 KB", modified: "build" }
      ];
      places.forEach((place, index) => {
        const entry = el("div", "entry" + (index === 0 ? " active" : ""), place.glyph + "  " + place.name);
        entry.title = place.path;
        entry.addEventListener("click", () => {
          wrap.querySelectorAll(".entry").forEach((node) => node.classList.remove("active"));
          entry.classList.add("active");
        });
        sidebar.appendChild(entry);
      });
      const head = el("div", "row head");
      ["", "Name", "Size", "Modified"].forEach((text) => head.appendChild(el("span", "", text)));
      listing.appendChild(head);
      entries.forEach((item) => {
        const line = el("div", "row");
        line.append(el("span", "", item.type === "folder" ? "📁" : "📄"),
          el("span", "", item.name), el("span", "", item.size), el("span", "", item.modified));
        line.addEventListener("dblclick", () => A.toast("Opening " + item.name + " (image is read-only in this live session)"));
        listing.appendChild(line);
      });
      wrap.append(sidebar, listing);
      body.appendChild(wrap);
    }
  });

  // ------------------------------------------------------------------ Terminal
  A.registerApp({
    id: "terminal",
    name: "Terminal",
    glyph: "⌨",
    render(body) {
      const term = el("div", "term");
      const history = el("div");
      const line = el("div", "line");
      const prompt = el("span", "prompt", "live@aurora:~$ ");
      const input = document.createElement("input");
      input.type = "text";
      input.setAttribute("aria-label", "command");
      line.append(prompt, input);
      term.append(history, line);
      body.appendChild(term);
      setTimeout(() => input.focus(), 60);

      const print = (text) => {
        const out = el("div", "line", text);
        history.appendChild(out);
        term.scrollTop = term.scrollHeight;
      };
      print("Aurora visual terminal — preview commands: help, uname, whoami, date, ls, cat PROJECT, profile, wallpaper, packages, drivers, isa, terminals, commands, clear");
      input.addEventListener("keydown", (event) => {
        event.stopPropagation();
        if (event.key !== "Enter") return;
        const command = input.value.trim();
        input.value = "";
        print("live@aurora:~$ " + command);
        const [name, ...args] = command.split(/\s+/);
        switch (name) {
          case "": break;
          case "help":
            print("help uname whoami date ls cat profile wallpaper packages drivers isa terminals commands clear");
            break;
          case "uname":
            print("Linux aurora 6.12.107-amd64 #1 SMP PREEMPT_DYNAMIC x86_64 GNU/Linux (live image)");
            break;
          case "whoami": print("live (uid 1000, passwordless sudo)"); break;
          case "date": print(new Date().toString()); break;
          case "ls": print("desktop  wallpapers  repo  PROJECT.md  README.txt  build-report.json"); break;
          case "cat": print(args[0] === "PROJECT" ? "See /opt/aurora/PROJECT.md — upstream repo, branch, commit and build date." : "cat: " + (args[0] || "") + ": permission denied (live image)"); break;
          case "profile": print("active desktop profile: " + A.state.profile); break;
          case "wallpaper": print(A.state.wallpaper || "default"); break;
          case "packages": A.openApp("packages"); break;
          case "drivers": A.openApp("drivers"); break;
          case "isa": A.openApp("isa"); break;
          case "commands": A.openApp("commands"); break;
          case "network": A.openApp("nic"); break;
          case "terminals": A.openApp("terminals"); break;
          case "clear": history.replaceChildren(); break;
          default: print(name + ": command not found — try 'help'");
        }
        term.scrollTop = term.scrollHeight;
      });
    }
  });

  // ------------------------------------------------------------------ Settings
  A.registerApp({
    id: "settings",
    name: "Settings",
    glyph: "⚙",
    render(body, ctx) {
      const wrap = el("div", "settings");
      const nav = el("div", "nav");
      const panel = el("div", "panel");
      const sections = ["appearance", "display", "direction", "system", "shortcuts", "about"];
      const labels = { appearance: "Appearance", display: "Display & icons", direction: "Language & direction", system: "System", shortcuts: "Keyboard shortcuts", about: "About" };

      const render = (section) => {
        panel.replaceChildren();
        panel.dataset.section = section;
        if (section === "appearance") {
          panel.appendChild(el("h3", "", "Desktop profile"));
          Object.entries(A.profiles).forEach(([id, profile]) => {
            const card = el("button", "profile-card");
            card.type = "button";
            card.setAttribute("aria-pressed", String(A.state.profile === id));
            let glyph;
            if (profile.image) {
              glyph = document.createElement("img");
              glyph.className = "glyph art";
              glyph.src = profile.image;
              glyph.alt = "";
              glyph.loading = "lazy";
              glyph.decoding = "async";
            } else {
              glyph = el("span", "glyph", profile.glyph || "◉");
            }
            const text = el("span");
            text.append(el("div", "", profile.name), el("div", "p", profile.skin));
            card.append(glyph, text);
            card.addEventListener("click", () => {
              A.applyProfile(id);
              A.toast("Desktop profile: " + profile.name + " (" + profile.skin + ")");
              render("appearance");
            });
            panel.appendChild(card);
          });
          panel.appendChild(el("h3", "", "Wallpaper"));
          const swatches = el("div", "swatches");
          A.state.wallpaperList.forEach((item) => {
            const swatch = el("button", "swatch");
            swatch.type = "button";
            swatch.title = item.name;
            swatch.style.backgroundImage = 'url("' + item.url + '")';
            swatch.setAttribute("aria-pressed", String(A.state.wallpaper === item.url));
            swatch.addEventListener("click", () => { A.applyWallpaper(item.url); A.toast("Wallpaper: " + item.name); render("appearance"); });
            swatches.appendChild(swatch);
          });
          panel.appendChild(swatches);
        } else if (section === "display") {
          panel.appendChild(el("h3", "", "Icon size"));
          const seg = el("div", "seg");
          [44, 56, 68, 80].forEach((size) => {
            const button = el("button", "btn small", size + " px");
            button.type = "button";
            button.setAttribute("aria-pressed", String(A.state.iconSize === size));
            button.addEventListener("click", () => { A.applyIconSize(size); render("display"); });
            seg.appendChild(button);
          });
          panel.appendChild(seg);
          const info = el("div");
          [["Current browser viewport", window.innerWidth + " × " + window.innerHeight],
            ["Screen", window.screen.width + " × " + window.screen.height],
            ["Device pixel ratio", window.devicePixelRatio || 1],
            ["Renderer", "WebKit2GTK (software rendering)"]].forEach(([k, v]) => info.appendChild(row(k, v)));
          panel.appendChild(el("h3", "", "Display & resolution"));
          panel.appendChild(info);
          const modeStatus=el("div","status","Native display modes unavailable in browser preview");
          const modeList=el("div","grid");panel.append(modeStatus,modeList);
          const native=window.ChimeraNative&&window.ChimeraNative.system;
          if(native&&typeof native.listDisplayModes==="function"){
            native.listDisplayModes().then(result=>{
              modeList.replaceChildren();
              (result.modes||[]).forEach(mode=>{
                const button=el("button","btn small",mode.width+" × "+mode.height+(mode.refresh_hz?" @ "+mode.refresh_hz+" Hz":""));
                button.addEventListener("click",async()=>{
                  if(!confirm("Switch display to "+mode.width+" × "+mode.height+"? A timed rollback will be armed."))return;
                  try{const changed=await native.setDisplayMode({modeId:mode.id,rollbackSeconds:15});modeStatus.textContent=changed.message||"Mode changed; confirm on-screen to keep it.";}
                  catch(error){modeStatus.textContent="Mode change failed: "+error.message;}
                });modeList.append(button);
              });
              modeStatus.textContent=(result.modes||[]).length+" compositor/DRM modes discovered";
            }).catch(error=>modeStatus.textContent="Display mode query failed: "+error.message);
          }
        } else if (section === "direction") {
          panel.appendChild(el("h3", "", "Language & text direction"));
          panel.appendChild(el("p", "", "Switch the desktop between English (LTR) and العربية (RTL). The taskbar button mirrors the same choice, and the selection is stored per user."));
          const select = document.createElement("select");
          select.setAttribute("aria-label", "Desktop language");
          [["en", "English (LTR)"], ["ar", "العربية (RTL)"], ["auto", "Automatic from browser"]].forEach(([value, label]) => {
            const option = document.createElement("option"); option.value = value; option.textContent = label; select.appendChild(option);
          });
          select.value = localStorage.getItem("aurora.language") || "auto";
          select.addEventListener("change", () => {
            A.applyLanguage(select.value).then((resolved) => {
              A.toast(resolved === "ar" ? "لغة سطح المكتب: العربية" : "Desktop language: English");
            });
          });
          panel.appendChild(select);
          const taskbarNote = el("p", "sub", "The taskbar language button toggles English and العربية without opening Settings.");
          panel.appendChild(taskbarNote);
        } else if (section === "system") {
          panel.appendChild(el("h3", "", "System"));
          Object.entries(SYSTEM_INFO).forEach(([k, v]) => panel.appendChild(row(k, v)));
          const buttons = el("div");
          buttons.style.display = "flex";
          buttons.style.gap = "8px";
          buttons.style.marginTop = "12px";
          const reset = el("button", "btn", "Reset desktop layout");
          reset.addEventListener("click", () => { A.save("icons", null); location.reload(); });
          const reboot = el("button", "btn danger", "Restart session");
          reboot.addEventListener("click", () => location.reload());
          buttons.append(reset, reboot);
          panel.appendChild(buttons);
        } else if (section === "shortcuts") {
          panel.appendChild(el("h3", "", "Shortcuts for " + A.profiles[A.state.profile].name));
          const family = A.profiles[A.state.profile].family;
          (A.shortcuts[family] || A.shortcuts.linux).forEach(([keys, action]) => panel.appendChild(row(keys, action)));
        } else {
          panel.appendChild(el("h3", "", "Aurora Desktop Shell"));
          panel.appendChild(row("Version", SYSTEM_INFO.version));
          panel.appendChild(row("Licence", "GPL-3.0 (see /opt/aurora/repo/LICENSE)"));
          panel.appendChild(row("Upstream", "github.com/amerhwitat/ChimeraIIOS"));
          panel.appendChild(row("Artwork", A.state.wallpaperList.length + " bundled backgrounds"));
        }
      };

      sections.forEach((section, index) => {
        const button = el("button", "", labels[section]);
        button.type = "button";
        if (index === 0) button.classList.add("active");
        button.addEventListener("click", () => {
          nav.querySelectorAll("button").forEach((node) => node.classList.remove("active"));
          button.classList.add("active");
          render(section);
        });
        nav.appendChild(button);
      });
      wrap.append(nav, panel);
      body.appendChild(wrap);

      const start = (ctx && ctx.opts && ctx.opts.section) || "appearance";
      render(start);
    }
  });

  // ------------------------------------------------------------------ System panel
  A.registerApp({
    id: "system",
    name: "System Panel",
    glyph: "📊",
    render(body) {
      const wrap = el("div", "settings");
      const nav = el("div", "nav");
      const panel = el("div", "panel");
      panel.appendChild(el("h3", "", "Runtime status"));
      panel.appendChild(row("Kernel", "Linux 6.12.107-amd64 (live)"));
      panel.appendChild(row("Native microkernel", "Koronos sources present, not in boot path"));
      panel.appendChild(row("Session", "aurora-session.service (systemd)"));
      panel.appendChild(row("Display server", "X11 · software rendering"));
      panel.appendChild(row("Profile", A.profiles[A.state.profile].name));
      panel.appendChild(row("Bundled apps", A.state.apps.length));
      panel.appendChild(row("Network panels", A.state.panels.length));
      nav.appendChild(el("div", "entry active", "Overview"));
      const actions=el("div","toolbar");
      [["Trusted Node Fabric","nodes"],["Environment Variables","environment"],["Registry Settings","registry"]].forEach(([label,id])=>{
        const button=el("button","btn",label);button.type="button";button.addEventListener("click",()=>A.openApp(id));actions.appendChild(button);
      });
      panel.appendChild(actions);
      wrap.append(nav, panel);
      body.appendChild(wrap);
    }
  });

  // ------------------------------------------------------------------ Media deck
  A.registerApp({
    id: "media",
    name: "Media Deck",
    glyph: "🎬",
    render(body) {
      const wrap = el("div", "content");
      wrap.appendChild(el("h3", "", "Media Deck"));
      wrap.appendChild(el("p", "", "Playback surface for the project's Init.mp4 boot film and bundled artwork. The live image stages Init.mp4 as the authoritative media source."));
      const bar = el("div");
      bar.style.display = "flex";
      bar.style.gap = "8px";
      bar.style.marginTop = "12px";
      const play = el("button", "btn primary", "▶ Play Intro film");
      play.addEventListener("click", () => A.toast("Init.mp4 is staged read-only in the image media directory"));
      const gallery = el("button", "btn", "Open wallpaper folder");
      gallery.addEventListener("click", () => A.openApp("files"));
      bar.append(play, gallery);
      wrap.appendChild(bar);
      body.appendChild(wrap);
    }
  });

  // ------------------------------------------------------------------ App center
  A.registerApp({
    id: "store",
    name: "App Center",
    glyph: "🛍",
    render(body) {
      const grid = el("div", "na");
      const toolbar = el("div", "toolbar");
      toolbar.appendChild(el("strong", "", "Installed applications and panels"));
      const area = el("div", "grid");
      A.state.apps.filter((app) => app.id !== "store").forEach((app) => {
        const card = el("button", "card");
        card.type = "button";
        const glyph = el("span", "glyph", app.glyph || "▣");
        const text = el("span");
        text.append(el("div", "name", app.name), el("div", "meta", "local · preinstalled"));
        card.append(glyph, text);
        card.addEventListener("click", () => A.openApp(app.id, { forceNew: true }));
        area.appendChild(card);
      });
      A.state.panels.forEach((panel) => {
        const card = el("button", "card");
        card.type = "button";
        const glyph = el("span", "glyph", panel.glyph || "▤");
        const text = el("span");
        text.append(el("div", "name", panel.name), el("div", "meta", "panel · network"));
        card.append(glyph, text);
        card.addEventListener("click", () => A.openApp("network", { panel: panel.id, title: panel.name }));
        area.appendChild(card);
      });
      grid.append(toolbar, area, el("div", "status", "Everything listed is bundled with the image; no store downloads are required."));
      body.appendChild(grid);
    }
  });


  // ------------------------------------------------------------------ Environment profile editor
  A.registerApp({
    id:"environment",name:"Environment Variables",glyph:"⌘",
    render(body){
      const wrap=el("div","content");wrap.appendChild(el("h3","","User environment profile"));
      wrap.appendChild(el("p","","Only allowlisted login-session variables are editable. Changes are persisted for future login sessions; they do not rewrite the current process environment."));
      const status=el("div","status","Connecting to native System Manager…");wrap.appendChild(status);
      const form=el("form","toolbar"),key=document.createElement("select"),value=document.createElement("input");
      key.setAttribute("aria-label","Environment variable");value.placeholder="Value";value.maxLength=512;
      const save=el("button","btn primary","Save variable");save.type="submit";form.append(key,value,save);
      const rows=el("div","grid");wrap.append(form,rows);body.replaceChildren(wrap);
      let allowed=[];
      const apiBase=window.CHIMERA_SYSTEM_MANAGER_API||"/api/system";
      const load=async()=>{try{const r=await fetch(apiBase+"/environment",{credentials:"include"});if(!r.ok)throw new Error("HTTP "+r.status);const d=await r.json();allowed=d.allowed_keys||[];key.replaceChildren();allowed.forEach(k=>{const o=document.createElement("option");o.value=k;o.textContent=k;key.append(o);});rows.replaceChildren();Object.entries((d.profile||{}).variables||{}).forEach(([k,v])=>rows.appendChild(row(k,v)));status.textContent="Native environment profile · applies to new user sessions";}catch(e){status.textContent="Native System Manager unavailable: "+e.message;}};
      form.addEventListener("submit",async e=>{e.preventDefault();try{const r=await fetch(apiBase+"/environment",{method:"POST",credentials:"include",headers:{"Content-Type":"application/json"},body:JSON.stringify({key:key.value,value:value.value})});if(!r.ok)throw new Error("HTTP "+r.status);status.textContent="Saved for new sessions";await load();}catch(err){status.textContent="Not saved: "+err.message;}});
      load();
    }
  });

  // ------------------------------------------------------------------ Hive registry editor
  A.registerApp({
    id:"registry",name:"Registry Settings",glyph:"▤",
    render(body){
      const wrap=el("div","content");wrap.appendChild(el("h3","","Hive Registry"));
      wrap.appendChild(el("p","","This is Chimera's native Hive key/value database, not a binary Windows regf hive editor. Only settings/ and user/ namespaces can be modified here."));
      const status=el("div","status","Connecting to Hive…");wrap.appendChild(status);
      const form=el("form","toolbar"),key=document.createElement("input"),value=document.createElement("input");
      key.placeholder="settings/system.theme";value.placeholder="Value";key.required=true;value.required=true;
      const save=el("button","btn primary","Save key");save.type="submit";form.append(key,value,save);
      const rows=el("div","grid");wrap.append(form,rows);body.replaceChildren(wrap);
      const apiBase=window.CHIMERA_SYSTEM_MANAGER_API||"/api/system";
      const load=async()=>{try{const r=await fetch(apiBase+"/registry",{credentials:"include"});const d=await r.json();if(!r.ok)throw new Error(d.error||("HTTP "+r.status));rows.replaceChildren();(d.entries||[]).forEach(x=>rows.appendChild(row(x.key,x.value)));status.textContent="Hive registry connected · "+(d.entries||[]).length+" entries";}catch(e){status.textContent="Hive backend unavailable or read-only: "+e.message;}};
      form.addEventListener("submit",async e=>{e.preventDefault();try{const r=await fetch(apiBase+"/registry",{method:"POST",credentials:"include",headers:{"Content-Type":"application/json"},body:JSON.stringify({key:key.value,value:value.value})});const d=await r.json();if(!r.ok)throw new Error(d.error||("HTTP "+r.status));status.textContent="Registry key saved";await load();}catch(err){status.textContent="Registry update failed: "+err.message;}});
      load();
    }
  });

  // ------------------------------------------------------------------ About / docs
  A.registerApp({
    id: "about",
    name: "About",
    glyph: "ℹ",
    render(body) {
      const wrap = el("div", "content");
      wrap.appendChild(el("h3", "", "Aurora Desktop · Chimera II OS / OctavianOS"));
      Object.entries(SYSTEM_INFO).forEach(([k, v]) => wrap.appendChild(row(k, v)));
      wrap.appendChild(row("Scope", "Linux live image with the project's userland; native Koronos boot remains gated"));
      body.appendChild(wrap);
    }
  });

  A.registerApp({
    id: "docs",
    name: "Documentation",
    glyph: "📘",
    render(body) {
      const wrap = el("div", "content");
      wrap.appendChild(el("h3", "", "Documentation"));
      ["README.txt", "PROJECT.md", "live-image/README.md", "userspace/README.md", "kernel/README.md"].forEach((name) => {
        wrap.appendChild(row(name, "/opt/aurora/repo/" + name));
      });
      wrap.appendChild(el("p", "", "The verbatim source snapshot ships with the image, so documentation stays readable offline."));
      body.appendChild(wrap);
    }
  });
  A.registerApp({id:"packages",name:"Package Manager Center",glyph:"📦",render(body){
    const wrap=el("div","content"); wrap.append(el("h3","","Package Manager Center"));
    wrap.append(el("p","","Native package operations use chimera-pkg and the packaged Tk panel. This browser view is catalog-only."));
    const status=el("div","status","Loading provider catalog…"); const list=el("div","grid");
    const command="python3 /usr/share/chimera/aurora/package_manager_panel.py";
    const copy=el("button","btn","Copy native panel command"); copy.addEventListener("click",()=>{if(navigator.clipboard)navigator.clipboard.writeText(command).then(()=>A.toast("Command copied")).catch(()=>A.toast(command));else A.toast(command);});
    wrap.append(status,copy,list); body.appendChild(wrap);
    fetch("../../repo/appcenter/catalog/package-managers.json").then(r=>{if(!r.ok)throw new Error("HTTP "+r.status);return r.json();}).then(data=>{(data.providers||[]).forEach(p=>{const card=el("div","card");card.append(el("strong","name",p.name),el("div","meta",p.family+" · "+p.availability));list.appendChild(card);});status.textContent=(data.providers||[]).length+" provider definitions · native bridge detects availability";}).catch(e=>{status.textContent="Provider catalog unavailable: "+e.message;});
  }});
  A.registerApp({id:"drivers",name:"Drivers & Hardware",glyph:"🧩",render(body){
    const wrap=el("div","content"); wrap.append(el("h3","","Hardware & Driver Manager"));
    wrap.append(el("p","","Hardware support is device- and kernel-specific. A device is supported only after its PCI/USB ID, bound driver, firmware and functional probe are recorded."));
    const status=el("div","status","Loading driver policy…"); const pages=el("div","grid");
    const command="sudo /usr/bin/chimera-driver-manager inventory";
    const copy=el("button","btn","Copy native inventory command"); copy.addEventListener("click",()=>{if(navigator.clipboard)navigator.clipboard.writeText(command).then(()=>A.toast("Command copied")).catch(()=>A.toast(command));else A.toast(command);});
    wrap.append(status,copy,pages); body.appendChild(wrap);
    fetch("../../repo/desktop/aurora/driver_panel.json").then(r=>{if(!r.ok)throw new Error("HTTP "+r.status);return r.json();}).then(data=>{(data.pages||[]).forEach(name=>pages.appendChild(el("div","card",name)));status.textContent="Policy loaded · hardware scan has not run in this browser preview";}).catch(e=>{status.textContent="Driver policy unavailable: "+e.message;});
  }});
  A.registerApp({id:"isa",name:"ISA Explorer",glyph:"⚙",render(body){
    const wrap=el("div","content"); wrap.append(el("h3","","Universal ISA Catalog"));
    const status=el("div","status","Loading ISA catalog…"); const list=el("div","grid");
    wrap.append(status,list,el("p","status","Catalog presence does not imply encoder, decoder, simulator, compiler or native CPU execution support.")); body.appendChild(wrap);
    fetch("../../repo/isa/isa_database.json").then(r=>{if(!r.ok)throw new Error("HTTP "+r.status);return r.json();}).then(data=>{const rows=Array.isArray(data.architectures)?data.architectures:[];const forms=rows.reduce((n,row)=>n+(Number(row[7])||0),0);status.textContent=rows.length+" architecture rows · "+forms+" listed forms · "+(data.version||"unknown");rows.forEach(row=>{const card=el("div","card");card.append(el("strong","name",String(row[0])),el("div","meta",String(row[2]||row[1])+" · "+String(row[4])+" · "+(Number(row[7])||0)+" forms"));list.appendChild(card);});}).catch(e=>{status.textContent="ISA catalog unavailable: "+e.message;});
  }});
  A.registerPanel({id:"packages",name:"Package Manager Center",glyph:"📦",app:"packages",category:"system"});
  A.registerPanel({id:"drivers",name:"Drivers & Hardware",glyph:"🧩",app:"drivers",category:"system"});
  A.registerPanel({id:"isa",name:"ISA Explorer",glyph:"⚙",app:"isa",category:"developer"});

  A.registerApp({id:"terminals",name:"Aurora Terminals",glyph:"⌨",render(body){
    const wrap=el("div","content"); wrap.append(el("h3","","Aurora Terminals"));
    const status=el("div","status","Loading terminal registry…"); const list=el("div","grid"); wrap.append(status,list); body.appendChild(wrap);
    fetch("../../repo/aurora/terminals/registry.json").then(r=>{if(!r.ok)throw new Error("HTTP "+r.status);return r.json();}).then(data=>{const entries=data.entries||[];entries.forEach(item=>{const card=el("div","card");card.append(el("strong","name",item.name),el("div","meta",item.display+" · "+item.build));list.appendChild(card);});status.textContent=entries.length+" terminal registry entries · installed binaries must be detected by the native image";}).catch(e=>{status.textContent="Terminal registry unavailable: "+e.message;});
  }});
  A.registerPanel({id:"terminals",name:"Aurora Terminals",glyph:"⌨",app:"terminals",category:"developer"});

  A.registerApp({id:"commands",name:"Command & ISA Catalog",glyph:"⌘",render(body){
    const wrap=el("div","content"); wrap.append(el("h3","","Command & ISA Catalog"));
    const summary=el("div","status","Loading command and architecture coverage…");
    const search=el("input","input"); search.type="search"; search.placeholder="Search Linux, BSD, macOS, Windows, PowerShell and Chimera commands";
    const list=el("div","grid"); wrap.append(summary,search,list); body.appendChild(wrap);
    let entries=[];
    const render=()=>{const q=search.value.trim().toLowerCase();const found=entries.filter(item=>!q||(item.name+" "+item.family).toLowerCase().includes(q));list.replaceChildren();found.forEach(item=>{const card=el("div","card");card.append(el("strong","name",item.name),el("div","meta",item.family));list.appendChild(card);});summary.textContent=found.length+" matching catalog entries · "+entries.length+" total · display is catalog-only, not execution availability";};
    search.addEventListener("input",render);
    Promise.all([
      fetch("../../repo/system/commands/chimera-command-list.json").then(r=>{if(!r.ok)throw new Error("command catalog HTTP "+r.status);return r.json();}),
      fetch("../../repo/system/commands/command-isa-coverage.json").then(r=>{if(!r.ok)throw new Error("coverage HTTP "+r.status);return r.json();})
    ]).then(([catalog,coverage])=>{
      Object.entries(catalog).forEach(([family,values])=>{if(Array.isArray(values))values.forEach(value=>{if(typeof value==="string")entries.push({name:value,family});else if(value&&typeof value.name==="string")entries.push({name:value.name,family});});});
      const seen=new Set();entries=entries.filter(item=>{const key=item.family+":"+item.name;if(seen.has(key))return false;seen.add(key);return true;});
      const counts=coverage.counts||{};
      summary.textContent=(counts.unique_commands||entries.length)+" unique commands · "+(counts.isa_architectures||0)+" ISA architecture families · "+(counts.native_source_commands||0)+" native-source commands";
      render();
    }).catch(error=>{summary.textContent="Command catalog unavailable: "+error.message;});
  }});
  A.registerPanel({id:"commands",name:"Command & ISA Catalog",glyph:"⌘",app:"commands",category:"developer"});

  A.registerApp({id:"nic",name:"Network & NIC",glyph:"🌐",render(body){
    const wrap=el("div","content"); wrap.append(el("h3","","Common Network Interface"));
    const status=el("div","status","Loading network bootstrap contract…"); const list=el("div","grid"); wrap.append(status,list); body.appendChild(wrap);
    fetch("../../repo/config/network/common-nic.json").then(r=>{if(!r.ok)throw new Error("HTTP "+r.status);return r.json();}).then(data=>{
      status.textContent="Architecture: "+data.status+" · service: "+data.service+" · common interface: "+data.kernel_interface;
      const cards=[
        ["Ethernet", (data.ethernet.device_classes||[]).join(", "), "Requires a matching bound device driver and DHCP/DNS functional test."],
        ["Wi-Fi", (data.wifi.kernel_apis||[]).join(", "), "Requires device-specific driver/firmware and a Wi-Fi supplicant."],
        ["IP and DHCP", data.common_ip.manager, (data.common_ip.services||[]).join(", ")],
        ["Driver bootstrap", "HTTPS + SHA-256 + signature/ABI gate", "Downloads are staged; raw/foreign drivers are quarantined."]
      ];
      cards.forEach(item=>{const card=el("div","card");card.append(el("strong","name",item[0]),el("div","meta",item[1]),el("p","sub",item[2]));list.appendChild(card);});
    }).catch(e=>{status.textContent="Network contract unavailable: "+e.message;});
  }});
  A.registerPanel({id:"nic",name:"Network & NIC",glyph:"🌐",app:"nic",category:"network"});

})();
