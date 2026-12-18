#!/usr/bin/env python3
"""Regenerate pricing pages and marked review data blocks from local JSON. No network."""
import json, re, html, datetime, collections
from promotion_ui import offers_from, note as seasonal_note, sync as sync_promotions
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; WWW=ROOT/'www'; DB=ROOT/'database'; BASE='https://www.vpscomparison.com'; TODAY=datetime.date.today().isoformat()
def load(p): return json.loads(p.read_text(encoding='utf-8'))
def e(s): return html.escape(str(s),quote=True)
def money(n): return '$'+f'{n:,.2f}'
products={p['id']:p for p in map(load,sorted((DB/'products').glob('*.json')))}
sources={s['id']:s for s in load(DB/'sources/sources.json')}
aff=load(DB/'affiliate/affiliate-links.json')
rows=load(DB/'pricing/current.json'); prices=collections.defaultdict(dict)
for r in rows:
 if r['currency']!='USD' or r.get('region_id') is not None: continue
 k=r['price_type']; p=r['product_id']; assert p in products
 if k in prices[p]: raise ValueError(f'Duplicate global USD record: {p} {k}')
 prices[p][k]=r
offers=offers_from(DB)
def seasonal(p):
 r=offers.get(p['id']); q=prices[p['id']].get('intro'); ren=prices[p['id']].get('renewal')
 if r and q and ren and q['price']==r['price'] and q['term_months']==r['term_months'] and ren['price']==r['renewal_price']:
  return seasonal_note(r)
 return ''
names={'hostinger':'Hostinger','digitalocean':'DigitalOcean','vultr':'Vultr','kinsta':'Kinsta','wpengine':'WP Engine'}
slug=lambda k:'wp-engine' if k=='wpengine' else k
url=lambda k:'/pricing/'+slug(k)+'/'
review=lambda k:'/reviews/'+slug(k)+'/'
core=['hostinger','digitalocean','vultr']; groups={k:sorted([p for p in products.values() if p['provider_id']==k and (k!='hostinger' or p['family_id']=='hostinger-kvm')],key=lambda p:(p['resources'].get('ram_mb') or 0,p['resources'].get('vcpu') or 0, p['id'])) for k in names}
for k in ['kinsta','wpengine']: groups[k].sort(key=lambda p:prices[p['id']]['list']['price'])
primary=lambda p:prices[p['id']].get('intro') or prices[p['id']].get('monthly-cap') or prices[p['id']]['list']
def rate(p): return primary(p)['price']
def dates(ps): return sorted({r['observed_at'] for p in ps for r in prices[p['id']].values()})
def status(ps): return 'Price records dated '+', '.join(dates(ps))+'. '+ 'Recorded verification is not a live checkout check.'
def source(r):
 s=sources.get(r['source_id']); return f'<a href="{e(s["url"])}">{e(r["observed_at"])}</a>' if s else e(r['observed_at'])
def price_source(p,r):
 offer=offers.get(p['id'])
 if seasonal(p) and offer:
  return f'<a href="{e(offer["source_url"])}">{e(offer["observed_at"])}</a> · campaign<br><small>Catalog: {source(r)}</small>'
 return source(r)
def resource(p):
 r=p['resources']; return f'{r["ram_mb"]/1024:g} GB / {r["vcpu"]} vCPU' if r.get('ram_mb') else 'Managed WordPress'
def link(p):
 a=next((x for x in aff if x.get('active') and x.get('provider_id')==p['provider_id'] and x.get('family_id')==p['family_id'] and not x.get('product_id')),None)
 return f'<a class="btn btn-primary" href="{e(a["affiliate_url"])}" rel="nofollow sponsored noopener" target="_blank">Visit provider</a>' if a else f'<a class="btn btn-secondary" href="{e(p["merchant_url"])}" rel="noopener" target="_blank">Official plans</a>'
