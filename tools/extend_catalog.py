#!/usr/bin/env python3
"""Generate additional provider guides, offers, and searchable comparison rows from one local JSON file. No network."""
from pathlib import Path
import json,re,html,datetime,xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]; W=ROOT/'www'; D=ROOT/'database'; data=json.loads((D/'catalog-extension/catalog.json').read_text()); providers={p['id']:p for p in data['providers']}; plans=data['plans']; oldaff=json.loads((D/'affiliate/affiliate-links.json').read_text()); today=data['observed_at']; base='https://www.vpscomparison.com'; changed=set()
def e(s):return html.escape(str(s),quote=True)
def money(n):return f'${n:,.2f}' if n is not None else 'Not recorded'
def read(path):return (W/path).read_text(encoding='utf-8')
def put(path,s):
 f=W/path; f.parent.mkdir(parents=True,exist_ok=True); old=f.read_text(encoding='utf-8') if f.exists() else None
 if old!=s:f.write_text(s,encoding='utf-8'); changed.add(path)
def insert(path,marker,content,anchor):
 s=read(path); start=f'<!-- V26:{marker}:START -->'; end=f'<!-- V26:{marker}:END -->'; block=start+content+end
 if start in s:s=re.sub(re.escape(start)+'.*?'+re.escape(end),lambda _:block,s,flags=re.S)
 else:
  assert anchor in s,(path,anchor);s=s.replace(anchor,block+anchor,1)
 put(path,s)
def a(url,label):return f'<a href="{e(url)}">{e(label)}</a>'
def cta(p):
 # Only a user-configured, active affiliate URL may override the merchant destination.
 provider=providers[p['provider_id']]; affiliate=next((x['affiliate_url'] for x in oldaff if x.get('active') and x.get('provider_id')==provider['id'] and x.get('product_id')==p['id'] and x.get('affiliate_url','').startswith('https://')),None)
 affiliate=affiliate or (provider.get('affiliate_url') if provider.get('affiliate_status')=='active' and str(provider.get('affiliate_url')).startswith('https://') else None)
 return f'<a class="btn btn-primary provider-plan-cta" href="{e(affiliate or p["official_url"])}" rel="{"nofollow sponsored noopener" if affiliate else "noopener"}" target="_blank">View plans</a>'
def section(title,body):return f'<section class="container section-block"><div class="section-head"><h2>{e(title)}</h2></div><div class="card prose pricing-content">{body}</div></section>'
def table(headers,rows):return '<div class="pricing-scroll" tabindex="0" role="region" aria-label="Scrollable comparison table"><table><thead><tr>'+''.join(f'<th scope="col">{e(h)}</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{c}</td>' for c in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def card_links():return '<p>'+ ' · '.join(a('/pricing/'+k+'/',p['name']+' pricing') for k,p in providers.items())+' · '+a('/promotions/','Promotions & credits')+'</p>'
def nav(s):return s.replace('<a href="/pricing/">VPS Pricing</a>','<a href="/pricing/">VPS Pricing</a><a href="/promotions/">Offers</a>') if '<a href="/promotions/">Offers</a>' not in s else s
header=nav(re.search(r'<header\b.*?</header>',read('index.html'),re.S).group());footer=re.search(r'<footer\b.*?</footer>',read('index.html'),re.S).group()
def page(path,title,desc,body):
 url=base+'/'+path.removesuffix('index.html'); breadcrumb={'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':1,'name':'Home','item':base+'/'},{'@type':'ListItem','position':2,'name':title,'item':url}]}
 put(path,f'<!doctype html><html lang="en"><head><!-- Google Tag Manager --><script async src="https://www.googletagmanager.com/gtm.js?id=GTM-PX5P6XWM"></script><script>  window.dataLayer = window.dataLayer || [];  function gtag(){{dataLayer.push(arguments);}}  gtag('js', new Date());</script><!-- End Google Tag Manager --><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} | VPS Comparison</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{url}"><link rel="stylesheet" href="/css/main.css?v=20261203"><link rel="stylesheet" href="/css/pricing.css?v=2.7"><link rel="icon" href="/favicon.svg"><script type="application/ld+json">{json.dumps(breadcrumb)}</script></head><body>{header}<main><section class="page-hero"><div class="container"><div class="breadcrumb"><a href="/">Home</a> / {e(title)}</div><h1>{e(title)}</h1><p class="lead">{e(desc)}</p></div></section>{body}</main>{footer}<script src="/js/mobile-nav.js?v=20260825c"></script></body></html>')
