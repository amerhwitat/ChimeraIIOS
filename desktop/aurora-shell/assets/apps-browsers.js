/* Browser launcher. Native launches require the privileged Chimera bridge. */
(() => {
  "use strict";
  const A=window.Aurora;if(!A)return;
  const el=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
  const add=async(body)=>{
    const wrap=el("div","panel-stack"),status=el("div","status","Loading browser registry…"),list=el("div","grid");
    const note=el("p","sub","Only installed and verified browser binaries can be launched. Browser preview opens project websites instead of claiming to launch native applications.");
    wrap.append(status,note,list);body.append(wrap);
    try{
      const response=await fetch("../../repo/desktop/browsers/registry.json");
      if(!response.ok)throw new Error("HTTP "+response.status);
      const data=await response.json();list.replaceChildren();
      data.browsers.forEach(browser=>{
        const card=el("section","card"),head=el("strong","name",browser.name),meta=el("div","meta",browser.license+" · "+browser.status);
        const actions=el("div","actions"),launch=el("button","btn primary","Launch installed browser"),project=el("button","btn","Project website");
        launch.addEventListener("click",async()=>{
          const native=window.ChimeraNative&&window.ChimeraNative.system;
          if(!native||typeof native.launchBrowser!=="function"){
            status.textContent="Native browser launcher unavailable in this preview. No host application was started.";
            return;
          }
          launch.disabled=true;
          try{
            const result=await native.launchBrowser({browserId:browser.id, requireInstalled: true,verifyExecutable:true});
            status.textContent=result.message||browser.name+" launch request completed";
          }catch(error){status.textContent=browser.name+" unavailable: "+error.message;}
          finally{launch.disabled=false;}
        });
        project.addEventListener("click",()=>window.open(browser.url,"_blank","noopener,noreferrer"));
        actions.append(launch,project);card.append(head,meta,actions);list.append(card);
      });
      status.textContent=data.browsers.length+" browser projects indexed · native install state not yet probed";
    }catch(error){status.textContent="Browser registry unavailable: "+error.message;}
  };
  A.registerApp({id:"browsers",name:"Internet Browsers",glyph:"🌐",render(body){add(body);}});
  A.registerPanel({id:"browsers",name:"Internet Browsers",glyph:"🌐",category:"internet"});
})();