def table(headers,body):
 return '<div class="pricing-scroll" tabindex="0" role="region" aria-label="Scrollable price table"><table><thead><tr>'+''.join(f'<th scope="col">{e(h)}</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{c}</td>' for c in row)+'</tr>' for row in body)+'</tbody></table></div>'
def storage(p):
 r=p['resources']; return (f'{r["storage_gb"]} GB {e(r.get("storage_type") or "")}' if r.get('storage_gb') is not None else 'Not recorded')
def price_table(ps):
 b=[]
 for p in ps:
  rs=prices[p['id']]; r=primary(p); kind=r['price_type']; term=r.get('term_months'); label='intro / mo' if kind=='intro' else 'monthly cap' if p['provider_id'] in ['vultr','digitalocean'] else 'list / mo equivalent' if p['provider_id']=='wpengine' else 'list / mo'
  more=[]
  if kind=='intro': more.append(f'{term} months; {money(r["price"]*term)} first term'); ren=rs.get('renewal'); more.append(f'{money(ren["price"])} / mo renewal' if ren else 'Renewal not recorded')
  if 'hourly' in rs: more.append('$'+str(rs['hourly']['price'])+' / hr'+(' equivalent' if p['provider_id']=='digitalocean' else ' base'))
  if p['provider_id']=='wpengine': more.append('Annual base '+money(r['price']*12))
  rr=p['resources']; capacity=[f'{rr[x]:,} {label}' for x,label in [('bandwidth_gb','GB transfer'),('sites','site(s)'),('monthly_visits','estimated visits/mo'),('server_bandwidth_gb','GB server transfer'),('cdn_bandwidth_gb','GB CDN transfer')] if rr.get(x) is not None]; b.append([e(names[p['provider_id']]+' '+p['name']),e(resource(p)),storage(p)+'<br>'+'<br>'.join(map(e,capacity)),f'<strong>{money(r["price"])}</strong> {label}'+seasonal(p), '<br>'.join(map(e,more)) or 'Monthly list',price_source(p,r)+'<br>'+e(r['verification_status'])])
 return table(['Plan','Recorded price','Billing details','RAM / CPU','Storage / capacity','Source date'],[[x[0],x[3],x[4],x[1],x[2],x[5]] for x in b])
def cost(p,m):
 r=primary(p); term=r.get('term_months') or 1; ren=prices[p['id']].get('renewal'); return r['price']*min(term,m)+ren['price']*max(0,m-term) if r['price_type']=='intro' and ren else r['price']*m
def cost_table(ps):
 return table(['Plan','12 months','24 months','36 months','48 months'],[[e(names[p['provider_id']]+' '+p['name'])]+[money(cost(p,m)) for m in [12,24,36,48]] for p in ps])
# Only genuine recorded checks, excluding sources explicitly marked as backfill.
# Preserve all raw records in database; publish only baseline and changes.
history=collections.defaultdict(dict)
def eligible(r):
 src=sources.get(r.get('source_id'),{})
 note=(str(src.get('notes',''))+' '+str(r.get('notes',''))).lower()
 return r.get('currency')=='USD' and r.get('region_id') is None and r.get('verification_status')=='verified' and bool(src) and not any(x in note for x in ('backfill','no live checkout was run','no live check was run'))
for path in sorted((DB/'pricing/history').glob('*.json')):
 for r in load(path):
  if eligible(r): history[(r['product_id'],r['price_type'])][r['observed_at']]=r
for r in rows:
 if eligible(r): history[(r['product_id'],r['price_type'])][r['observed_at']]=r

def series_for(p,kind):
 return sorted(history[(p['id'],kind)].values(),key=lambda r:r['observed_at'])
