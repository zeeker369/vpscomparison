
(function () {
  'use strict';
  const providers = {
    siteground: {url:'/data/wordpress-pricing/manual/siteground/current.json',status:'manual_verified'},
    kinsta: {url:'/data/wordpress-pricing/kinsta/current.json',status:'web_list_observed'},
    wpengine: {url:'/data/wordpress-pricing/manual/wpengine/current.json',status:'manual_verified'}
  };
  const sg = {'siteground-startup':['StartUp',1], 'siteground-growbig':['GrowBig',2], 'siteground-gogeek':['GoGeek',3]};
  function identity(provider,id) {
    if(provider==='siteground') return sg[id] || null;
    if(provider==='kinsta') {
      const m=/^kinsta-single-(\d+)(gb|k)$/.exec(id);
      return m ? ['Single '+m[1]+(m[2]==='gb'?' GB transfer':'k visits'),Number(m[1])+(m[2]==='k'?100000:0)] : null;
    }
    const m=/^wpengine-essential-(\d+)-sites?$/.exec(id);
    return m ? ['Essential · '+m[1]+' '+(m[1]==='1'?'site':'sites'),Number(m[1])] : null;
  }
  function cash(value) {
    if(value===null || value===undefined) return null;
    if(!/^\d+(?:\.\d{1,2})?$/.test(String(value)) || !Number.isFinite(Number(value)) || Number(value)<=0) throw Error('Invalid money');
    return '$'+Number(value).toFixed(2);
  }
  function records(data,provider) {
    if(!providers[provider] || data.provider!==provider || data.currency!=='USD' || !Array.isArray(data.rows) || !data.rows.length) throw Error('Invalid provider snapshot');
    const seen=new Set();
    return data.rows.map(r=>{
      const plan=identity(provider,r.product_id),term=r.term_months;
      const date=String(r.observed_date || r.observed_at_utc || '').slice(0,10);
      if(!plan || r.provider!==provider || r.currency!=='USD' || r.status!==providers[provider].status ||
        !Number.isInteger(term) || term<1 || term>120 || !/^\d{4}-\d{2}-\d{2}$/.test(date) ||
        !Number.isFinite(Date.parse(date+'T00:00:00Z')) || new Date(date+'T00:00:00Z').toISOString().slice(0,10)!==date ||
        date>new Date().toISOString().slice(0,10)) throw Error('Invalid quote');
      const key=r.product_id+':'+term;
      if(seen.has(key)) throw Error('Duplicate quote');
      seen.add(key);
      const monthly=cash(provider==='kinsta'?r.regular_monthly:r.intro_monthly);
      const total=cash(provider==='kinsta'?r.regular_term_total:r.first_payment);
      if(!monthly || !total || Math.abs(Number(total.slice(1))-Number(monthly.slice(1))*term)>0.005*term+0.011) throw Error('Invalid quote total');
      const renewal=cash(r.renewal_monthly);
      const renewalTerm=r.renewal_term_months;
      if(renewalTerm!=null && (!Number.isInteger(renewalTerm)||renewalTerm<1||renewalTerm>120)) throw Error('Invalid renewal term');
      return {key,date,rank:plan[1],term,cells:[plan[0],term===1?'Monthly':term+' months',monthly,total,renewal?renewal+' /mo'+(renewalTerm?' ('+renewalTerm+'-month term)':' (term not verified)'):'Not verified',date]};
    }).sort((a,b)=>a.rank-b.rank || a.term-b.term);
  }
  function apply(root,rows) {
    const tbody=root.querySelector('tbody');
    if(!tbody) return;
    const before=new Map(Array.from(tbody.querySelectorAll('tr[data-quote-key]')).map(tr=>[tr.dataset.quoteKey,tr.dataset.observed]));
    if(rows.some(r=>before.has(r.key)&&r.date<before.get(r.key))) throw Error('Older snapshot');
    const latest=rows.reduce((d,r)=>r.date>d?r.date:d,'');
    const oldLatest=Array.from(before.values()).sort().pop()||'';
    if(latest<oldLatest) throw Error('Older snapshot');
    const fragment=document.createDocumentFragment();
    rows.forEach(r=>{
      const tr=document.createElement('tr');
      tr.dataset.quoteKey=r.key;tr.dataset.observed=r.date;
      r.cells.forEach((value,i)=>{const td=document.createElement(i===0?'th':'td');if(i===0)td.scope='row';td.textContent=value;tr.appendChild(td);});
      fragment.appendChild(tr);
    });
    tbody.replaceChildren(fragment);
    const plans=new Set(rows.map(r=>r.key.split(':')[0])).size;
    document.querySelectorAll('[data-wp-quote-summary]').forEach(el=>{el.textContent=plans+' plans · '+rows.length+' recorded quotes';});
    root.querySelector('[data-wp-quote-status]').textContent='Latest published dataset: '+latest+' UTC (latest observation); '+rows.length+' quotes. Individual dates appear in the table.';
    document.querySelectorAll('[data-wp-quote-date]').forEach(el=>{el.textContent='Latest published observation: '+latest+' UTC';});
  }
  document.querySelectorAll('[data-wp-review-provider]').forEach(root=>{
    const provider=root.dataset.wpReviewProvider;
    if(!providers[provider])return;
    fetch(providers[provider].url,{cache:'no-cache'}).then(res=>{if(!res.ok)throw Error('Fetch failed');return res.json();})
      .then(data=>apply(root,records(data,provider))).catch(()=>{ /* Keep dated static snapshot; never manufacture current data. */ });
  });
})();
