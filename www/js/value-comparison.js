(() => {
  'use strict';
  const form = document.getElementById('value-filters');
  const table = document.getElementById('value-table');
  if (!form || !table) return;
  const body = table.tBodies[0];
  const plans = Array.from(body.rows).map(row => ({row, provider:row.dataset.provider, ram:Number(row.dataset.ram), price:Number(row.dataset.price), intro:row.dataset.intro==='1', term:Number(row.dataset.term), ongoing:row.dataset.renewal===''?null:Number(row.dataset.renewal)}));
  const money = new Intl.NumberFormat('en-US', {style:'currency',currency:'USD'});
  const result = document.getElementById('value-result');
  const empty = document.getElementById('value-empty');
  const totalHeading = table.querySelector('[data-total-heading]');
  function render() {
    const m = Number(form.elements.months.value), ram = form.elements.ram.value, budget = form.elements.budget.value, billing = form.elements.billing.value, sort = form.elements.sort.value;
    totalHeading.textContent = `${m}-month total`;
    let count=0;
    const values = plans.map(p => {
      const total = p.intro ? (m>p.term && p.ongoing===null ? null : p.price*Math.min(m,p.term)+(p.ongoing??0)*Math.max(0,m-p.term)) : p.price*m;
      const average=total===null?null:total/m, unit=average===null?null:average/p.ram;
      const provider=form.elements.provider?.value||'all';
      const visible=(provider==='all'||p.provider===provider) && (ram==='all'||p.ram===Number(ram)) && (budget==='all'||(average!==null&&average<=Number(budget))) && (billing==='all'||(billing==='prepaid'?p.intro:!p.intro));
      p.row.hidden=!visible;
      if(visible) count++;
      for(const [metric,value] of Object.entries({total,average,unit})) {
        const cell=p.row.querySelector(`[data-metric="${metric}"]`);
        cell.textContent=value===null?'Not recorded':money.format(value);
        if(metric==='total') cell.dataset.label=`${m}-month total`;
      }
      return {...p,total,average,unit};
    });
    const key = p => sort==='ram'?-p.ram:sort==='renewal'?(p.ongoing??Infinity):(p[sort]??Infinity);
    values.sort((a,b)=>key(a)-key(b)||(a.average??Infinity)-(b.average??Infinity));
    values.forEach(p=>body.appendChild(p.row));
    result.textContent=`${count} of ${plans.length} tracked plans · ${m}-month usage period`;
    empty.hidden=count!==0;
    table.parentElement.hidden=count===0;
  }
  form.addEventListener('change',render);
  form.addEventListener('submit',event=>event.preventDefault());
  form.addEventListener('reset',()=>requestAnimationFrame(render));
  render();
})();
