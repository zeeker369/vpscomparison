#!/usr/bin/env python3
"""Build the unscored search projection from the existing local catalog; no network."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
source = json.loads((ROOT / 'database/catalog-extension/catalog.json').read_text(encoding='utf-8'))
providers = {p['id']: p['name'] for p in source['providers']}
plans = []
for p in source['plans']:
    provider = p['provider_id']
    annual = p['kind'] == 'annual_special'
    # The current catalog has one documented German server. Do not infer other regions.
    region = 'germany' if p['id'] == 'hetzner-cpx22-de' else None
    plans.append(dict(id=p['id'], providerId=provider, provider=providers[provider],
        product=p['name'], ramMb=p['ram']*1024, vCpu=p['cpu'], storage=p['storage'],
        price=p['price'], renewalPrice=p['renewal'], minimumTermMonths=p['term'],
        billingModel='prepaid' if annual else 'monthly' if provider=='contabo' else 'monthly-cap',
        priceType='intro' if annual else 'monthly-cap' if provider=='hetzner' else 'list',
        annualPrice=p.get('annual_price'), scope=p['scope'], tax=p['tax'],
        verifiedAt=p['observed_at'], reviewUrl='/pricing/'+provider+'/', region=region))
# Only catalog.plans; sold-out seasonal archives never enter this search projection.
(ROOT/'www/data/search-catalog.js').write_text('window.VPSSearchCatalog = '+json.dumps(plans,ensure_ascii=False,separators=(',',':'))+';\n', encoding='utf-8')
print(f'{len(plans)} unscored price/spec records exported.')
