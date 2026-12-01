/* Cross-platform feature parity and native-service status explorer. */
(() => {
  "use strict";
  const A=window.Aurora;if(!A)return;
  const el=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
  A.registerApp({id:"featurecenter",name:"Desktop Feature Center",glyph:"🧭",render(body){
    const wrap=el("div","panel-stack"),status=el("div","status","Loading feature catalogue…"),search=el("input","input"),filter=el("select","input"),list=el("div","grid");
    search.type="search";search.placeholder="Search desktop features…";
    [["all","All statuses"],["implemented-preview","Implemented preview"],["visual-preview","Visual preview"],["partial","Partial"],["bridge-required","Native bridge required"],["planned","Planned"]].forEach(([v,t])=>{const o=el("option","",t);o.value=v;filter.append(o);});
    wrap.append(search,filter,status,list);body.append(wrap);
    let features=[];
    const render=()=>{
      const q=search.value.trim().toLowerCase(),f=filter.value;
      list.replaceChildren();
      features.filter(x=>(f==="all"||x.status===f)&&(!q||(x.name+" "+x.category+" "+x.notes).toLowerCase().includes(q))).forEach(item=>{
        const card=el("section","card"),head=el("strong","name",item.name),meta=el("div","meta",item.category+" · "+item.status),note=el("p","sub",item.notes);
        card.append(head,meta,note);list.append(card);
      });
      status.textContent=list.children.length+" of "+features.length+" features shown. A visual preview is not a claim of native service support.";
    };
    search.addEventListener("input",render);filter.addEventListener("change",render);
    fetch("../../repo/desktop/compatibility/feature-parity-catalog.json").then(r=>{if(!r.ok)throw new Error("HTTP "+r.status);return r.json();}).then(data=>{features=data.features||[];render();}).catch(e=>status.textContent="Feature catalogue unavailable: "+e.message);
  }});
  A.registerPanel({id:"featurecenter",name:"Desktop Feature Center",glyph:"🧭",category:"system"});
})();