def signature(r): return (r['price'],r.get('term_months'),r.get('billing_period'))
def hist(ps):
 summaries=[]; changes=[]
 for p in ps:
  for kind in [primary(p)['price_type']]+(['renewal'] if 'renewal' in prices[p['id']] else []):
   rr=series_for(p,kind)
   if not rr: continue
   first,last=rr[0],rr[-1]; events=[first]; prev=first
   for r in rr[1:]:
    if signature(r)!=signature(prev): events.append(r)
    prev=r
   label=names[p['provider_id']]+' '+p['name']+' / '+kind
   summaries.append([e(label),money(last['price']),money(min(r['price'] for r in rr)),e(first['observed_at']),source(last),str(len(events)-1)])
   prev=None
   for r in events:
    changes.append([e(label),source(r),money(prev['price']) if prev else '—',money(r['price']),e(str(r.get('term_months') or '—')), 'Baseline' if prev is None else ('Price changed' if prev['price']!=r['price'] else 'Billing terms changed')]);prev=r
 if not summaries:return '<p>No eligible verified price records available.</p>'
 return '<p>Only the first observation and changes in price or billing terms are shown. Unchanged observations are retained in the source database, not repeated here. Observed lows are not all-time or promotional lows; gaps in the record do not establish continuous pricing. Explicit backfills and partial records are excluded.</p>'+table(['Plan / rate type','Last recorded','Observed low','First observation','Last observation','Changes'],summaries)+'<details class="history-archive"><summary>View baseline and price changes</summary>'+table(['Plan / rate type','Date / source','Previous','New','Term (months)','Event'],changes)+'</details><p><a href="/black-friday/">Black Friday &amp; Cyber Monday price tracker</a></p>'

def seasonal_offers(year):
 # Keep the official observation date distinct from the event-day third-party report.
 offers=load(DB/'promotions'/'black-friday.json')
 result=[]; evidence=[]
 for r in offers:
  if r.get('year')!=year: continue
  required=['provider','plan','currency','price','price_basis','term','renewal','region','observed_at','expires','source_url','product_id','baseline_date','baseline_price','term_months','upfront','advertised_discount_pct','advertised_reference_price']
  if r.get('verification_status')!='verified' or any(r.get(k) is None or r.get(k)=='' for k in required) or not r['source_url'].startswith('https://'):
   raise ValueError('Incomplete or unverified seasonal offer: '+str(r))
  p=products[r['product_id']]; prev=next(x for x in series_for(p,'intro') if x['observed_at']==r['baseline_date'])
  assert prev['price']==r['baseline_price'] and prev['term_months']==r['term_months'] and prev['currency']==r['currency']
  assert abs(r['upfront']-r['price']*r['term_months'])<.01
  saving=(prev['price']-r['price'])/prev['price']*100
  actual='Unchanged (0%)' if abs(saving)<.00001 else (f'{saving:.2f}% lower' if saving>0 else f'{-saving:.2f}% higher')
  result.append([e(r['provider']+' '+r['plan'])+'<br>'+e(resource(p)),money(r['price'])+'/mo',money(r['upfront']),e(r['renewal']),money(r['advertised_reference_price'])+' · '+str(r['advertised_discount_pct'])+'% off',money(prev['price'])+'<br>'+source(prev),e(actual)])
  evidence.append([e(r['plan']),money(r['event_day_report_price'])+'/mo',f'<a href="{e(r["event_day_report_url"])}" rel="noopener">{e(r["event_day_report_date"])} · third-party report</a>',money(r['price'])+'/mo',f'<a href="{e(r["source_url"])}" rel="noopener">{e(r["observed_at"])} · official listing</a>'])
 if not result: return '<p>No verified offers recorded for this event yet.</p>'
 r=next(x for x in offers if x['year']==year)
 return ('<p><strong>Hostinger campaign: '+e(r['starts'])+' to '+e(r['expires'])+'.</strong> Official offer observed '+e(r['observed_at'])+'. Availability after the stated end date is unverified. Prices in USD, before taxes, with 24 months paid upfront. Confirm regional pricing and checkout terms before buying.</p>'+table(['Plan','Sale monthly rate','First invoice (24 mo)','Renewal','Advertised reference / discount','Pre-sale tracked rate','Actual change'],result)+'<p><strong>Actual savings:</strong> only KVM 2 is cheaper than our September 28 observation, by $0.20 per month ($4.80 per 24 months). Advertised discounts are measured against merchant reference prices, not our observed pre-sale rates. No claim is made about the lowest price throughout the sale.</p><p>'+link(products[r['product_id']])+' <a href="'+e(r['source_url'])+'" rel="noopener">Official campaign terms and prices</a> · <a href="/pricing/hostinger/">Full Hostinger cost comparison</a></p><p>We may earn a commission through sponsored provider links at no extra cost to you.</p><h3>Black Friday day evidence vs later official check</h3>'+table(['Plan','Reported Nov 27 rate','Historical evidence','Dec 13 rate','Official verification'],evidence)+'<p>November 27 prices are attributed to a third-party report; we did not capture an original checkout or official snapshot that day. December 13 is our official public-page observation, not a backdated event-day record.</p>')

