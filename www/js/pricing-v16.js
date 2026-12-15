/* VPSComparison V1.6.1: catalogue-backed pricing tools */
(function pricingV16(test) {
"use strict";
const N={hostinger:"Hostinger",digitalocean:"DigitalOcean",vultr:"Vultr",hetzner:"Hetzner",contabo:"Contabo",racknerd:"RackNerd"};
const num=v=>typeof v==="number"&&Number.isFinite(v)&&v>=0;
const cents=v=>Math.round((v+Number.EPSILON)*100)/100;
const valid=r=>r&&typeof r.id==="string"&&typeof r.sku==="string"&&num(r.monthly_price)&&r.ram_mb>0&&r.vcpu>0&&/^[A-Z]{3}$/.test(r.currency);
const name=r=>`${N[r.provider]||r.provider} ${r.sku}${r.location?" · "+r.location:""}`;
function terms(r){
 if(r.kind==="monthly_contract_reference")return [{id:"1",n:1,rate:r.monthly_price,title:"Monthly contract",mode:"monthly"},...[12,24].filter(n=>num(r["contract_"+n])).map(n=>({id:String(n),n,rate:r["contract_"+n],title:n+"-month commitment",mode:"contract"}))];
 if(["introductory_prepaid","annual_special"].includes(r.kind)){
 const n=r.term_months;if(!Number.isInteger(n)||n<=0)return [];
 const first=num(r.upfront_price)?r.upfront_price:num(r.annual_price)?r.annual_price:null;
 return [{id:String(n),n,rate:first!==null?first/n:r.monthly_price,title:n+" months prepaid",mode:"prepaid",first,renew:num(r.renewal_monthly_price)?r.renewal_monthly_price:null,renewTerm:Number.isInteger(r.renewal_term_months)&&r.renewal_term_months>0?r.renewal_term_months:null}];
 }
 if(r.kind==="catalogue_base")return [{id:"1",n:1,rate:r.monthly_price,title:"Catalogue monthly rate / cap",mode:"monthly"}];
 if(r.kind==="free_catalogue_rate")return [{id:"1",n:1,rate:r.monthly_price,title:"Free rate · eligibility unverified",mode:"free"}];
 return [];
}
function calc(r,t,m){
 let total=null,first=null,cash=null,ongoing=null,note="";
 if(t.mode==="monthly"){total=cents(t.rate*m);ongoing=t.rate;note="Assumes the recorded monthly rate or cap stays unchanged. Actual invoice not verified.";}
 if(t.mode==="contract"){if(m<=t.n)total=cents(t.rate*m);else note="Rate beyond the recorded commitment is unknown. ";note+=`Commitment: ${t.n} months. Payment schedule not verified.`;}
 if(t.mode==="prepaid"){first=t.first;const initial=first??t.rate*t.n;ongoing=t.renew;
 if(m<=t.n){total=cents(initial*m/t.n);cash=first;}
 else if(t.renew!==null){total=cents(initial+t.renew*(m-t.n));if(first!==null&&t.renewTerm)cash=cents(first+Math.ceil((m-t.n)/t.renewTerm)*t.renew*t.renewTerm);}
 else note="Renewal price not recorded; full-period cost unknown. ";
 note+="Allocated usage cost is prorated. Prepaid cash may cover unused months. Future rates assumed unchanged.";}
 if(t.mode==="free")note="Free eligibility and future pricing are unverified. Excluded from cost ranking.";
 return {total,first,cash,ongoing,average:total===null?null:total/m,ram:total===null?null:total/m/(r.ram_mb/1024),cpu:total===null?null:total/m/r.vcpu,note};
}
if(test)return {terms,calc,valid};
const root=document.getElementById("pricing-v16");if(!root)return;
const E=(tag,txt,cl)=>{const e=document.createElement(tag);if(txt!==undefined)e.textContent=txt;if(cl)e.className=cl;return e;};
const add=(p,...es)=>{p.append(...es);return p;};
const fmt=(v,c)=>v==null?"Not recorded":new Intl.NumberFormat("en-US",{style:"currency",currency:c,currencyDisplay:"code",maximumFractionDigits:2}).format(v);
const uniq=a=>[...new Set(a)].sort((a,b)=>String(a).localeCompare(String(b),undefined,{numeric:true}));
function fill(s,a,want){s.replaceChildren(...a.map(([v,t])=>{const o=E("option",t);o.value=v;return o;}));if(a.some(([v])=>v===want))s.value=want;}
function select(p,title,a){const l=E("label",title),s=E("select");fill(s,a);l.append(s);p.append(l);return s;}
function inp(p,title,type,value){const l=E("label",title),i=E("input");i.type=type;i.value=value;l.append(i);p.append(l);return i;}
function btn(txt,fn){const b=E("button",txt,"p16-btn");b.type="button";b.addEventListener("click",fn);return b;}
const css=E("style");css.textContent=`
#pricing-v16{min-width:0;overflow-wrap:anywhere}#pricing-v16 [hidden]{display:none!important}
#pricing-v16 .p16-card{background:#fff;border:1px solid #dbe3ee;border-radius:12px;margin:12px 0;padding:18px;min-width:0}
#pricing-v16 .p16-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
#pricing-v16 .p16-pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
#pricing-v16 .p16-side{min-width:0;display:grid;gap:8px;align-content:start}
#pricing-v16 label{display:grid;gap:5px;min-width:0;font-size:14px;font-weight:600}
#pricing-v16 input,#pricing-v16 select{box-sizing:border-box;width:100%;min-width:0;min-height:44px;border:1px solid #cbd5e1;border-radius:8px;background:white;color:#182235;padding:8px;font:inherit}
#pricing-v16 h3{font-size:19px;margin:0 0 12px}#pricing-v16 h4{margin:0;font-size:16px}
#pricing-v16 .p16-small{font-size:13px;color:#53647c;margin:6px 0}
#pricing-v16 .p16-big{font-size:clamp(22px,3vw,30px);font-weight:750;line-height:1.2;margin:6px 0}
#pricing-v16 .p16-result{background:#f0f5ff;border-radius:9px;padding:12px;min-width:0;margin-top:10px}
#pricing-v16 dl{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:6px;font-size:13px;margin:10px 0}
#pricing-v16 dd{margin:0;text-align:right;font-weight:600}
#pricing-v16 .p16-btn{border:1px solid #bacce4;border-radius:8px;background:white;color:#1d4ed8;padding:7px 10px;min-height:40px;font:inherit;cursor:pointer}
#pricing-v16 .p16-btn:disabled{opacity:.45;cursor:default}
#pricing-v16 .p16-nav{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin:12px 0}
#pricing-v16 table{width:100%;border-collapse:collapse;font-size:13px}#pricing-v16 th,#pricing-v16 td{text-align:left;vertical-align:top;padding:10px 7px;border-bottom:1px solid #dbe3ee;overflow-wrap:anywhere}#pricing-v16 th{background:#f1f5f9}
.p16-legacy>summary{cursor:pointer;color:#1d4ed8;font-weight:600;padding:10px;min-height:44px}
@media(max-width:760px){#pricing-v16 .p16-grid{grid-template-columns:repeat(2,minmax(0,1fr))}#pricing-v16 .p16-pair{grid-template-columns:minmax(0,1fr)}#pricing-v16 .p16-card{padding:12px}#pricing-v16 table,#pricing-v16 tbody{display:block}#pricing-v16 thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}#pricing-v16 tr{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));border:1px solid #dbe3ee;border-radius:9px;margin:0 0 10px;overflow:hidden}#pricing-v16 td{display:block;min-width:0;padding:9px}#pricing-v16 td:before{content:attr(data-label);display:block;color:#53647c;font-size:11px;margin-bottom:4px}#pricing-v16 td:first-child,#pricing-v16 td:last-child{grid-column:1/-1}#pricing-v16 td:first-child{background:#f1f5f9}}
#pricing-v16 .p16-pick{display:block;margin-top:6px;min-height:36px;padding:5px 10px;white-space:nowrap}
#pricing-v16 .p16-pick[aria-pressed="true"]{background:#e8efff;border-color:#2563eb;color:#1743a6}
#pricing-v16 .p16-tray{position:fixed;bottom:12px;left:50%;transform:translateX(-50%);width:min(900px,calc(100% - 24px));box-sizing:border-box;background:#fff;border:1px solid #b9c9e1;box-shadow:0 6px 30px #172b4d30;border-radius:12px;padding:12px;z-index:1000;display:grid;gap:8px}
#pricing-v16 .p16-tray-items{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
#pricing-v16 .p16-slot{min-width:0;padding:8px;border:1px solid #dbe3ee;border-radius:8px;font-size:12px;overflow-wrap:anywhere}
#pricing-v16 .p16-slot-head,#pricing-v16 .p16-tray-actions{display:flex;align-items:center;justify-content:space-between;gap:8px}
#pricing-v16 .p16-primary{background:#2563eb;color:white;border-color:#2563eb;flex:1}
#pricing-v16 .p16-slot .p16-btn{min-height:32px;padding:2px 9px}
#pricing-v16 .p16-tray-note{font-size:12px;color:#53647c;margin:0}
@media(max-width:760px){#pricing-v16 .p16-tray{bottom:max(8px,env(safe-area-inset-bottom));padding:9px}#pricing-v16 .p16-pick{min-height:44px}#pricing-v16 .p16-slot .p16-btn{min-height:44px}}
@media(max-width:360px){#pricing-v16 .p16-grid{grid-template-columns:minmax(0,1fr)}}`;
document.head.append(css);
const status=E("p","Loading catalogue quotes…","p16-small");status.setAttribute("role","status");root.append(status);
fetch("/data/catalogue/index.json",{cache:"no-cache"}).then(res=>{if(!res.ok)throw Error("HTTP "+res.status);return res.json();}).then(data=>{
 if(!Array.isArray(data.rows)||!data.rows.length||!data.rows.every(valid))throw Error("Invalid catalogue");
 const all=data.rows.filter(r=>terms(r).length);if(!all.length)throw Error("Empty catalogue");
 const ui=E("div"),settings=E("div",undefined,"p16-card"),g=E("div",undefined,"p16-grid");add(settings,E("h3","Comparison settings"),g);ui.append(settings);
 const currency=select(g,"Currency",uniq(all.map(r=>r.currency)).map(c=>[c,c]));if([...currency.options].some(o=>o.value==="USD"))currency.value="USD";
 const kind=select(g,"Product category",[["paid","Paid non-GPU"],["gpu","GPU only"],["free","Free rates only"],["all","All products"]]);
 const stock=select(g,"Availability",[["exclude","Exclude marked unavailable"],["listed","API marked available only"],["all","Include unavailable"]]);
 const duration=inp(g,"Usage duration (months)","number","24");duration.min=1;duration.max=60;duration.step=1;
 const months=()=>Math.max(1,Math.min(60,Math.trunc(Number(duration.value)||24)));
 const eligible=()=>all.filter(r=>r.currency===currency.value&&(kind.value==="all"||kind.value==="paid"&&!r.gpu&&r.kind!=="free_catalogue_rate"||kind.value==="gpu"&&r.gpu||kind.value==="free"&&r.kind==="free_catalogue_rate")&&(stock.value==="all"||stock.value==="listed"&&r.availability==="listed"||stock.value==="exclude"&&r.availability!=="unavailable"));
 const avail=r=>r.availability==="listed"?"API marked available":r.availability==="unavailable"?"API marked unavailable":"Availability unverified";
 const comparison=E("div",undefined,"p16-card"),pair=E("div",undefined,"p16-pair"),delta=E("div",undefined,"p16-result");delta.setAttribute("aria-live","polite");
 add(comparison,E("h3","Compare two VPS plans"),pair,delta);ui.append(comparison);
 function side(title,initial){
 const wrap=E("div",undefined,"p16-side");wrap.append(E("h4",title));pair.append(wrap);
 const provider=select(wrap,"Provider",[]),sku=select(wrap,"Model",[]),loc=select(wrap,"Region / quote",[]),term=select(wrap,"Billing / commitment",[]),out=E("div",undefined,"p16-result");out.setAttribute("aria-live","polite");wrap.append(out);
 const selected=()=>eligible().find(r=>r.id===loc.value);
 function sync(id,level=0,wantTerm){
 const rows=eligible(),target=rows.find(r=>r.id===id);
 if(level===0)fill(provider,uniq(rows.map(r=>r.provider)).map(v=>[v,N[v]||v]),target?.provider||provider.value);
 const ps=rows.filter(r=>r.provider===provider.value);
 if(level<=1)fill(sku,uniq(ps.map(r=>r.sku)).map(v=>[v,v]),target?.sku||sku.value);
 if(level<=2)fill(loc,ps.filter(r=>r.sku===sku.value).map(r=>[r.id,r.location||"Catalogue quote (no specific region)"]),target?.id||loc.value);
 const r=selected();fill(term,r?terms(r).map(t=>[t.id,t.title]):[],wantTerm||term.value);
 }
 function result(){const r=selected(),t=r&&terms(r).find(x=>x.id===term.value);return r&&t?{r,t,c:calc(r,t,months())}:null;}
 function render(){
 out.replaceChildren();const q=result();if(!q){out.append(E("p","No matching plan."));return;}
 const {r,t,c}=q;add(out,E("strong",name(r)),E("p",`${r.vcpu} vCPU · ${r.ram_mb/1024} GB RAM · ${r.disk_gb} GB disk`,"p16-small"),E("div",months()+"-month allocated cost","p16-small"),E("div",fmt(c.total,r.currency),"p16-big"));
 const dl=E("dl");for(const [k,v] of [["Recorded rate / mo",t.rate],["Average / mo",c.average],["Cost / GB RAM / mo",c.ram],["Cost / vCPU / mo",c.cpu],["First prepaid invoice",c.first],["Estimated prepaid cash",c.cash],["Renewal / ongoing rate",c.ongoing]])add(dl,E("dt",k),E("dd",fmt(v,r.currency)));
 add(out,dl,E("p",c.note,"p16-small"),E("p",avail(r)+" · "+(r.tax_basis||"Tax basis unverified"),"p16-small"));
 try{const u=new URL(r.source_url);if(u.protocol==="https:"){const a=E("a","Official source");a.href=u.href;out.append(a);}}catch{}
 }
 provider.addEventListener("change",()=>{sync("",1);renderCompare()});sku.addEventListener("change",()=>{sync("",2);renderCompare()});loc.addEventListener("change",()=>{sync(loc.value,3);renderCompare()});term.addEventListener("change",renderCompare);sync(initial);
 return {sync,result,render};
 }
 const A=side("Plan A","hostinger:kvm 1:catalog"),B=side("Plan B","digitalocean:s-2vcpu-4gb:catalog");
 function renderCompare(){A.render();B.render();const a=A.result(),b=B.result();delta.replaceChildren();if(!a||!b||a.c.total===null||b.c.total===null){delta.append(E("p","Savings cannot be calculated: both full-period costs must be known."));return;}const diff=Math.abs(a.c.total-b.c.total),max=Math.max(a.c.total,b.c.total);add(delta,E("div",diff===0?"Equal estimated cost":name(a.c.total<b.c.total?a.r:b.r)+" has lower allocated cost"),E("div",fmt(diff,a.r.currency)+(max?` (${(diff/max*100).toFixed(1)}%)`:""),"p16-big"),E("p","Cost comparison only; different configurations do not imply equivalent performance.","p16-small"));}
 const rank=E("div",undefined,"p16-card"),f=E("div",undefined,"p16-grid");add(rank,E("h3","Find VPS plans by RAM, budget and cost"),f);ui.append(rank);
 const query=inp(f,"Search model or provider","search","");
 const provider=select(f,"Provider",[["","All providers"],...Object.entries(N)]);
 const region=select(f,"Region",[["","All regions"]]);
 const ram=select(f,"Minimum RAM",[["0","Any RAM"],...[0.5,1,2,4,8,16,32,64,128].map(v=>[String(v),v+" GB"])]);
 const cpu=select(f,"Minimum vCPU",[["0","Any CPU"],...[1,2,4,8,16,32].map(v=>[String(v),String(v)])]);
 const budget=select(f,"Max average monthly cost",[["","Any budget"],...[5,10,15,25,50,100,200].map(v=>[String(v),String(v)])]);
 const billing=select(f,"Billing term",[["default","Default recorded rate"],["1","Monthly / catalogue"],["12","12-month term"],["24","24-month term"]]);
 const sort=select(f,"Sort by",[["average","Lowest average cost"],["ram","Lowest cost per GB RAM"],["cpu","Lowest cost per vCPU"],["capacity","Highest RAM"],["name","Provider / model"]]);
 const count=E("p","","p16-small");count.setAttribute("role","status");
 const table=E("table"),head=E("thead"),hr=E("tr"),body=E("tbody"),headers=["Plan / region","CPU / RAM","Rate / mo","Usage total","Average / mo","Per GB RAM / mo","Billing / status"];
 for(const h of headers){const th=E("th",h);th.scope="col";hr.append(th);}head.append(hr);add(table,head,body);
 let page=0;const nav=E("div",undefined,"p16-nav"),pg=E("span"),prev=btn("Previous",()=>{page--;renderTable()}),next=btn("Next",()=>{page++;renderTable()});
 add(nav,prev,pg,next);add(rank,count,table,nav,E("p","Unknown renewals are excluded from budget matches when duration exceeds the known term. Free rates are not guaranteed zero-cost service. Taxes, IP, setup and other unverified fees are excluded.","p16-small"));
 const picked=[];
 const tray=E("aside",undefined,"p16-tray");tray.hidden=true;tray.setAttribute("aria-label","Selected plans for comparison");
 const trayTitle=E("strong"),slots=E("div",undefined,"p16-tray-items"),trayNote=E("p","","p16-tray-note");trayNote.setAttribute("role","status");
 const actions=E("div",undefined,"p16-tray-actions");
 const clear=btn("Clear",()=>{picked.length=0;renderTable();});
 const compareBtn=btn("Compare 2 plans",()=>{if(picked.length!==2)return;const [a,b]=picked;A.sync(a.r.id,0,a.t.id);B.sync(b.r.id,0,b.t.id);renderCompare();picked.length=0;renderTable();comparison.scrollIntoView({block:"start",behavior:"smooth"});});compareBtn.classList.add("p16-primary");
 add(actions,clear,compareBtn);add(tray,trayTitle,slots,trayNote,actions);ui.append(tray);
 function pickKey(r,t){return JSON.stringify([r.id,t.id]);}
 function removePick(key){const i=picked.findIndex(x=>pickKey(x.r,x.t)===key);if(i>=0)picked.splice(i,1);}
 function togglePick(r,t){const key=pickKey(r,t);if(picked.some(x=>pickKey(x.r,x.t)===key))removePick(key);else if(picked.length<2)picked.push({r,t});renderTable();}
 function renderTray(){
 const ids=new Set(eligible().map(r=>r.id));
 for(let i=picked.length-1;i>=0;i--)if(!ids.has(picked[i].r.id))picked.splice(i,1);
 tray.hidden=picked.length===0;trayTitle.textContent=picked.length+" of 2 plans selected";slots.replaceChildren();
 for(let i=0;i<2;i++){const q=picked[i],slot=E("div",undefined,"p16-slot");if(q){const h=E("div",undefined,"p16-slot-head"),remove=btn("×",()=>{removePick(pickKey(q.r,q.t));renderTable()});remove.setAttribute("aria-label","Remove "+name(q.r)+" "+q.t.title);add(h,E("strong",name(q.r)),remove);add(slot,h,E("div",fmt(q.t.rate,q.r.currency)+" / mo"),E("div",q.t.title));}else slot.append(E("div","Select another plan from the table"));slots.append(slot);}
 compareBtn.disabled=picked.length!==2;trayNote.textContent=picked.length===2?"Ready to compare. Remove a plan to choose another.":"Choose one more plan to compare costs.";
 root.style.paddingBottom=picked.length?Math.ceil(tray.getBoundingClientRect().height+24)+"px":"";
 }
 function regions(){fill(region,[["","All regions"],...uniq(eligible().filter(r=>!provider.value||r.provider===provider.value).flatMap(r=>r.location?[r.location]:r.regions||[])).map(v=>[v,v]),["unspecified","Region not specified"]],region.value);}
 function renderTable(){
 renderTray();const m=months(),q=query.value.trim().toLowerCase(),rv=region.value;
 const rows=eligible().filter(r=>(!q||name(r).toLowerCase().includes(q))&&(!provider.value||r.provider===provider.value)&&r.ram_mb/1024>=Number(ram.value)&&r.vcpu>=Number(cpu.value)&&(!rv||(rv==="unspecified"?!r.location&&!(r.regions||[]).length:r.location===rv||r.regions?.includes(rv)))).map(r=>{const ts=terms(r),t=billing.value==="default"?ts[0]:ts.find(v=>v.id===billing.value);return t?{r,t,c:calc(r,t,m)}:null}).filter(x=>x&&(!budget.value||x.c.average!==null&&x.c.average<=Number(budget.value)));
 const key=x=>sort.value==="capacity"?-x.r.ram_mb:sort.value==="name"?0:x.c[sort.value]??Infinity;
 rows.sort((a,b)=>key(a)-key(b)||name(a.r).localeCompare(name(b.r),undefined,{numeric:true}));
 const max=Math.max(0,Math.ceil(rows.length/20)-1);page=Math.max(0,Math.min(page,max));body.replaceChildren();count.textContent=`${rows.length} matching quotes · ${m}-month usage · ${currency.value}`;
 for(const {r,t,c} of rows.slice(page*20,page*20+20)){
 const tr=E("tr"),vals=[name(r),`${r.vcpu} / ${r.ram_mb/1024} GB`,fmt(t.rate,r.currency),fmt(c.total,r.currency),fmt(c.average,r.currency),fmt(c.ram,r.currency),t.title+" · "+avail(r)];
 vals.forEach((v,i)=>{const td=E("td",v);td.dataset.label=headers[i];if(i===0)td.append(E("br"),E("small",`${r.disk_gb} GB disk`,"p16-small"));if(i===6){const active=picked.some(x=>pickKey(x.r,x.t)===pickKey(r,t));const b=btn(active?"✓ Selected":"+ Compare",()=>togglePick(r,t));b.classList.add("p16-pick");b.setAttribute("aria-pressed",String(active));b.setAttribute("aria-label",(active?"Remove ":"Add to comparison: ")+name(r)+" "+t.title);b.disabled=!active&&picked.length>=2;td.append(b);}tr.append(td);});body.append(tr);
 }
 pg.textContent=rows.length?`${page+1} / ${max+1}`:"No matching quotes";prev.disabled=page===0;next.disabled=page===max;
 }
 for(const s of [currency,kind,stock])s.addEventListener("change",()=>{A.sync(A.result()?.r.id);B.sync(B.result()?.r.id);regions();page=0;renderCompare();renderTable()});
 duration.addEventListener("change",()=>{duration.value=months();page=0;renderCompare();renderTable()});
 for(const s of [provider,region,ram,cpu,budget,billing,sort])s.addEventListener("change",()=>{if(s===provider)regions();page=0;renderTable()});
 query.addEventListener("input",()=>{page=0;renderTable()});
 regions();renderCompare();renderTable();status.textContent=`${all.length} catalogue quotes · observed ${data.observed_at||"date not recorded"} (UTC). Not live checkout quotes.`;
 root.append(ui);renderTray();window.addEventListener("resize",renderTray);
 for(const [node,title] of [[document.getElementById("value-comparison"),"Original tracked-plan price comparison"],[document.getElementById("pricing-calculator")?.closest("section"),"Original single-plan cost calculator"]])if(node&&node!==root){const d=E("details",undefined,"container section-block p16-legacy");d.append(E("summary",title));node.before(d);d.append(node);}
}).catch(()=>{status.textContent="Full catalogue temporarily unavailable. The original price comparison and calculator below remain usable.";});
})();
