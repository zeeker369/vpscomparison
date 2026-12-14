# Seasonal offer archive
Add only independently documented official offers to black-friday.json. Empty means no verified data, not no offers. Never copy a regular snapshot into this archive merely because it is near a holiday.

Each object requires: year (integer), provider, plan, currency, price (numeric), price_basis (e.g. month equivalent), term (qualifying contract and upfront payment), renewal (rate or explicitly unknown), region, observed_at (ISO date), expires (ISO date or unknown), source_url (official HTTPS source), verification_status (verified). Preserve evidence separately if available. Run python tools/build_pricing.py to regenerate the public page. The 2026/2027 event sections can be extended in the generator for future years.