def seasonal_reference():
 b=[]
 coverage=load(DB/'promotions'/'coverage-2026.json')
 for p in baseline:
  if p['provider_id']=='hostinger': continue
  kind=primary(p)['price_type']; rr=series_for(p,kind); before=[r for r in rr if r['observed_at']<'2026-11-27']; after=[r for r in rr if r['observed_at']>'2026-11-30']; a=before[-1] if before else None; z=after[0] if after else None
  cov=next(x for x in coverage if x['provider']==names[p['provider_id']])
  b.append([e(names[p['provider_id']]+' '+p['name']),money(a['price'])+'<br>'+source(a) if a else 'Not recorded','No verified seasonal plan rate found',money(z['price'])+'<br>'+source(z) if z else 'Not recorded',f'<a href="{url(p["provider_id"])}">Pricing guide</a> · <a href="{e(cov["source_url"])}">Coverage reference</a>'])
 return table(['Tracked plan','Pre-event catalog rate','Seasonal offer status','Post-event catalog rate','Details'],b)

header=re.search(r'<header\b.*?</header>',(WWW/'index.html').read_text(),re.S).group(); footer=re.search(r'<footer\b.*?</footer>',(WWW/'index.html').read_text(),re.S).group()
newpages={}
def section(title,body):return f'<section class="container section-block"><div class="section-head"><h2>{e(title)}</h2></div><div class="card prose pricing-content">{body}</div></section>'
def page(path,title,desc,body,crumb='Pricing'):
 canonical=BASE+path; breadcrumbs=[{'@type':'ListItem','position':1,'name':'Home','item':BASE+'/'}]
 if path!='/pricing/' and path.startswith('/pricing/'):breadcrumbs.append({'@type':'ListItem','position':2,'name':'Pricing','item':BASE+'/pricing/'})
 breadcrumbs.append({'@type':'ListItem','position':len(breadcrumbs)+1,'name':title,'item':canonical})
 schema=json.dumps({'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':breadcrumbs},ensure_ascii=False).replace('<','\\u003c')
 h=f'''<!doctype html><html lang="en"><head><!-- Google Tag Manager --><script async src="https://www.googletagmanager.com/gtm.js?id=GTM-PX5P6XWM"></script><script>  window.dataLayer = window.dataLayer || [];  function gtag(){{dataLayer.push(arguments);}}  gtag('js', new Date());</script><!-- End Google Tag Manager --><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} | VPS Comparison</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{canonical}"><meta property="og:type" content="website"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{canonical}"><link rel="stylesheet" href="/css/main.css?v=20261203"><link rel="stylesheet" href="/css/pricing.css?v=2"><link rel="icon" href="/favicon.svg" type="image/svg+xml"><script type="application/ld+json">{schema}</script></head><body>{header}<main><section class="page-hero"><div class="container"><div class="breadcrumb"><a href="/">Home</a> / {('<a href="/pricing/">Pricing</a> / ' if path.startswith('/pricing/') and path!='/pricing/' else '<a href="/vs/">Comparisons</a> / ' if path.startswith('/vs/') else '')}{e(title)}</div><h1>{e(title)}</h1><p class="lead">{e(desc)}</p></div></section>{body}</main>{footer}<script src="/js/mobile-nav.js?v=20260825c"></script><script src="/js/pricing-calculator.js?v=2" defer></script><script src="/js/value-comparison.js?v=2" defer></script></body></html>'''
 out=WWW/path.strip('/')/'index.html';out.parent.mkdir(parents=True,exist_ok=True); old=out.read_text() if out.exists() else None;out.write_text(h,encoding='utf-8');newpages[path]=old!=h
