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
  var showAll=false, showCatalog=false, mode='search', activeQuery='';
  var input=form.elements.query, advanced=root.querySelector('#finderAdvanced'), toggle=root.querySelector('.finder-advanced-toggle');
  var catalog=Array.isArray(window.VPSSearchCatalog)?window.VPSSearchCatalog:[];
  var catalogResult=root.querySelector('[data-catalog-results]');
  var hasPreset=false;

  /* Deep-linkable presets for route cards and future landing pages. */
  try {
    var qs=new URLSearchParams(window.location.search);
    ['workload','management','ram','game','gameSize','billing','budget'].forEach(function(name){
      var value=qs.get(name), control=form.elements[name];
      if(name==='workload'&&(value==='wordpress'||value==='woocommerce')) value='website';
      if(name==='management'&&value==='managed') value='any';
      if(!value||!control) return;
      var ok=Array.from(control.options||[]).some(function(o){return o.value===value&&!o.disabled;});
      if(ok) {control.value=value;hasPreset=true;}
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
    if(typeof pref==='number') return pref;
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
    if(values.workload==='game') return values.minRam?Math.max(values.ramMb||0,gameRam(values)):gameRam(values);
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
    return !target||(values.minRam?p.ramMb>=target:p.ramMb===target);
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

  function rank(values,products){
    var eligible=(products||computeProducts).filter(function(p){return eligibleByWorkload(p,values);});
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
    if(t&&p.ramMb!=null) out.push(values.minRam?gb(p.ramMb)+' / minimum '+gb(t):p.ramMb===t?gb(t)+' target RAM':gb(p.ramMb)+' vs '+gb(t)+' target');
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
    var label=mode==='search'?(values.workloadSpecified?'Workload match':'Price & spec match'):index===0?(item.exact?'Best match':'Closest match'):(item.exact?'Exact alternative':'Alternative');
    var verification=p.verificationStatus==='verified'?'Verified '+(p.verifiedAt===localISODate()?'today':fmtDate(p.verifiedAt)):'Partial verification';
    var renewal=p.renewalPrice!=null?'<span class="finder-card-renewal">Renews '+money(p.renewalPrice)+'/mo</span>':'';
    var upfront=p.priceType==='intro'&&p.billingModel==='prepaid'&&p.minimumTermMonths&&p.price!=null
      ?'<span class="finder-card-renewal">'+money(p.price*p.minimumTermMonths)+' estimated upfront</span>':'';
    var review=p.reviewUrl?'<a class="btn btn-secondary" href="'+p.reviewUrl+'">Review</a>':'';
    var cta=p.affiliateUrl?'<a class="btn btn-primary" href="'+p.affiliateUrl+'" target="_blank" rel="nofollow sponsored noopener">Open '+p.provider+'</a>':'<a class="btn btn-primary" href="'+p.merchantUrl+'" target="_blank" rel="noopener">View '+p.provider+'</a>';
    var lower=mode==='advanced'&&index>=3?'<p class="finder-result-note"><strong>Why it ranks lower:</strong> '+lowerRankReason(item,values)+'</p>':'';
    return '<article class="finder-match'+(index===0?' finder-match--best':'')+'">'+
      '<div class="finder-match-rank"><span>#'+(index+1)+'</span><strong>'+label+'</strong>'+((mode==='advanced'||values.workloadSpecified)?'<em>'+item.score+'% editorial fit</em>':'')+'</div>'+
      '<div class="finder-match-main"><div class="finder-match-title"><p>'+productTypeLabel(p)+' · '+p.provider+'</p><h3>'+p.product+'</h3></div><div class="finder-match-price"><strong>'+priceLabel(p)+'</strong>'+upfront+renewal+(window.VPSPromotions?window.VPSPromotions.finder(p):'')+'</div></div>'+
      '<div class="finder-match-specs">'+specChips(p).map(function(x){return '<span>'+x+'</span>';}).join('')+'</div>'+
      (mode==='advanced'||values.workloadSpecified?'<ul class="finder-match-reasons">'+why.map(function(x){return '<li>'+x+'</li>';}).join('')+'</ul>':'')+
      (p.id==='hostinger-kvm-1'?'<div class="finder-benchmark"><a href="/benchmarks/hostinger/kvm-1/">Independent benchmark →</a><br>Boston 2 · 14 Dec 2026 · 1,664.45 CPU events/s · 597.65 Mbps download<br>Actual first month €8.35 (separate purchase).</div>':'')+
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
        capacityHint.textContent='Exact RAM size is prioritized; other sizes may appear as alternatives.';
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

  // Search mode is a strict, deterministic parser. Unknown requirements are never certified.
  function escapeHTML(x){return String(x==null?'':x).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
  function parseQuery(raw){
    var t=raw.toLowerCase().replace(/[–—]/g,'-').replace(/\b(?:digital\s+ocean|rack\s+nerd)\b/g,function(m){return m.replace(/\s+/g,'');});
    var v={workload:'website',management:'any',ramMb:0,game:'other',gameSize:'small',billing:'any',budget:'flexible',minRam:true,workloadSpecified:false,providers:[],cpu:0,storage:0,storageType:'',region:'',plan:'',unknown:'',notes:[],labels:[],recognized:false};
    var rest=t;
    if(/\b(?:not|except|exclude|excluding|without)\b/.test(t)||/\d+\s*(?:-|to)\s*\d+/.test(t)){v.unsupported=true;v.notes.push('Exclusions and numeric ranges are not supported. Enter one positive requirement per specification.');}
    function take(re,fn){var m=rest.match(re);if(m){v.recognized=true;fn(m);rest=rest.replace(re,' ');return true;}return false;}
    function label(x){v.labels.push(x);}
    // Provider names are OR when more than one is given (comparison query).
    ['hostinger','digitalocean','vultr','racknerd','contabo','hetzner'].forEach(function(n){take(new RegExp('\\b'+n+'\\b','g'),function(){v.providers.push(n);});});
    if(v.providers.length)label('Provider: '+v.providers.join(' / '));
    take(/\bkvm\s*(\d+)\b/,function(m){v.plan='kvm '+m[1];label('Plan: '+v.plan.toUpperCase());});
    take(/\b(?:cpx|cx|cax)\s*\d+\b/,function(m){v.plan=m[0].replace(/\s/g,'');label('Plan: '+v.plan.toUpperCase());});
    // Storage before RAM, so 100 GB NVMe is not interpreted as memory.
    take(/(\d+(?:\.\d+)?)\s*(gb|gib|tb|tib)\s*(?:of\s+)?(nvme|ssd|storage|disk|hdd)\b/,function(m){v.storage=Number(m[1])*(m[2].startsWith('t')?1024:1);if(/nvme|ssd|hdd/.test(m[3]))v.storageType=m[3];});
    take(/\b(?:nvme|ssd|hdd|storage|disk)\s*(?:at least\s*|>=\s*)?(\d+(?:\.\d+)?)\s*(gb|gib|tb|tib)\b/,function(m){v.storage=Number(m[1])*(m[2].startsWith('t')?1024:1);if(/^(nvme|ssd|hdd)/.test(m[0]))v.storageType=m[0].split(/\s/)[0];});
    take(/\b(nvme|ssd|hdd)\b/,function(m){v.storageType=m[1];});
    if(v.storage||v.storageType)label('Storage: '+(v.storage?v.storage+' GB minimum ':'')+v.storageType.toUpperCase());
    take(/(?:\b(?:at least|minimum|exactly)\s+)?(\d+(?:\.\d+)?)\s*(gb|gib|mb|mib)\s*(?:of\s+)?(?:ram|memory)?\b/,function(m){v.ramMb=Number(m[1])*(m[2].startsWith('g')?1024:1);v.minRam=!/exactly/.test(m[0]);});
    take(/\b(?:ram|memory)\s*(?:>=\s*|at least\s*)?(\d+(?:\.\d+)?)\s*(gb|gib|mb|mib)\b/,function(m){v.ramMb=Number(m[1])*(m[2].startsWith('g')?1024:1);});
    if(v.ramMb)label('RAM '+(v.minRam?'≥ ':'= ')+gb(v.ramMb));
    take(/(\d+)\s*(?:v\s*cpu(?:s)?|cpu(?:s)?|cores?)\b/,function(m){v.cpu=Number(m[1]);});
    take(/\b(?:vcpu|cpu|cores?)\s*(?:>=\s*)?(\d+)\b/,function(m){v.cpu=Number(m[1]);});
    if(v.cpu)label('vCPU ≥ '+v.cpu);
    take(/(?:\b(?:under|below|less than|max(?:imum)?|budget|up to|within)\s*)?\$\s*(\d+(?:\.\d+)?)(?:\s*\/\s*mo(?:nth)?|\s+per month)?/,function(m){v.budget=Number(m[1]);});
    if(v.budget==='flexible')take(/\b(?:under|below|less than|max(?:imum)?|budget|up to|within)\s*(\d+(?:\.\d+)?)(?:\s*(?:usd|dollars?))?\b/,function(m){v.budget=Number(m[1]);});
    if(v.budget==='flexible')take(/\b(\d+(?:\.\d+)?)\s*(?:usd|dollars?)\b/,function(m){v.budget=Number(m[1]);});
    if(typeof v.budget==='number')label('Recorded USD/mo ≤ $'+v.budget);
    if(/(?:€|£|¥|\b(?:eur|gbp|cny|krw)\b)/.test(rest)){v.notes.push('Non-USD budgets are not converted by this tool.');v.unsupported=true;}
    if(/\b(?:yearly budget|per year|annually|annual budget)\b|\/yr\b/.test(rest)){v.notes.push('Annual budgets are not parsed; enter a monthly USD equivalent instead.');v.unsupported=true;}
    if(take(/\b(?:no\s+(?:long[- ]?)?prepay(?:ment)?|no commitment|pay as you go|no contract)\b/,function(){v.billing='flexible';})||take(/\b(?:hourly|per[- ]second)\b/,function(){v.billing='hourly';})||take(/\b(?:monthly|month to month|one month)\b/,function(){v.billing='monthly';})||take(/\b(?:prepaid|annual|yearly)\b/,function(){v.billing='prepaid';}))label('Billing: '+v.billing);
    take(/\b(?:self[- ]managed|unmanaged|root access)\b/,function(){v.management='self';label('Self-managed');});
    take(/\b(?:control panel|hpanel|panel[- ]assisted)\b/,function(){v.management='panel';label('Control panel');});
    take(/\b(?:fully managed|managed)\b/,function(){v.notes.push('Fully managed VPS is not covered by this compute catalog.');v.unsupported=true;});
    take(/\b(?:minecraft|palworld|rust|valheim|cs2|gaming|game server|games?)\b/,function(m){v.workload='game';v.workloadSpecified=true;v.game=['minecraft','palworld','rust','valheim','cs2'].includes(m[0])?m[0]:'other';});
    if(v.workload==='game'){take(/\b(small|medium|large)\b/,function(m){v.gameSize=m[1];});label('Game: '+v.game+' ('+v.gameSize+')');v.notes.push('Game sizing is an editorial baseline, not a measured game benchmark.');}
    else if(take(/\b(?:wordpress|woocommerce|cms|website|web hosting)\b/,function(m){v.workload='website';v.workloadSpecified=true;v.workloadTerm=m[0];}))label('Workload: '+v.workloadTerm);
    else if(take(/\b(?:docker|n8n|python|node\.?js|mysql|nginx|redis|developer|api|automation|app)\b/,function(m){v.workload='developer';v.workloadSpecified=true;v.workloadTerm=m[0];}))label('Workload: '+v.workloadTerm);
    else if(take(/\b(?:temporary|test server|short[- ]lived)\b/,function(){v.workload='temporary';v.workloadSpecified=true;}))label('Workload: temporary');
    take(/\b(?:germany|german|frankfurt|europe|eu|boston(?:\s*2)?|usa|us|united states|japan|tokyo|singapore|hong kong|malaysia|korea|seoul|asia|uk|united kingdom|london|india|brazil|canada|australia|netherlands|france|finland|helsinki)\b/,function(m){v.region=m[0].replace(/\s+/g,' ');if(v.region==='german')v.region='germany';label('Region: '+v.region);v.notes.push('Plan-level region availability is not verified. Only recorded regional evidence is shown; check availability at checkout.');});
    take(/\b(?:windows|gpu|dedicated cpu|dedicated cores?|ipv6 only)\b/,function(m){v.notes.push('Unsupported requirement: '+m[0]+'.');v.unsupported=true;});
    if(v.workloadSpecified&&v.workload!=='game'&&!v.ramMb){v.ramMb=2048;label('Editorial starting RAM ≥ 2 GB');v.notes.push('The default 2 GB floor is a light-workload editorial starting point, not an application benchmark. Enter your own RAM target for a different workload.');}
    // Consume only common connective words; retain the rest as an explicit uncertainty.
    rest=rest.replace(/\b(?:vps|cloud|server|servers|hosting|plan|plans|find|show|me|a|an|the|for|with|and|or|vs|versus|compare|best|cheap|cheapest|affordable|budget|need|want|i|to|of|in|at|on|is|which|what|can|run|monthly|month|per|mo|ram|memory|cpu|vcpu|core|cores|minimum|at least|under|up to|maximum|usd|dollars?)\b/g,' ').replace(/[\s,.:;!?+\-()/≥=>]+/g,' ').trim();
    v.unknown=rest;
    if(rest)v.notes.push('Not interpreted: “'+rest+'”. Results match recognized conditions only.');
    if(!v.recognized&&/\b(?:cheap|cheapest|affordable|best|vps|server|cloud)\b/.test(t)&&!rest){v.recognized=true;label('Browse recorded plans');}
    return v;
  }
  function regionMatch(p,v,extra){if(!v.region)return true;var r=v.region;
    if(extra&&p.region==='germany')return ['germany','europe','eu'].includes(r);
    // A purchased instance in Boston is evidence of the sampled location, not live inventory.
    return !extra&&p.id==='hostinger-kvm-1'&&['boston','boston 2','us','usa','united states'].includes(r);
  }
  function strictMatch(p,v,extra){
    if(v.unsupported||!v.recognized)return false;
    if(v.providers.length&&!v.providers.includes(p.providerId))return false;
    if(v.plan&&p.product.toLowerCase().replace(/\s+/g,'').indexOf(v.plan.replace(/\s+/g,''))<0)return false;
    var ram=v.workload==='game'?Math.max(v.ramMb||0,gameRam(v)):v.ramMb;
    if(ram&&(p.ramMb==null||(v.minRam?p.ramMb<ram:p.ramMb!==ram)))return false;
    if(v.cpu&&(p.vCpu==null||p.vCpu<v.cpu))return false;
    if(typeof v.budget==='number'&&(p.price==null||p.price>v.budget))return false;
    if(v.billing==='hourly'&&!p.hourlyAvailable)return false;
    if(v.billing==='monthly'&&p.billingModel!=='monthly')return false;
    if(v.billing==='prepaid'&&p.billingModel!=='prepaid')return false;
    if(v.billing==='flexible'&&!['monthly','hourly','per-second','monthly-cap'].includes(p.billingModel))return false;
    if(!extra&&(!eligibleByWorkload(p,v)||!managementEligible(p,v)))return false;
    if(extra&&v.management!=='any')return false;
    if(extra){
      if(v.storage||v.storageType){var options=String(p.storage||'').toLowerCase().split(/\s+or\s+/);if(!options.some(function(z){var m=z.match(/(\d+)\s*gb\s*(\w+)/);return m&&Number(m[1])>=v.storage&&(!v.storageType||m[2]===v.storageType);}))return false;}
    }else if((v.storage&&(!p.storageGb||p.storageGb<v.storage))||(v.storageType&&String(p.storageType).toLowerCase()!==v.storageType))return false;
    return regionMatch(p,v,extra);
  }
  function renderCatalogCard(p){
    var price=p.priceType==='intro'?money(p.price)+'/mo equivalent':p.priceType==='monthly-cap'?money(p.price)+'/mo cap':money(p.price)+'/mo';
    return '<article class="finder-match"><div class="finder-match-rank"><strong>Recorded offer · not scored</strong></div><div class="finder-match-main"><div class="finder-match-title"><p>'+escapeHTML(p.provider)+'</p><h3>'+escapeHTML(p.product)+'</h3></div><div class="finder-match-price"><strong>'+price+'</strong>'+ (p.annualPrice?'<span class="finder-card-renewal">'+money(p.annualPrice)+' due for 12 months</span>':'')+'<span class="finder-card-renewal">'+(p.renewalPrice==null?'Renewal unverified':'Recorded ongoing '+money(p.renewalPrice)+'/mo')+'</span></div></div><div class="finder-match-specs"><span>'+gb(p.ramMb)+'</span><span>'+p.vCpu+' vCPU</span><span>'+escapeHTML(p.storage)+'</span></div><p class="finder-result-note">'+escapeHTML(p.scope)+' '+escapeHTML(p.tax)+'</p><div class="finder-match-meta"><span>Recorded '+fmtDate(p.verifiedAt)+'</span></div><div class="finder-match-actions"><a class="btn btn-secondary" href="'+escapeHTML(p.reviewUrl)+'">Pricing details</a></div></article>';
  }
  function render(){
    var values=mode==='search'?parseQuery(activeQuery):currentValues();
    if(mode==='advanced')updateFields(values);
    var matches=mode==='search'?computeProducts.filter(function(p){return strictMatch(p,values,false);}):computeProducts;
    var extra=mode==='search'?catalog.filter(function(p){return strictMatch(p,values,true);}).sort(function(a,b){return a.price-b.price;}):[];
    var ranked=rank(values,matches);
    if(mode==='search'&&!values.workloadSpecified)ranked.sort(function(a,b){return a.product.price-b.product.price;});
    var exactCount=ranked.filter(function(x){return x.exact;}).length;
    var shown=showAll?ranked:ranked.slice(0,3);
    result.hidden=false;
    if(summary)summary.textContent=mode==='search'?('“'+activeQuery+'” · '+(ranked.length+extra.length)+' matching recorded plan'+(ranked.length+extra.length===1?'':'s')+(values.labels.length?' · '+values.labels.join(' · '):'')):(computeProducts.length+' VPS and cloud plans across '+providerCount+' providers · '+exactCount+' exact matches · '+shown.length+' shown');
    if(verified)verified.textContent=verificationText();
    if(warning){
      var msg='';
      if(mode==='search'){
        if(!values.recognized)msg='No supported search condition detected. Try a provider, RAM, CPU, USD budget or workload.';
        else if(!ranked.length&&!extra.length)msg='No matching recorded plan. Try fewer constraints or browse pricing. No unmatched plan is presented as an exact result.';
        if(values.notes.length)msg+=(msg?' ':'')+values.notes.join(' ');
      }else{
        if(!ranked.length)msg='No product in the current database supports this workload.';
        else if(!exactCount)msg='No exact match. The ranking shows closest alternatives.';
        if(values.workload==='game')msg+=(msg?' ':'')+'Game-server sizing is an editorial baseline, not a benchmark.';
      }
      warning.hidden=!msg;warning.textContent=msg;
    }
    if(list)list.innerHTML=shown.map(function(x,i){return renderCard(x,i,values);}).join('')+showMoreControl(ranked.length);
    if(catalogResult)catalogResult.innerHTML=extra.length?'<h3 class="finder-catalog-heading">Additional price &amp; spec matches ('+extra.length+')</h3><p class="finder-catalog-note">No workload scores or independent benchmark data. Confirm availability and application fit before purchase.</p><div class="finder-catalog-list">'+(showCatalog?extra:extra.slice(0,3)).map(renderCatalogCard).join('')+(extra.length>3?'<div class="finder-show-more"><button type="button" class="btn btn-secondary" data-catalog-more aria-expanded="'+showCatalog+'">'+(showCatalog?'Show top 3 offers':'Show all '+extra.length+' offers')+'</button></div>':'')+'</div>':'';
  }
  function resetMore(){showAll=false;showCatalog=false;}
  function search(){activeQuery=input.value.trim();if(!activeQuery){result.hidden=true;input.focus();return;}mode='search';resetMore();render();}
  function openAdvanced(open){advanced.hidden=!open;toggle.setAttribute('aria-expanded',String(open));if(open)updateFields(currentValues());}
  form.addEventListener('submit',function(e){e.preventDefault();if(e.submitter&&e.submitter.value==='advanced'){mode='advanced';resetMore();render();}else search();});
  form.addEventListener('change',function(e){if(e.target!==input)updateFields(currentValues());});
  toggle.addEventListener('click',function(){openAdvanced(advanced.hidden);});
  root.querySelectorAll('[data-query]').forEach(function(b){b.addEventListener('click',function(){input.value=b.dataset.query;search();});});
  root.querySelector('[data-finder-close]').addEventListener('click',function(){result.hidden=true;input.focus({preventScroll:true});});
  list.addEventListener('click',function(e){if(e.target.closest('[data-finder-show-more]')){showAll=!showAll;render();}});
  catalogResult.addEventListener('click',function(e){if(e.target.closest('[data-catalog-more]')){showCatalog=!showCatalog;render();}});
  // Old links with named filter params continue to work. Ordinary homepage stays compact.
  var qParam=new URLSearchParams(location.search).get('q');
  if(qParam){input.value=qParam.slice(0,180);search();}
  else if(hasPreset){mode='advanced';openAdvanced(true);render();}
})();