for k,p in providers.items():
 pp=[x for x in plans if x['provider_id']==k]; rows=[]
 for x in pp:
  rate=money(x['annual_price'])+'/year ('+money(x['price'])+'/mo equivalent)' if x['kind']=='annual_special' else money(x['price'])+'/mo'
  rows.append([e(x['name']),f'{x["ram"]:g} GB / {x["cpu"]} vCPU',e(x['storage']),rate,money(x['renewal'])+'/mo' if x['renewal'] is not None else 'Unverified',e(x['scope'])+' '+a(x['source_url'],'Price source')+(' · '+a(x['spec_source'],'Specs') if x.get('spec_source') else '')+(' · '+a(x['corroboration'],'Recent corroboration') if x.get('corroboration') else ''),cta(x)])
 body=section('Recorded plans',f'<p>Checked {today}. Public USD listings, not live checkout quotations. Taxes and optional extras excluded. No independent benchmarks yet.</p>'+table(['Plan','RAM / CPU','Storage','Rate','Ongoing rate','Conditions and source','Provider'],rows).replace('<table>', '<table class="provider-plan-table">', 1))
 if k=='racknerd': body+=section('Annual specials vs Black Friday','<p>Annual payment is required for these specials. Renewal prices are not confirmed; cost projections beyond the first year are left blank. Black Friday stock was zero in the cart when checked; those plans are archived and excluded from purchasable comparisons. The newer specials may have different CPUs and storage, so price differences are not like-for-like discounts.</p>'+a('/black-friday/','2026 Black Friday archive'))
 if k=='contabo':body+=section('Monthly vs longer contracts',table(['Plan','Monthly contract','12-month contract / mo','24-month contract / mo'],[[e(x['name']),money(x['price']),money(x['contract_12']),money(x['contract_24'])] for x in pp])+'<p>Contract rates are not assumed to be prepaid invoice amounts or future renewal rates. The main comparison uses monthly-contract rates to avoid mixing billing terms. Regional surcharges, taxes and any setup fees should be checked at checkout.</p>')
 if k=='hetzner':body+=section('Germany vs Helsinki','<p>'+e(data['regional_notices'][0]['description'])+' '+a(data['regional_notices'][0]['source_url'],'Official announcement')+'. The comparison uses the published German CPX22 server-only rate, not a Finland estimate. IPv4, backups and VAT may add cost.</p>')
 body+=section('Compare alternatives',card_links()+'<p>'+a('/pricing/','Compare all recorded VPS plans')+' · '+a('/about/','Methodology')+'. Prices do not establish performance rankings. Some outbound links may be affiliate links; recommendation order is not based on commission.</p>')
 page('pricing/'+k+'/index.html',p['name']+' VPS Pricing & Billing',f'Compare recorded {p["name"]} VPS specifications, contract costs, availability and source dates.',body)