baseline=[products[i] for i in ['hostinger-kvm-1','vultr-hp-4gb','digitalocean-basic-4gb']]
baseline_by_provider={p['provider_id']:p for p in baseline}
assert set(baseline_by_provider)==set(core), 'Baseline provider mismatch'
allvps=[p for k in core for p in groups[k]]
calcdata=[{'name':names[p['provider_id']]+' '+p['name'],'id':p['id'],'price':rate(p),'intro':primary(p)['price_type']=='intro','term':primary(p).get('term_months') or 1,'renewal':prices[p['id']].get('renewal',{}).get('price')} for p in allvps]
calc='<form id="pricing-calculator" class="pricing-controls"><label>Plan<select name="plan">'+''.join(f'<option value="{e(p["id"])}">{e(p["name"])}</option>' for p in calcdata)+'</select></label><label>Usage period<select name="months">'+''.join(f'<option value="{m}"'+(' selected' if m==24 else '')+f'>{m} months</option>' for m in [12,24,36,48])+'</select></label><div class="pricing-total" aria-live="polite"><strong data-total>'+money(cost(allvps[0],24))+'</strong><span data-note>Estimated usage cost</span></div></form><script id="pricing-data" type="application/json">'+json.dumps(calcdata).replace('<','\\u003c')+'</script><p>Continuous use, before taxes, backups, licences or overages. Prepaid costs are allocated over the usage period; actual cash due may cover a full term. Renewal prices are assumed unchanged, not guaranteed.</p>'
providerlinks=''.join(f'<li><a href="{url(k)}">{names[k]} pricing</a> · <a href="{review(k)}">Review</a></li>' for k in names)
def value_comparison(ps):
    headers=['Plan','RAM / CPU','Storage','Starting rate / mo','Ongoing rate / mo','24-month total','Avg. $ / mo','Avg. $ / GB RAM / mo','First term / billing','Source date']
    b=[]
    for p in sorted(ps,key=lambda p:cost(p,24)/24):
        r=primary(p); ren=prices[p['id']].get('renewal'); intro=r['price_type']=='intro'; term=r.get('term_months') or 1; ram=p['resources']['ram_mb']/1024; monthly=rate(p); ongoing=ren['price'] if ren else (None if intro else monthly); total=cost(p,24); avg=total/24
        billing=f'{term} months prepaid: {money(monthly*term)} due' if intro else ('Hourly; listed monthly cap' if p['provider_id']=='vultr' else 'Per-second; listed monthly cap')
        cells=[f'<strong>{e(names[p["provider_id"]]+" "+p["name"])}</strong><br><a href="{url(p["provider_id"])}">Pricing details</a>',e(resource(p)),storage(p),money(monthly)+(' intro' if intro else ' cap')+(seasonal(p) or '<small class="seasonal-regular">Catalog rate · no verified Black Friday price</small>'),money(ongoing)+(' renewal' if intro else ' cap') if ongoing is not None else 'Not recorded',money(total),money(avg),money(avg/ram),e(billing),price_source(p,r)]
        attrs=f'data-ram="{ram}" data-price="{monthly}" data-intro="{int(intro)}" data-term="{term}" data-renewal="{ongoing if ongoing is not None else ""}" data-provider="{p["provider_id"]}"'
        b.append(f'<tr {attrs}>'+''.join(f'<td data-label="{e(h)}"'+(f' data-metric="{metric}"' if metric else '')+'>'+v+'</td>' for h,v,metric in zip(headers,cells,['','','','','','total','average','unit','','']))+'</tr>')
    opts=lambda values,default: ''.join(f'<option value="{v}"'+(' selected' if v==default else '')+f'>{e(label)}</option>' for v,label in values)
    controls='<form id="value-filters" class="pricing-controls value-controls"><label>Exact RAM size<select name="ram">'+opts([('all','All RAM sizes')]+[(str(x),f'{x:g} GB') for x in [.5,1,2,4,8,16,32]],'4')+'</select></label><label>Max average monthly budget<select name="budget">'+opts([('all','Any budget')]+[(str(x),f'${x} / mo') for x in [5,10,15,25,50,100]],'all')+'</select></label><label>Usage period<select name="months">'+opts([(str(x),f'{x} months') for x in [12,24,36,48]],'24')+'</select></label><label>Billing model<select name="billing">'+opts([('all','All billing models'),('flex','No long prepayment'),('prepaid','Prepaid only')],'all')+'</select></label><label>Sort by<select name="sort">'+opts([('average','Lowest average monthly cost'),('unit','Lowest cost per GB RAM'),('ram','Most RAM'),('renewal','Lowest ongoing monthly rate')],'average')+'</select></label><div class="value-reset"><button class="btn btn-secondary" type="reset">Reset filters</button></div></form>'
    return '<p>Compare the same RAM size or find plans within a monthly budget. The budget uses allocated cost over the selected period, not the first invoice. '+status(ps)+'</p>'+controls+'<p id="value-result" role="status">'+str(len(ps))+' tracked plans. Enable JavaScript to filter and sort.</p><div class="pricing-scroll value-scroll" tabindex="0" role="region" aria-label="VPS value comparison"><table id="value-table"><thead><tr>'+''.join(f'<th scope="col"'+(' data-total-heading' if i==5 else '')+'>'+e(h)+'</th>' for i,h in enumerate(headers))+'</tr></thead><tbody>'+''.join(b)+'</tbody></table></div><p id="value-empty" hidden>No matching plans in our tracked dataset. Increase your budget, change RAM size or choose a different billing model.</p><p><strong>How to read this:</strong> Average cost includes recorded renewal rates after the initial term, when applicable. Cost per GB measures RAM price only, not CPU, disk or real-world performance. Continuous full-month use is assumed. Taxes, extras and future rate changes are excluded. Prepaid invoices may cover more months than the selected usage period.</p><p><a href="/#vps-finder">Compare by workload in VPS Finder</a> · <a href="/use-cases/wordpress-hosting/">WordPress hosting options</a></p>'
