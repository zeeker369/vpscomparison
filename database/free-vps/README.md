# Free cloud compute offers

This independent dataset records documented ongoing free quotas and expiring trial/credit offers, not paid VPS plan prices. Never merge these rows into recurring-price sorting, the workload Finder or lab measurements.

- Source of truth: `offers.json`. Each record contains an official-documentation review date, source IDs, entitlement, duration, region and billing/reclamation caveats. No checkout availability or deployment results are inferred.
- Manual verification: aim to recheck the listed official sources every 30 days, and immediately on a reported term change. Check account eligibility and differences between regions. Do not advance `reviewed_at` on a failed or ambiguous check. Credit USD amounts are not recurring prices.
- To update: edit only verified records and their dates, then run `python tools/build_free_vps.py` from the repository root. Commit the generated three HTML pages and `www/data/free-vps/offers.json` together. Deployment uses the existing static `www/` folder; no new build-time or runtime dependencies.
- If a new offer is added, update provider guide coverage and review source scope. The generator has explicit guide mappings for AWS and Oracle. Update sitemap and internal links only if adding a new route.
- No automated external-source check or independent VM provisioning is configured by this initial release.