# Promotion hub: credits never applied to long-term costs.
creditrows=[[e(x['provider_id'].title()),money(x['amount']),e(x['validity']),e(x['conditions']),a(x['source_url'],'Source')+' · '+a(x['offer_url'],'Offer terms')] for x in data['credits']]
page('promotions/index.html','VPS Promotions, Annual Deals & Signup Credits','Track seasonal VPS offers, annual specials and conditional signup credits separately from normal server prices.',section('Seasonal offers', '<p>Hostinger and RackNerd recorded Black Friday offers, including sold-out archives.</p>'+a('/black-friday/','Black Friday & Cyber Monday price tracker'))+section('Annual specials and contract discounts','<p>RackNerd annual specials start at $21.99/year in the recorded public listing. Contabo lists separate monthly, 12-month and 24-month contracts. Neither is automatically a Black Friday discount.</p>'+card_links())+section('New customer credits',table(['Provider','Credit','Validity','Conditions','Source'],creditrows)+'<p>Credits are not recurring plan discounts and are not deducted from the comparison calculator. Eligibility and expiry may vary by account.</p>')+section('Regional price changes','<p>'+e(data['regional_notices'][0]['description'])+' '+a(data['regional_notices'][0]['source_url'],'Official announcement')+'</p>'))
# Append real plan rows to the existing dynamic comparison and calculator.
p='pricing/index.html';s=read(p); s=re.sub(r'<!-- V26:ROWS:START -->.*?<!-- V26:ROWS:END -->','',s,flags=re.S)
headers=['Plan','RAM / CPU','Storage','Starting rate / mo','Ongoing rate / mo','24-month total','Avg. $ / mo','Avg. $ / GB RAM / mo','First term / billing','Source date']; rows=[]
for x in plans:
 intro=x['kind']=='annual_special'; ongoing=x['renewal']; total=None if intro else x['price']*24; avg=None if total is None else total/24; unit=None if avg is None else avg/x['ram']; prov=providers[x['provider_id']]; kind='Annual special' if intro else 'Monthly contract' if x['provider_id']=='contabo' else 'Monthly cap (Germany)'
 cells=[f'<strong>{e(prov["name"]+" "+x["name"])}</strong><br>'+a('/pricing/'+prov['id']+'/','Pricing details'),f'{x["ram"]:g} GB / {x["cpu"]} vCPU',e(x['storage']),money(x['price'])+f'<small class="seasonal-regular">{e(kind)} · {e(x["tax"])}</small>',money(ongoing),money(total),money(avg),money(unit),(money(x['annual_price'])+' due for 12 months; renewal unverified' if intro else e(x['scope'])),a(x['source_url'],x['observed_at'])]
 attrs=f'data-ram="{x["ram"]}" data-price="{x["price"]}" data-intro="{int(intro)}" data-term="{x["term"]}" data-renewal="{ongoing if ongoing is not None else ""}" data-provider="{prov["id"]}"'
 rows.append('<tr '+attrs+'>'+''.join(f'<td data-label="{e(h)}"'+(f' data-metric="{m}"' if m else '')+'>'+v+'</td>' for h,v,m in zip(headers,cells,['','','','','','total','average','unit','','']))+'</tr>')
s=re.sub(r'(<table id="value-table".*?<tbody>)(.*?)(</tbody>)',lambda m:m[1]+m[2]+'<!-- V26:ROWS:START -->'+''.join(rows)+'<!-- V26:ROWS:END -->'+m[3],s,count=1,flags=re.S)
for size in [6,12]:
 if f'<option value="{size}">{size} GB</option>' not in s:s=s.replace('<option value="8">8 GB</option>',('<option value="6">6 GB</option><option value="8">8 GB</option>' if size==6 else '<option value="8">8 GB</option><option value="12">12 GB</option>'),1)
s=re.sub(r'<!-- V26:OPTIONS:START -->.*?<!-- V26:OPTIONS:END -->','',s,flags=re.S)
s=re.sub(r'(<select name="plan">.*?)(</select>)',lambda m:m[1]+'<!-- V26:OPTIONS:START -->'+''.join(f'<option value="{e(x["id"])}">{e(providers[x["provider_id"]]["name"]+" "+x["name"])}</option>' for x in plans)+'<!-- V26:OPTIONS:END -->'+m[2],s,count=1,flags=re.S)
def calc(m):
 old=[x for x in json.loads(m[2]) if x['id'] not in {y['id'] for y in plans}]; new=[dict(id=x['id'],name=providers[x['provider_id']]['name']+' '+x['name'],price=x['price'],intro=x['kind']=='annual_special',term=x['term'],renewal=x['renewal']) for x in plans];return m[1]+json.dumps(old+new)+m[3]
s=re.sub(r'(<script id="pricing-data" type="application/json">)(.*?)(</script>)',calc,s,flags=re.S)
if 'name="provider"' not in s:
 options=''.join(f'<option value="{k}">{e(n)}</option>' for k,n in [('hostinger','Hostinger'),('digitalocean','DigitalOcean'),('vultr','Vultr')]+[(k,x['name']) for k,x in providers.items()])
 s=s.replace('<div class="value-reset">','<label>Provider<select name="provider"><option value="all">All providers</option>'+options+'</select></label><div class="value-reset">',1)
