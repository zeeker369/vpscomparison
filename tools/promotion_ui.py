"""Shared seasonal display: build HTML and Finder metadata from the same offer records."""
import json, re, html
from pathlib import Path

def money(x): return f'${x:.2f}'
def e(x): return html.escape(str(x), quote=True)
def offers_from(db):
    records=json.loads((db/'promotions/black-friday.json').read_text())
    result={}
    for r in sorted(records,key=lambda r:(r['year'],r['observed_at'])):
        if r['verification_status']!='verified': continue
        r=dict(r); r['actual_drop_pct']=round((1-r['price']/r['baseline_price'])*100,2)
        result[r['product_id']]=r
    return result

def note(r):
    drop=r['actual_drop_pct']; change='No change' if drop==0 else f'{abs(drop):.2f}% '+('lower' if drop>0 else 'higher')
    return (f'<div class="seasonal-rate" data-seasonal-start="{e(r["starts"])}" data-seasonal-end="{e(r["expires"])}" data-seasonal-observed="{e(r["observed_at"])}">'
            f'<a class="seasonal-label" href="/black-friday/" data-seasonal-label>Black Friday {r["year"]} price record</a>'
            f'<small>Before: {money(r["baseline_price"])}/mo · {change}</small>'
            f'<small>Advertised: {r["advertised_discount_pct"]}% off</small>'
            f'<small data-seasonal-date>Offer through {e(r["expires"])} · <a href="{e(r["source_url"])}">checked {e(r["observed_at"])}</a></small></div>')

def assets(txt, home=False):
    css='<link rel="stylesheet" href="/css/promotions.css?v=25">'
    js='<script src="/js/promotions.js?v=25"></script>'
    if '/css/promotions.css?' not in txt: txt=txt.replace('</head>',css+'</head>',1)
    if '/js/promotions.js?' not in txt:
        if home: txt=txt.replace('<script src="/data/finder-index.js',js+'<script src="/data/finder-index.js',1)
        else: txt=txt.replace('</body>',js+'</body>',1)
    return txt

def replace_block(txt,key,anchor,body):
    start=f'<!-- {key}:START -->'; end=f'<!-- {key}:END -->'; block=start+body+end
    if start in txt: return re.sub(re.escape(start)+'.*?'+re.escape(end),lambda _:block,txt,flags=re.S)
    if anchor not in txt: raise ValueError('Missing anchor '+key)
    return txt.replace(anchor,block+anchor,1)

def sync(WWW, offers):
    changed=set()
    def write(path,txt):
        f=WWW/path
        if f.read_text()!=txt:
            f.write_text(txt,encoding='utf-8'); changed.add('/' if path=='index.html' else '/'+str(Path(path).parent)+'/')
    # Finder reads the actual offer metadata, not a duplicate hand-maintained JS list.
    f=WWW/'data/finder-index.js'; index=json.loads(f.read_text().split('=',1)[1].strip().rstrip(';'))
    for p in index['products']:
        p.pop('seasonalOffer',None)
        r=offers.get(p['id'])
        if r and p['price']==r['price'] and p['renewalPrice']==r['renewal_price'] and p['minimumTermMonths']==r['term_months']:
            p['seasonalOffer']={k:r[k] for k in ('year','starts','expires','observed_at','price','baseline_price','advertised_discount_pct','actual_drop_pct','source_url')}
    f.write_text('window.VPSFinderIndex ='+json.dumps(index,separators=(',',':'))+';\n',encoding='utf-8')
    r=offers['hostinger-kvm-1']; rates=' · '.join(f'{e(x["plan"])} {money(x["price"])}/mo' for x in offers.values())
    banner=(f'<div class="seasonal-banner" data-seasonal-start="{e(r["starts"])}" data-seasonal-end="{e(r["expires"])}" data-seasonal-observed="{e(r["observed_at"])}">'
            f'<div><a href="/black-friday/" class="seasonal-label" data-seasonal-label>Black Friday {r["year"]} price record</a><div class="seasonal-banner-rates">{rates}</div>'
            f'<small>24 months prepaid · <span data-seasonal-date>Offer through {e(r["expires"])} · <a href="{e(r["source_url"])}">checked {e(r["observed_at"])}</a></span></small></div>'
            '<a class="seasonal-more" href="/black-friday/">Compare real savings →</a></div>')
    f=WWW/'index.html'; txt=f.read_text(); txt=replace_block(txt,'SEASONAL-BANNER','<section aria-labelledby="vps-finder-title"',banner)
    txt=replace_block(txt,'SEASONAL-HOME-KVM','<div class="meta-row"><span>4 GB RAM</span>',note(r))
    txt=assets(txt,True); txt=re.sub(r'/data/finder-index\.js\?v=[^"\']+', '/data/finder-index.js?v=20261213v25',txt); txt=re.sub(r'/js/vps-finder\.js\?v=[^"\']+', '/js/vps-finder.js?v=20261213v25',txt)
    write('index.html',txt)
    for p in ['pricing/index.html','pricing/hostinger/index.html','reviews/hostinger/index.html','vs/hostinger-vs-vultr/index.html','vs/hostinger-vs-digitalocean/index.html','black-friday/index.html']:
        txt=(WWW/p).read_text()
        if p=='pricing/index.html': txt=replace_block(txt,'SEASONAL-BANNER','<form id="value-filters"',banner)
        elif p=='reviews/hostinger/index.html': txt=replace_block(txt,'SEASONAL-BANNER','<!-- PRICING:START -->',banner)
        elif p=='pricing/hostinger/index.html': txt=replace_block(txt,'SEASONAL-BANNER','<div class="pricing-scroll"',banner)
        write(p,assets(txt))
    return changed
