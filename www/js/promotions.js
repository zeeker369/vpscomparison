(function(){
  'use strict';
  const today=()=>{const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;};
  const state=(start,end,observed,now=today())=>now<start?'upcoming':now>end?'archived':now<observed?'record':'active';
  const label=(s,year)=>s==='active'?`Black Friday ${year} offer`:s==='archived'?`Black Friday ${year} · archived`:`Black Friday ${year} price record`;
  const money=n=>'$'+Number(n).toFixed(2);
  function apply(root=document){root.querySelectorAll('[data-seasonal-start]').forEach(el=>{
    const s=state(el.dataset.seasonalStart,el.dataset.seasonalEnd,el.dataset.seasonalObserved);el.dataset.seasonalState=s;
    const a=el.querySelector('[data-seasonal-label]');if(a)a.textContent=label(s,el.dataset.seasonalStart.slice(0,4));
    if(s==='archived'){const date=el.querySelector('[data-seasonal-date]');if(date&&!date.dataset.archived){date.prepend('Campaign ended; current checkout not verified. ');date.dataset.archived='1';}}
  });}
  function finder(p){const r=p.seasonalOffer;if(!r)return '';const s=state(r.starts,r.expires,r.observed_at);const change=r.actual_drop_pct===0?'No change':`${Math.abs(r.actual_drop_pct).toFixed(2)}% ${r.actual_drop_pct>0?'lower':'higher'}`;return `<div class="seasonal-rate" data-seasonal-state="${s}"><a class="seasonal-label" href="/black-friday/">${label(s,r.year)}</a><small>Before: ${money(r.baseline_price)}/mo · ${change}</small><small>Advertised: ${r.advertised_discount_pct}% off</small><small>${s==='archived'?'Campaign ended; checkout unverified. ':''}Through ${r.expires} · checked ${r.observed_at}</small></div>`;}
  window.VPSPromotions={state,finder,apply};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>apply());else apply();
})();