value_section=section('Compare VPS by RAM, budget and total cost',value_comparison(allvps)).replace('<section class="container section-block">','<section class="container section-block" id="value-comparison">',1)
page('/pricing/','VPS Price Comparison & Cost Calculator','Compare recorded VPS plan prices, upfront terms, renewal rates and monthly caps. Find a plan by RAM, budget and long-term cost.',value_section+section('VPS cost calculator',calc)+section('Compare 4 GB VPS plans',f'<p>{status(baseline)} Same RAM does not imply equivalent CPU or performance.</p>'+price_table(baseline)+'<p><strong>Allocated usage cost:</strong> Hostinger requires payment for the full prepaid term even when you use it for only 12 months. Other figures use the listed monthly caps.</p>'+cost_table(baseline))+section('Provider pricing guides','<ul>'+providerlinks+'<li><a href="/black-friday/">Black Friday &amp; Cyber Monday VPS tracker</a></li></ul><p>Kinsta and WP Engine are managed WordPress services, not self-managed VPS plans.</p><p><a href="/vs/hostinger-vs-vultr/">Hostinger vs Vultr</a> · <a href="/vs/hostinger-vs-digitalocean/">Hostinger vs DigitalOcean</a> · <a href="/use-cases/wordpress-hosting/">WordPress VPS guide</a> · <a href="/about/">Methodology</a></p>'))

