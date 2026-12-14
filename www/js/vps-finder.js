(function(){
  var root=document.querySelector('[data-vps-finder]');
  var data=window.VPSFinderIndex;
  if(!root||!data||!Array.isArray(data.products)) return;
  var computeProducts=data.products.filter(isCompute);
  var providerCount=new Set(computeProducts.map(function(p){return p.provider;})).size;
  var form=root.querySelector('#vpsFinderForm');
  var result=root.querySelector('#vpsFinderResult');
  if(!form||!result) return;

  var summary=result.querySelector('[data-result-summary]');
  var warning=result.querySelector('[data-result-warning]');
  var list=result.querySelector('[data-result-list]');
  var verified=result.querySelector('[data-result-verified]');
  var managementField=root.querySelector('[data-field-management]');
  var ramField=root.querySelector('[data-field-ram]');
  var gameField=root.querySelector('[data-field-game]');
  var gameSizeField=root.querySelector('[data-field-game-size]');
  var capacityHint=root.querySelector('[data-capacity-hint]');
  var showAll=false;

  /* Deep-linkable presets for route cards and future landing pages. */
  try {
    var qs=new URLSearchParams(window.location.search);
    ['workload','management','ram','game','gameSize','billing','budget'].forEach(function(name){
      var value=qs.get(name), control=form.elements[name];
      if(name==='workload'&&(value==='wordpress'||value==='woocommerce')) value='website';
      if(name==='management'&&value==='managed') value='any';
      if(!value||!control) return;
      var ok=Array.from(control.options||[]).some(function(o){return o.value===value&&!o.disabled;});
      if(ok) control.value=value;
    });
  } catch(e) {}

  function money(n){
    if(n==null||Number.isNaN(Number(n))) return 'Price unavailable';
    var v=Number(n), decimals=Math.round(v*100)%100?2:0;
    return '$'+v.toFixed(decimals);
  }
  function gb(mb){ if(mb==null) return null; return mb<1024?mb+' MB':(mb/1024)+' GB'; }
  function fmtDate(iso){
    var d=new Date(iso+'T12:00:00');
    if(Number.isNaN(d.getTime())) return iso;
    return new Intl.DateTimeFormat('en-US',{day:'numeric',month:'short',year:'numeric'}).format(d);
  }
  function localISODate(){
    var d=new Date(), y=d.getFullYear(),m=String(d.getMonth()+1).padStart(2,'0'),day=String(d.getDate()).padStart(2,'0');
    return y+'-'+m+'-'+day;
  }
  function verificationText(){
    var checked=computeProducts.filter(function(p){return p.verificationStatus==='verified'&&p.verifiedAt;});
    var latest=checked.map(function(p){return p.verifiedAt;}).sort().pop();
    if(!latest) return 'Verification date unavailable';
    var latestCount=checked.filter(function(p){return p.verifiedAt===latest;}).length;
    var partialCount=computeProducts.filter(function(p){return p.verificationStatus==='partial';}).length;
    var base=latestCount+' plans '+(localISODate()===latest?'verified today':'last verified '+fmtDate(latest));
    if(partialCount) base+=' · '+partialCount+' partial';
    return base;
  }
  document.querySelectorAll('[data-daily-price-status]').forEach(function(el){el.textContent=verificationText();});

  function productTypeLabel(p){
    var map={vps:'VPS',cloud_compute:'Cloud compute',managed_vps:'Managed VPS'};
    return map[p.productType]||p.productType;
  }
  function storageLabel(p){
    if(p.storageGb==null) return null;
    var type=p.storageType&&p.storageType!=='managed'?' '+String(p.storageType).toUpperCase():'';
    return p.storageGb+' GB'+type+' storage';
  }
  function priceLabel(p){
    if(p.price==null) return 'Price unavailable';
    if(p.priceType==='intro') return money(p.price)+'/mo intro';
    if(p.priceType==='monthly-cap') return '~'+money(p.price)+'/mo';
    return money(p.price)+'/mo';
  }
  function billingLabel(p){
    if(p.priceType==='intro'&&p.minimumTermMonths) return p.minimumTermMonths+'-month intro term';
    if(p.billingModel==='prepaid') return 'Prepaid';
    if(p.billingModel==='per-second') return 'Per-second / monthly cap';
    if(p.hourlyAvailable) return 'Hourly';
    if(p.billingModel==='monthly') return 'Monthly';
    return p.billingModel||'Billing n/a';
  }
  function isCompute(p){ return ['vps','cloud_compute','managed_vps'].indexOf(p.productType)>=0; }

  function budgetLimit(pref){
    return {under10:10,under25:25,under50:50,under100:100}[pref]||null;
  }
  function budgetFit(p,pref){
    var limit=budgetLimit(pref); if(!limit||p.price==null) return 100;
    if(p.price<=limit) return 100;
    var over=(p.price-limit)/limit;
    return Math.max(0,Math.round(100-over*105));
  }
  function billingFit(p,pref){
    if(pref==='any') return 100;
    if(pref==='hourly') return p.hourlyAvailable?100:5;
    if(pref==='monthly') return p.billingModel==='monthly'?100:(p.billingModel==='prepaid'?35:75);
    if(pref==='prepaid') return p.billingModel==='prepaid'?100:45;
    return 70;
  }
  function ramFit(p,target){
    if(!target||p.ramMb==null) return 55;
    if(p.ramMb===target) return 100;
    if(p.ramMb>target){ var up=p.ramMb/target; return Math.max(50,Math.round(90-(up-1)*18)); }
    var down=target/p.ramMb; return Math.max(0,Math.round(72-(down-1)*42));
  }

  function gameProfile(id){ return (data.gameProfiles||[]).find(function(x){return x.id===id;})||(data.gameProfiles||[])[0]; }
  function gameRam(values){
    var g=gameProfile(values.game), key='ram_'+values.gameSize+'_mb';
    return g&&g[key]?g[key]:4096;
  }
  function targetRam(values){
    if(values.workload==='game') return gameRam(values);
    return values.ramMb;
  }
  function eligibleByWorkload(p,values){
    return values.workload!=='game'||!!p.platform.game_server;
  }
  function managementEligible(p,values){
    if(values.management==='panel') return p.managementLevel==='panel-assisted';
    if(values.management==='self') return p.managementLevel==='self-managed';
    return true;
  }
  function exact(p,values){
    if(!eligibleByWorkload(p,values)||!managementEligible(p,values)) return false;
    var limit=budgetLimit(values.budget);
    if(limit&&(p.price==null||p.price>limit)) return false;
    if(values.billing==='hourly'&&!p.hourlyAvailable) return false;
    if(values.billing==='monthly'&&p.billingModel!=='monthly') return false;
    if(values.billing==='prepaid'&&p.billingModel!=='prepaid') return false;
    var target=targetRam(values);
    return !target||p.ramMb===target;
  }
  function valueFit(p,pool){
    if(p.price==null) return 45;
    var priced=pool.filter(function(x){return x.price!=null;}); if(!priced.length) return 50;
    var min=Math.min.apply(null,priced.map(function(x){return x.price;}));
    var max=Math.max.apply(null,priced.map(function(x){return x.price;}));
    if(max===min) return 100;
    return Math.round(100-((p.price-min)/(max-min))*50);
  }

  function currentValues(){
    var fd=new FormData(form);
    var workload=fd.get('workload')||'website';
    return {
      workload:workload,management:workload==='website'?(fd.get('management')||'any'):'any',
      ramMb:parseInt(fd.get('ram')||'4096',10),
      game:fd.get('game')||'minecraft',gameSize:fd.get('gameSize')||'small',
      billing:fd.get('billing')||'any',budget:fd.get('budget')||'under25'
    };
  }

  function rank(values){
    var eligible=computeProducts.filter(function(p){return eligibleByWorkload(p,values);});
    var preferred=eligible.filter(function(p){return managementEligible(p,values);});
    var pool=preferred.length?preferred:eligible;
    return pool.map(function(p){
      var workload=p.scores&&p.scores[values.workload]!=null?p.scores[values.workload]:50;
      var cap=ramFit(p,targetRam(values)), mgmt=managementEligible(p,values)?100:0, bill=billingFit(p,values.billing), budget=budgetFit(p,values.budget), value=valueFit(p,pool);
      var weights=values.workload==='game'?{work:0.25,cap:0.35,mgmt:0.10,bill:0.10,budget:0.12,value:0.08}:{work:0.30,cap:0.20,mgmt:0.20,bill:0.10,budget:0.12,value:0.08};
      var total=workload*weights.work+cap*weights.cap+mgmt*weights.mgmt+bill*weights.bill+budget*weights.budget+value*weights.value;
      if(p.verificationStatus==='partial') total-=2;
      return {product:p,score:Math.max(0,Math.min(99,Math.round(total))),exact:exact(p,values),capacity:cap};
    }).sort(function(a,b){
      if(b.exact!==a.exact) return Number(b.exact)-Number(a.exact);
      if(b.score!==a.score) return b.score-a.score;
      return (a.product.price==null?999999:a.product.price)-(b.product.price==null?999999:b.product.price);
    });
  }

  function reasons(item,values){
    var p=item.product, out=[];
    out.push(productTypeLabel(p));
    var t=targetRam(values);
    if(t&&p.ramMb!=null) out.push(p.ramMb===t?gb(t)+' target RAM':gb(p.ramMb)+' vs '+gb(t)+' target');
    var limit=budgetLimit(values.budget);
    if(limit&&p.price!=null) out.push(p.price<=limit?'Within $'+limit+' budget':'Over budget by '+money(p.price-limit));
    if(values.billing==='hourly') out.push(p.hourlyAvailable?'Hourly billing fits':'Not hourly');
    if(values.management==='panel') out.push(p.managementLevel==='panel-assisted'?'Control panel fit':'No hosting panel');
    else if(values.management==='self') out.push(p.managementLevel==='self-managed'?'Root / cloud control':'Managed service');
    if(values.workload==='game') out.push('Game sizing baseline: '+gb(gameRam(values)));
    return out.slice(0,5);
  }
  function specChips(p){
    var xs=[];
    if(p.ramMb!=null) xs.push(gb(p.ramMb));
    if(p.vCpu!=null) xs.push(p.vCpu+' vCPU');
    var storage=storageLabel(p); if(storage) xs.push(storage);
    return xs;
  }
  function lowerRankReason(item,values){
    var p=item.product;
    var limit=budgetLimit(values.budget);
    if(limit&&p.price!=null&&p.price>limit) return 'This plan is over the selected monthly budget.';
    if(values.billing==='hourly'&&!p.hourlyAvailable) return 'This plan does not match the selected hourly billing preference.';
    return 'Another plan scores better on the selected mix of workload fit, capacity, billing, price, and verified data.';
  }
  function renderCard(item,index,values){
    var p=item.product, why=reasons(item,values);
    var label=index===0?(item.exact?'Best match':'Closest match'):(item.exact?'Exact alternative':'Alternative');
    var verification=p.verificationStatus==='verified'?'Verified '+(p.verifiedAt===localISODate()?'today':fmtDate(p.verifiedAt)):'Partial verification';
    var renewal=p.renewalPrice!=null?'<span class="finder-card-renewal">Renews '+money(p.renewalPrice)+'/mo</span>':'';
    var upfront=p.priceType==='intro'&&p.billingModel==='prepaid'&&p.minimumTermMonths&&p.price!=null
      ?'<span class="finder-card-renewal">'+money(p.price*p.minimumTermMonths)+' estimated upfront</span>':'';
    var review=p.reviewUrl?'<a class="btn btn-secondary" href="'+p.reviewUrl+'">Review</a>':'';
    var cta=p.affiliateUrl?'<a class="btn btn-primary" href="'+p.affiliateUrl+'" target="_blank" rel="nofollow sponsored noopener">Open '+p.provider+'</a>':'<a class="btn btn-primary" href="'+p.merchantUrl+'" target="_blank" rel="noopener">View '+p.provider+'</a>';
    var lower=index>=3?'<p class="finder-result-note"><strong>Why it ranks lower:</strong> '+lowerRankReason(item,values)+'</p>':'';
    return '<article class="finder-match'+(index===0?' finder-match--best':'')+'">'+
      '<div class="finder-match-rank"><span>#'+(index+1)+'</span><strong>'+label+'</strong><em>'+item.score+'% match</em></div>'+
      '<div class="finder-match-main"><div class="finder-match-title"><p>'+productTypeLabel(p)+' · '+p.provider+'</p><h3>'+p.product+'</h3></div><div class="finder-match-price"><strong>'+priceLabel(p)+'</strong>'+upfront+renewal+(window.VPSPromotions?window.VPSPromotions.finder(p):'')+'</div></div>'+
      '<div class="finder-match-specs">'+specChips(p).map(function(x){return '<span>'+x+'</span>';}).join('')+'</div>'+
      '<ul class="finder-match-reasons">'+why.map(function(x){return '<li>'+x+'</li>';}).join('')+'</ul>'+
      lower+
      '<div class="finder-match-meta"><span>'+billingLabel(p)+'</span><span>'+verification+'</span></div>'+
      '<div class="finder-match-actions">'+review+cta+'</div></article>';
  }

  function updateFields(values){
    var game=values.workload==='game';
    if(managementField) managementField.hidden=values.workload!=='website';
    if(ramField) ramField.hidden=game;
    if(gameField) gameField.hidden=!game;
    if(gameSizeField) gameSizeField.hidden=!game;
    if(capacityHint){
      if(game){
        var gp=gameProfile(values.game);
        capacityHint.textContent='Sizing baseline: '+gb(gameRam(values))+' RAM for '+(gp?gp.label:'this game')+'. Mods, maps, and player count can require more.';
      } else {
        capacityHint.textContent='RAM is treated as a hard capacity target when an exact size exists.';
      }
    }
  }

  function showMoreControl(total){
    if(total<=3) return '';
    var label=showAll?'Show top 3':'Show all '+total+' matches';
    return '<div style="grid-column:1/-1;display:flex;justify-content:center;margin-top:2px">'+
      '<button type="button" class="btn btn-secondary" data-finder-show-more aria-expanded="'+(showAll?'true':'false')+'">'+label+'</button>'+
      '</div>';
  }

  function render(){
    var values=currentValues(); updateFields(values);
    var ranked=rank(values), exactCount=ranked.filter(function(x){return x.exact;}).length;
    var shown=showAll?ranked:ranked.slice(0,3);
    if(summary){
      var shownText=showAll?'all '+ranked.length+' shown':(ranked.length>3?'top 3 of '+ranked.length+' shown':ranked.length+' shown');
      summary.textContent=computeProducts.length+' VPS and cloud plans across '+providerCount+' providers · '+exactCount+' exact match'+(exactCount===1?'':'es')+' · '+shownText;
    }
    if(verified) verified.textContent=verificationText();
    if(warning){
      var msg='';
      if(!ranked.length) msg='No product in the current database supports this workload and management combination yet.';
      else if(!exactCount) msg='No product satisfies every selected constraint. The ranking shows the closest trade-offs instead of inventing an exact answer.';
      if(values.workload==='game') msg+=(msg?' ':'')+'Game-server sizing is an editorial baseline, not a benchmark result.';
      warning.hidden=!msg; warning.textContent=msg;
    }
    if(list) list.innerHTML=shown.map(function(x,i){return renderCard(x,i,values);}).join('')+showMoreControl(ranked.length);
    result.classList.remove('finder-result--updated'); void result.offsetWidth; result.classList.add('finder-result--updated');
  }

  form.addEventListener('submit',function(e){e.preventDefault();showAll=false;render();});
  form.addEventListener('change',function(){showAll=false;render();});
  if(list){
    list.addEventListener('click',function(e){
      var btn=e.target.closest('[data-finder-show-more]');
      if(!btn) return;
      showAll=!showAll;
      render();
      if(!showAll) result.scrollIntoView({behavior:'smooth',block:'nearest'});
    });
  }
  render();
})();
