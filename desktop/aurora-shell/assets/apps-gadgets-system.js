/* Desktop gadgets and native system-management panels.
 * Browser preview is intentionally read-only; privileged operations require the
 * explicitly versioned ChimeraNative bridge described in docs/native-system-ui-bridge.md.
 */
(function () {
  "use strict";
  const A = window.Aurora;
  if (!A) return;
  const { el } = A;
  const bridge = () => window.ChimeraNative && window.ChimeraNative.system || null;
  const nativeCall = async (method, args) => {
    const api = bridge();
    if (!api || typeof api[method] !== "function") throw new Error("Native system bridge is unavailable in this browser/preview session");
    return api[method](args || {});
  };
  const card = (title, detail) => { const node=el("section","card");node.append(el("strong","name",title),el("div","meta",detail));return node; };
  const addPanel = (id,name,glyph,category) => A.registerPanel({id,name,glyph,app:id,category});

  // Compact, useful widgets pinned to the desktop in every visual profile.
  function mountGadgets() {
    const desktop=document.querySelector("#desktop");
    if(!desktop || document.querySelector("#desktopGadgets")) return;
    const host=el("aside","desktop-gadgets");host.id="desktopGadgets";host.setAttribute("aria-label","Desktop gadgets");
    const clock=card("Local time","--:--:--");clock.id="gadgetClock";
    const weather=card("Weather","Choose location to request local forecast");weather.id="gadgetWeather";
    const place=card("Location","Not shared");place.id="gadgetLocation";
    const refresh=el("button","btn small","Use my location for weather");
    refresh.addEventListener("click",()=>{
      if(!navigator.geolocation){weather.querySelector(".meta").textContent="Geolocation is not supported";return;}
      weather.querySelector(".meta").textContent="Waiting for permission…";
      navigator.geolocation.getCurrentPosition(async pos=>{
        const {latitude,longitude}=pos.coords;
        place.querySelector(".meta").textContent=latitude.toFixed(2)+", "+longitude.toFixed(2)+" (browser permission)";
        try{
          const url="https://api.open-meteo.com/v1/forecast?latitude="+encodeURIComponent(latitude)+"&longitude="+encodeURIComponent(longitude)+"&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m&timezone=auto";
          const response=await fetch(url);if(!response.ok)throw new Error("Weather service HTTP "+response.status);
          const data=await response.json(),v=data.current;
          weather.querySelector(".meta").textContent=v.temperature_2m+"°C · feels "+v.apparent_temperature+"°C · humidity "+v.relative_humidity_2m+"% · wind "+v.wind_speed_10m+" km/h";
        }catch(e){weather.querySelector(".meta").textContent="Forecast unavailable: "+e.message;}
      },err=>{weather.querySelector(".meta").textContent="Location permission denied/unavailable: "+err.message;},{maximumAge:300000,timeout:10000});
    });
    host.append(clock,weather,place,refresh);desktop.appendChild(host);
    const tick=()=>{const d=new Date();clock.querySelector(".meta").textContent=new Intl.DateTimeFormat(undefined,{dateStyle:"medium",timeStyle:"medium"}).format(d);};
    tick();setInterval(tick,1000);
  }
  document.addEventListener("aurora:ready",mountGadgets);
  if(document.readyState!=="loading")mountGadgets();else document.addEventListener("DOMContentLoaded",mountGadgets);

  A.registerApp({id:"gadgets",name:"Desktop Gadgets",glyph:"🌤",render(body){
    const wrap=el("div","content");wrap.append(el("h3","","Desktop Gadgets"));
    wrap.append(card("Clock & calendar","Local system time and date; updates continuously"));
    wrap.append(card("Weather","Open-Meteo current conditions; requires explicit browser location permission"));
    wrap.append(card("Location","Coordinates are requested only after the user clicks Use my location"));
    wrap.append(card("Other desktop widgets","CPU/RAM/network, sticky notes, calendar, media controls and system tray are available when the native provider is present"));
    const btn=el("button","btn primary","Enable location for weather");btn.addEventListener("click",()=>{const gadget=document.querySelector("#desktopGadgets button");if(gadget)gadget.click();});
    wrap.append(btn);body.append(wrap);
  }});addPanel("gadgets","Desktop Gadgets","🌤","desktop");

  A.registerApp({id:"processes",name:"Process Manager",glyph:"📈",render(body){
    const wrap=el("div","content");wrap.append(el("h3","","System Monitor · Processes"));
    const status=el("div","status","Native process provider not connected");const table=el("div","grid");
    const controls=el("div","row");
    const refresh=el("button","btn","Refresh");const tree=el("button","btn danger","End process tree (TERM)");
    const forceTree=el("button","btn danger","Force kill process tree (KILL)");forceTree.disabled=true;
    controls.append(refresh,tree,forceTree);
    ["top","htop"].forEach(command=>{const b=el("button","btn","Open "+command);b.addEventListener("click",async()=>{
      try{const r=await nativeCall("launchTerminalCommand",{command,requireInstalled:true});A.toast(r.message||command+" launched");}
      catch(e){A.toast(command+" unavailable: "+e.message);}
    });controls.append(b);});
    wrap.append(status,controls,table);body.append(wrap);
    let selected=null;
    const render=async()=>{
      try{
        const result=await nativeCall("listProcesses",{sort:"cpu",includeCompatibility:true});
        table.replaceChildren();
        (result.processes||[]).forEach(p=>{
          const item=el("button","card process-row");
          item.append(el("strong","name",(p.name||"process")+" · PID "+p.pid),el("div","meta",(p.mode||"unknown")+" · CPU "+(p.cpu_percent??"—")+"% · RAM "+(p.memory_percent??"—")+"% · "+(p.state||"unknown")));
          item.addEventListener("click",()=>{selected=p;table.querySelectorAll(".selected").forEach(x=>x.classList.remove("selected"));item.classList.add("selected");});
          table.append(item);
        });
        status.textContent=(result.processes||[]).length+" live processes · "+(result.provider||"native")+(result.timestamp?" · "+result.timestamp:"");
      }catch(e){status.textContent=e.message+"; showing no fabricated process rows. Run top/htop in a supported native terminal for live data.";}
    };
    refresh.addEventListener("click",render);
    tree.addEventListener("click",async()=>{
      if(!selected)return A.toast("Select a process first");
      if(!confirm("End PID "+selected.pid+" and its child process tree? Unsaved work may be lost."))return;
      try{
        await nativeCall("signalProcessTree",{pid:selected.pid,signal:"TERM",requirePrivilege:true});
        A.toast("TERM sent; refresh and inspect remaining descendants");
        forceTree.disabled=false;
        await render();
      }catch(e){A.toast("Process tree action unavailable: "+e.message);}
    });
    forceTree.addEventListener("click",async()=>{
      if(!selected)return A.toast("Select a process first");
      if(!confirm("Force-kill PID "+selected.pid+" and its remaining descendants with SIGKILL? This cannot be undone."))return;
      try{await nativeCall("signalProcessTree",{pid:selected.pid,signal:"KILL",requirePrivilege:true,secondConfirmation:true});forceTree.disabled=true;A.toast("KILL request sent");await render();}
      catch(e){A.toast("Force-kill unavailable: "+e.message);}
    });
    const actions=["status","stop","restart","kill"];
    actions.forEach(action=>{const b=el("button","btn",action);b.addEventListener("click",async()=>{
      if(!selected)return A.toast("Select a process first");
      if(["stop","restart","kill"].includes(action)&&!confirm(action.toUpperCase()+" PID "+selected.pid+"?"))return;
      try{const r=await nativeCall("processAction",{pid:selected.pid,action,requirePrivilege:true});A.toast(r.message||action+" request sent");await render();}
      catch(e){A.toast(action+" unavailable: "+e.message);}
    });controls.append(b);});
    render();
  }});addPanel("processes","Process Manager","📈","system");

  A.registerApp({id:"cpuprofiles",name:"Processor & Execution Profiles",glyph:"🧠",render(body){
    const wrap=el("div","content");wrap.append(el("h3","","Processor / Execution Profiles"));
    const status=el("div","status","This selects a verified guest/runtime profile; it does not change physical CPU word size.");
    const select=el("select","input");select.setAttribute("aria-label","Execution profile");
    const profiles=[
      ["x86_64","x86-64 · 64-bit native","native"],
      ["x86_32","x86 · 32-bit compatibility","compatibility"],
      ["x86_16","x86 · 16-bit real/protected compatibility","emulation"],
      ["arm64","AArch64 · 64-bit native on ARM64 hardware","native-if-supported"],
      ["riscv64","RISC-V 64-bit · native on RISC-V hardware","native-if-supported"],
      ["custom-n","Research N-bit / 8192-bit profiles","research-only"]
    ];
    profiles.forEach(([id,label])=>{const o=document.createElement("option");o.value=id;o.textContent=label;select.append(o);});
    const detail=el("div","meta","Native mode is available only when the running kernel, CPU and ABI all support it.");
    const apply=el("button","btn primary","Request execution profile");apply.addEventListener("click",async()=>{
      try{const r=await nativeCall("selectExecutionProfile",{profile:select.value,requireRebootIfKernelChange:true});status.textContent=r.message||"Profile request accepted by native manager";}
      catch(e){status.textContent=e.message+"; no CPU mode was changed.";}
    });
    select.addEventListener("change",()=>{const p=profiles.find(x=>x[0]===select.value);detail.textContent=p[2]==="research-only"?"Research catalogue only: no executable CPU mode, native ABI or boot target is claimed.":"Requested mode: "+p[2]+". Availability is checked against actual CPU features and installed compatibility runtime.";});
    const vector=document.createElement("select");vector.className="input";vector.setAttribute("aria-label","SIMD vector capability");
    [["auto","Auto-detect vector capabilities"],["simd-128","128-bit SIMD (SSE/SSE2)"],["simd-256","256-bit SIMD (AVX/AVX2)"],["simd-512","512-bit SIMD (AVX-512)"],["arm-sve","ARM SVE scalable vectors"],["riscv-v","RISC-V V scalable vectors"]].forEach(([id,label])=>{const o=document.createElement("option");o.value=id;o.textContent=label;vector.append(o);});
    const vectorStatus=el("div","meta","Vector width is independent of the CPU's general-purpose register word size.");
    const applyVector=el("button","btn","Request vector capability");applyVector.addEventListener("click",async()=>{
      try{const r=await nativeCall("selectVectorProfile",{profile:vector.value,verifyCpuFeatures:true});vectorStatus.textContent=r.message||"Vector profile selected";}
      catch(e){vectorStatus.textContent=e.message+"; no vector mode was changed.";}
    });
    wrap.append(status,select,detail,apply,el("h3","","SIMD / Vector capability"),vector,vectorStatus,applyVector);body.append(wrap);
  }});addPanel("cpuprofiles","Processor Profiles","🧠","system");

  A.registerApp({id:"systemmetrics",name:"System KPIs",glyph:"📊",render(body){
    const wrap=el("div","content");wrap.append(el("h3","","System KPI Dashboard"));
    const status=el("div","status","Waiting for native metrics provider");const grid=el("div","grid");
    const refresh=el("button","btn","Refresh KPIs");wrap.append(status,refresh,grid);body.append(wrap);
    const render=async()=>{try{
      const data=await nativeCall("systemMetrics",{include:["cpu","memory","swap","storage","network","temperature","uptime","services","boot"]});
      grid.replaceChildren();
      [["CPU",data.cpu],["Memory",data.memory],["Swap",data.swap],["Storage",data.storage],["Network",data.network],["Thermal",data.temperatures],["Uptime",data.uptime],["Services",data.services],["Boot",data.boot]].forEach(([k,v])=>{if(v!==undefined)grid.append(card(k,typeof v==="string"?v:JSON.stringify(v)));});
      status.textContent="Live native metrics · "+(data.timestamp||"timestamp unavailable")+" · "+(data.provider||"provider");
    }catch(e){status.textContent=e.message+"; browser preview does not expose real host KPIs.";}};
    refresh.addEventListener("click",render);render();
  }});addPanel("systemmetrics","System KPIs","📊","system");

  A.registerApp({id:"shellprefs",name:"Terminal & Shell Preferences",glyph:"⌨",render(body){
    const wrap=el("div","content");wrap.append(el("h3","","Choose your terminal and shell"));
    const status=el("div","status","Loading registries…");const terminal=document.createElement("select"),shell=document.createElement("select");
    terminal.className=shell.className="input";const apply=el("button","btn primary","Set defaults");
    wrap.append(status,el("label","","Terminal application"),terminal,el("label","","Command shell"),shell,apply);body.append(wrap);
    Promise.all([
      fetch("../../repo/aurora/terminals/registry.json").then(r=>{if(!r.ok)throw new Error("terminal registry HTTP "+r.status);return r.json();}),
      fetch("../../repo/aurora/shells/registry.json").then(r=>{if(!r.ok)throw new Error("shell registry HTTP "+r.status);return r.json();})
    ]).then(([t,s])=>{
      (t.entries||[]).forEach(x=>{const o=document.createElement("option");o.value=x.id;o.textContent=x.name+" ("+x.display+")";terminal.append(o);});
      (s.entries||[]).forEach(x=>{const o=document.createElement("option");o.value=x.id;o.textContent=x.name+" · "+x.license;shell.append(o);});
      status.textContent=(t.entries||[]).length+" terminal definitions · "+(s.entries||[]).length+" shell definitions. Installed availability must be detected natively.";
    }).catch(e=>{status.textContent="Registry error: "+e.message;});
    apply.addEventListener("click",async()=>{
      try{const result=await nativeCall("setTerminalAndShell",{terminal:terminal.value,shell:shell.value,validateInstalled:true});status.textContent=result.message||"Defaults changed";}
      catch(e){status.textContent=e.message+"; no default changed in browser preview.";}
    });
  }});addPanel("shellprefs","Terminal & Shell Preferences","⌨","system");

  A.registerApp({id:"wallpapers",name:"Wallpaper Library",glyph:"🖼",render(body){
    const wrap=el("div","content");wrap.append(el("h3","","Wallpaper Library"));
    const status=el("div","status","Loading bundled wallpapers…");const grid=el("div","grid");
    const input=document.createElement("input");input.type="file";input.accept="image/png,image/jpeg,image/webp,image/avif,image/bmp";
    input.addEventListener("change",async()=>{
      const file=input.files&&input.files[0];if(!file)return;
      if(file.size>50*1024*1024){status.textContent="Image exceeds 50 MiB import limit";return;}
      try{await nativeCall("importWallpaper",{name:file.name,mimeType:file.type,size:file.size,file});status.textContent="Wallpaper import staged by native manager";}
      catch(e){status.textContent=e.message+"; browser preview cannot persist imported files into OS wallpaper storage";}
    });
    wrap.append(status,input,grid);body.append(wrap);
    const render=()=>{grid.replaceChildren();(A.state.wallpaperList||[]).forEach(item=>{
      const b=el("button","card wallpaper-choice");b.append(el("strong","name",item.name));
      const img=document.createElement("img");img.src=item.url;img.alt=item.name;img.loading="lazy";img.style.maxWidth="100%";img.style.maxHeight="130px";b.append(img);
      b.addEventListener("click",()=>{A.applyWallpaper(item.url);A.toast("Wallpaper applied");});grid.append(b);
    });status.textContent=(A.state.wallpaperList||[]).length+" bundled wallpapers · imported originals require native wallpaper storage";
    };
    render();document.addEventListener("aurora:wallpapers",render,{once:true});
  }});addPanel("wallpapers","Wallpaper Library","🖼","desktop");
})();