copy={'hostinger':('Hostinger VPS Pricing: Intro & Renewal Costs','Compare KVM 1, 2, 4 and 8, recorded upfront term and renewal rates.','Hostinger KVM is prepaid. Compare the full term due at checkout, then renewal; it is not hourly cloud compute.'),'digitalocean':('DigitalOcean Droplet Pricing: Basic VPS Costs','Compare Basic Droplets from 512 MiB to 16 GiB, monthly caps and hourly equivalents.','Basic Droplets are self-managed cloud VMs. The recorded hourly equivalent is not a separate hourly billing model: the source package records per-second billing. Backups, storage and transfer overages are excluded.'),'vultr':('Vultr VPS Pricing: High Performance Cloud Compute','Compare recorded High Performance base rates, monthly caps and hourly prices.','The tracked AMD High Performance family is not every Vultr plan. Region and availability can change the final rate. A stopped instance may still incur charges.'),'kinsta':('Kinsta Pricing: Managed WordPress Plan Costs','Compare recorded single-site list prices and managed WordPress capacity.','These are managed WordPress services, not VPS instances. Temporary promotions are excluded from list-price totals. The data is older than the VPS snapshot; confirm the current offer.'),'wpengine':('WP Engine Pricing: Startup & Professional Costs','Compare recorded annual-base monthly equivalents for managed WordPress plans.','WP Engine is managed WordPress hosting, not a VPS. The recorded monthly equivalents are derived from annual base pricing, not guaranteed month-to-month checkout rates. Coupons are excluded.')}
for k,ps in groups.items():
 title,desc,intro=copy[k]; pick=baseline_by_provider[k] if k in core else ps[0]
 body=section('Recorded plans and prices',f'<p>{e(intro)} {status(ps)}</p>'+price_table(ps))+section('Long-term cost',cost_table(ps)+'<p>Allocation at recorded base rates. Excludes optional services, taxes and future price changes. For prepaid plans actual invoice timing differs.</p>')+section('Before you buy',f'<p><a href="{review(k)}">Read the full {names[k]} review</a> · <a href="/pricing/">Compare VPS prices and calculate cost</a> · <a href="/about/">Data methodology</a></p>{link(pick)}<p>Some provider buttons are affiliate links. We may earn a commission at no extra cost to you. Check the merchant for live availability and checkout pricing.</p>')
 if k=='hostinger': body+=section('2026 Black Friday offer record','<p>Official 24-month promotional pricing was checked on December 13, 2026. Compare all four KVM plans, advertised discounts and observed pre-sale savings in the <a href="/black-friday/">Black Friday deals tracker</a>.</p>')
 body+=section('Price changes',hist(ps))
 page(url(k),title,desc,body)
for k in ['vultr','digitalocean']:
 ps=[baseline_by_provider['hostinger'],baseline_by_provider[k]]; other=names[k]; path='/vs/hostinger-vs-'+k+'/'
 body=section('4 GB plan comparison',f'<p>{status(ps)} Compare matched RAM, not equivalent performance.</p>'+price_table(ps))+section('Cost over time',cost_table(ps)+'<p>Continuous use at recorded rates. Hostinger requires the prepaid term; the alternative allows usage-based billing. Actual cash flow and additional services differ.</p>')+section('Which billing model fits?',f'<p>Hostinger is a candidate for an always-on Linux website if you accept prepayment and panel-assisted management. {other} is a candidate for self-managed developer workloads, short-lived instances or infrastructure that may need to be recreated. Neither price table establishes a performance winner.</p><p>Compare CPU, disk, region, backup charges and workload requirements before choosing. Independent comparative benchmarks are not yet available.</p><p><a href="{url("hostinger")}">Hostinger pricing</a> · <a href="{url(k)}">{other} pricing</a> · <a href="/pricing/">VPS cost calculator</a></p>'+link(ps[0])+' '+link(ps[1])+'<p>Affiliate disclosure: We may earn a commission from sponsored links, at no extra cost to you.</p>')
 page(path,f'Hostinger vs {other}: VPS Pricing & Billing Compared',f'Compare Hostinger KVM 1 and {other} 4 GB cloud plans, prepaid renewal terms, usage-based billing and recorded costs.',body)