s=re.sub(r'<p id="value-result" role="status">.*?</p>',f'<p id="value-result" role="status">{15+len(plans)} tracked plans. Enable JavaScript to filter and sort.</p>',s,count=1)
s=s.replace('/js/value-comparison.js?v=2"','/js/value-comparison.js?v=26"').replace('/js/pricing-calculator.js?v=2"','/js/pricing-calculator.js?v=26"');put(p,s)
insert(p,'MORE',section('More providers and offers',card_links()+'<p>Eight additional plan records are included in the RAM and budget comparison above. Annual offers with unverified renewals have no projected cost beyond 12 months. Select 12 months to compare their first-term cost. Hetzner Germany excludes IPv4 and VAT. Signup credits are not deducted from these costs.</p>'),'</main>')
archive=table(['RackNerd plan','RAM / CPU','Storage','Black Friday annual price','Monthly equivalent','Availability'],[[e(x['name']),f'{x["ram"]:g} GB / {x["cpu"]} vCPU',e(x['storage']),money(x['annual_price'])+'/yr',money(x['annual_price']/12)+'/mo','Sold out · '+a(x['source_url'],'Official cart')] for x in data['seasonal_archive']])
insert('black-friday/index.html','RACK',section('RackNerd Black Friday 2026 · sold-out archive','<p>Official annual offers checked '+today+'. All five listed zero stock. The following are historical offer records, not current purchase recommendations. Renewal unverified; no matched pre-sale baseline. </p>'+archive+'<p>'+a('/pricing/racknerd/','See newer RackNerd annual specials')+' · '+a('/promotions/','Other promotions and signup credits')+'</p>'),'</main>')
for p in ['index.html','reviews/index.html','guides/best-europe-vps-2026/index.html']:
 insert(p,'DISCOVERY',section('More VPS price comparisons',card_links()+'<p>Compare additional providers by recorded configuration and cost. The workload Finder retains its existing scored dataset until the new providers have comparable workload and region evidence.</p>'),'</main>')
for p in ['pricing/vultr/index.html','pricing/digitalocean/index.html','reviews/vultr/index.html','reviews/digitalocean/index.html']:
 x=next(x for x in data['credits'] if x['provider_id'] in p);insert(p,'CREDIT',section('New customer credit','<p>'+money(x['amount'])+' · '+e(x['validity'])+'. '+e(x['conditions'])+' Not a recurring discount. '+a(x['source_url'],'Official documentation')+' · '+a('/promotions/','Compare offers')+'</p>'),'</main>')
# Put added brands next to the original homepage pricing cards and link from Finder intro.
home=read('index.html'); home=re.sub(r'<!-- V26:HOME-CARDS:START -->.*?<!-- V26:HOME-CARDS:END -->','',home,flags=re.S)
extra=''.join(f'<a class="card card--article" href="/pricing/{k}/"><h3>{e(providers[k]["name"])} pricing</h3><p>{e(desc)}</p></a>' for k,desc in [('racknerd','Annual specials and first-year invoice costs.'),('contabo','Monthly contracts and larger RAM plans.'),('hetzner','Germany cloud pricing and Helsinki price changes.')])
assert 'Recorded High Performance rates and billing costs.</p></a>' in home
home=home.replace('Recorded High Performance rates and billing costs.</p></a>','Recorded High Performance rates and billing costs.</p></a><!-- V26:HOME-CARDS:START -->'+extra+'<!-- V26:HOME-CARDS:END -->',1)
if 'Compare all six VPS providers by price' not in home:
 home=home.replace('Compare RAM, management, and billing across Hostinger, Vultr, and DigitalOcean.</p>','Compare RAM, management, and billing across Hostinger, Vultr, and DigitalOcean.</p><p><a href="/pricing/#value-comparison">Compare all six VPS providers by price →</a> · <a href="/promotions/">Offers and credits →</a></p>',1)
put('index.html',home)
# Add nav entrance to existing and generated pages; do not change global CSS.
for f in W.rglob('index.html'):
 p=f.relative_to(W).as_posix();put(p,nav(read(p)))
# Actual inventory, preserve lastmod for unchanged pages.
ns='http://www.sitemaps.org/schemas/sitemap/0.9';ET.register_namespace('',ns);r=ET.parse(W/'sitemap.xml').getroot(); known={x.find(f'{{{ns}}}loc').text:x for x in r}
for f in sorted(W.rglob('index.html')):
 p=f.relative_to(W).as_posix(); loc=base+'/'+p.removesuffix('index.html'); x=known.get(loc)
 if x is None:x=ET.SubElement(r,f'{{{ns}}}url');ET.SubElement(x,f'{{{ns}}}loc').text=loc;ET.SubElement(x,f'{{{ns}}}lastmod').text=today
 elif p in changed:x.find(f'{{{ns}}}lastmod').text=today
ET.indent(r);ET.ElementTree(r).write(W/'sitemap.xml',encoding='utf-8',xml_declaration=True);(W/'sitemap.txt').write_text('\n'.join(x.find(f'{{{ns}}}loc').text for x in r)+'\n')
print(f'Extension: {len(plans)} plans, {len(data["seasonal_archive"])} archived offers, {len(r)} sitemap URLs.')
