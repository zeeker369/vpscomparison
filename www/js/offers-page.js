(function(){
'use strict';
const valid=n=>typeof n==='number'&&Number.isFinite(n)&&n>0;
const money=n=>'$'+n.toFixed(2);
const set=(id,s)=>{const el=document.getElementById(id);if(el)el.textContent=s};
function update(d,p){
 const term=p==='hostinger'?24:12,kind=p==='hostinger'?'introductory_prepaid':'annual_special';
 const rows=d.rows.filter(r=>r.provider===p&&r.currency==='USD'&&r.kind===kind&&r.term_months===term&&typeof r.sku==='string'&&valid(r.vcpu)&&valid(r.ram_mb)&&valid(r.monthly_price)&&valid(r.upfront_price)&&Math.abs(r.upfront_price/term-r.monthly_price)<.0051).sort((a,b)=>a.ram_mb-b.ram_mb);
 if(!rows.length)return;
 const tbody=document.getElementById('offer-'+p+'-rows');if(!tbody)return;
 const frag=document.createDocumentFragment();
 for(const r of rows){const tr=document.createElement('tr');[r.sku,r.vcpu+' vCPU / '+r.ram_mb/1024+' GB',money(r.monthly_price),money(r.upfront_price)+' / '+term+' mo',valid(r.renewal_monthly_price)?money(r.renewal_monthly_price)+'/mo':'Not recorded'].forEach((v,i)=>{const td=document.createElement(i?'td':'th');if(!i)td.scope='row';td.textContent=v;tr.append(td)});frag.append(tr)}
 tbody.replaceChildren(frag);const first=rows.reduce((a,b)=>a.monthly_price<b.monthly_price?a:b);
 if(p==='hostinger'){set('offer-hostinger-headline',money(first.monthly_price)+'/mo');set('offer-hostinger-detail',money(first.upfront_price)+' due for 24 months; recorded renewal '+(valid(first.renewal_monthly_price)?money(first.renewal_monthly_price)+'/mo':'not recorded')+'.')}
 else{set('offer-racknerd-headline',money(first.upfront_price)+'/year');set('offer-racknerd-detail',first.sku+' equivalent: '+money(first.monthly_price)+'/mo.')}
 set('offer-'+p+'-date','Catalogue observation: '+d.observed_at.slice(0,10)+' UTC. Taxes and checkout availability not verified.');
}
fetch('/data/catalogue/index.json',{cache:'no-cache'}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(d=>{if(!Array.isArray(d.rows)||typeof d.observed_at!=='string'||!/^\d{4}-\d{2}-\d{2}T/.test(d.observed_at))return;for(const p of ['hostinger','racknerd'])update(d,p)}).catch(()=>{});
})();