# Permanent seasonal page; do not infer sale prices from ordinary observations.
page('/black-friday/','VPS Black Friday 2026 Deals & Real Savings Tracker','Compare verified Hostinger KVM Black Friday prices, upfront and renewal costs against pre-sale rates. Track seasonal VPS offers and historical evidence.',
 section('2026 Black Friday & Cyber Monday offers',seasonal_offers(2026))+
 section('Vultr and DigitalOcean: regular price references',seasonal_reference()+'<p>No verified public seasonal plan price found for these tracked VPS plans as of December 13. This does not rule out private offers or credits. Catalog records before and after the event are not Black Friday quotations.</p>')+
 section('Next event: 2027','<p>Black Friday: 26 November 2027. Cyber Monday: 29 November 2027.</p>'+seasonal_offers(2027)+'<p><a class="btn btn-primary" href="/pricing/">Compare recorded VPS prices</a></p>')+
 section('How we compare seasonal offers','<p>We match the plan, currency, region scope and billing term where available. We separate reference discounts, observed pre-sale rates, the initial invoice and renewal. Unknown promotions are not inferred from ordinary prices. <a href="/about/">Our methodology</a>.</p>'))

# Replace marked blocks in existing reviews; keep prose and existing URL.
for k,ps in groups.items():
 f=WWW/review(k).strip('/')/'index.html'; txt=f.read_text(); block=f'<!-- PRICING:START -->'+price_table(ps)+f'<p>{status(ps)} <a href="{url(k)}">Full {names[k]} pricing and long-term cost</a>.</p><!-- PRICING:END -->'
 txt,n=re.subn(r'<!-- PRICING:START -->.*?<!-- PRICING:END -->',lambda m:block,txt,flags=re.S)
 history_block=f'<section id="price-history" class="history-archive"><h2>Price changes</h2><p>See recorded price changes, observed lows and the latest observation in our <a href="{url(k)}">{names[k]} pricing guide</a>. Repeated daily prices are no longer displayed here.</p><p><a href="/black-friday/">Black Friday &amp; Cyber Monday tracker</a></p></section>'
 txt=re.sub(r'<details class="history-archive" id="price-history">.*?</details>',lambda m:history_block,txt,flags=re.S)
 txt=txt.replace('>Historical records</a>','>Price changes</a>')
 if n and txt!=f.read_text():
  f.write_text(txt,encoding='utf-8');newpages[review(k)]=True
for path in sync_promotions(WWW,offers): newpages[path]=True
# Maintain actual URL inventory; preserve dates of untouched existing pages.
import xml.etree.ElementTree as ET
ns='http://www.sitemaps.org/schemas/sitemap/0.9'; ET.register_namespace('',ns); root=ET.parse(WWW/'sitemap.xml').getroot(); existing={x.find(f'{{{ns}}}loc').text:x for x in root}
for f in sorted(WWW.rglob('index.html')):
 path='/' if f.parent==WWW else '/'+f.parent.relative_to(WWW).as_posix()+'/'; loc=BASE+path
 if loc not in existing:
  node=ET.SubElement(root,f'{{{ns}}}url');ET.SubElement(node,f'{{{ns}}}loc').text=loc;ET.SubElement(node,f'{{{ns}}}lastmod').text=TODAY
 elif newpages.get(path):
  existing[loc].find(f'{{{ns}}}lastmod').text=TODAY
ET.indent(root); ET.ElementTree(root).write(WWW/'sitemap.xml',encoding='utf-8',xml_declaration=True)
(WWW/'sitemap.txt').write_text('\n'.join(x.find(f'{{{ns}}}loc').text for x in root)+'\n')
print(f'Generated 9 pricing/comparison/seasonal pages from {len(rows)} price records; {len(root)} sitemap URLs.')

# V2.6: extend the base generated pages with additional provider/offer catalog.
import runpy
runpy.run_path(str(ROOT/'tools/extend_catalog.py'),run_name='__main__')
