#!/usr/bin/env python3
"""Render the free-compute topic from manually reviewed offers, separate from paid pricing."""
import html
import json
import re
import shutil
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WWW = ROOT / "www"
SOURCE = ROOT / "database/free-vps/offers.json"
BASE = "https://www.vpscomparison.com"
data = json.loads(SOURCE.read_text(encoding="utf-8"))
offers = data["offers"]
sources = data["sources"]
by_id = {offer["id"]: offer for offer in offers}
assert len(by_id) == len(offers), "Duplicate offer ID"
assert all(o["kind"] in {"ongoing_quota", "expiring_credit"} for o in offers)
assert all(o["sources"] and all(s in sources for s in o["sources"]) for o in offers)
assert all(o["verification"] == "official_documentation" for o in offers)
assert all(not o["provisioning_verified"] and not o["benchmark_verified"] for o in offers)
assert all(s["url"].startswith("https://") for s in sources.values())
for offer in offers:
    assert date.fromisoformat(offer["reviewed_at"]) <= date.today()

shell = (WWW / "guides/index.html").read_text(encoding="utf-8")
header = re.search(r'<header class="site-header".*?</header>', shell, re.S).group()
footer = re.search(r'<footer class="site-footer".*?</footer>', shell, re.S).group()
# Preserve existing site navigation and add a relevant footer route.
if 'href="/best/free-vps/"' not in footer:
    footer = footer.replace('<li><a href="/best/cheap-vps/">Cheap VPS</a></li>',
        '<li><a href="/best/cheap-vps/">Cheap VPS</a></li><li><a href="/best/free-vps/">Free VPS</a></li>', 1)

def e(value):
    return html.escape(str(value), quote=True)

def link(path, label):
    return f'<a href="{e(path)}">{e(label)}</a>'

def source_links(ids):
    return " · ".join(link(sources[s]["url"], sources[s]["label"]) for s in ids)

def label(offer):
    return "Ongoing free quota" if offer["kind"] == "ongoing_quota" else "Expiring credits"

def source_section(records):
    ids = list(dict.fromkeys(s for o in records for s in o["sources"]))
    return section("sources", "Official sources &amp; verification", 
      '<div class="money-explainer"><p>These are documented program terms, not live checkout quotes or independently provisioned instances. Verify the actual account, region, availability and total cost before launching. We have not benchmarked these free configurations. Review dates are shown per offer; terms may change after review.</p><ul>' +
      ''.join(f'<li>{link(sources[s]["url"], sources[s]["label"])}</li>' for s in ids) +
      '</ul><p>Access the <a href="/data/free-vps/offers.json">machine-readable free compute records</a> or our <a href="/about/">comparison methodology</a>.</p></div>')

def section(id_, heading, contents):
    return f'<section class="container money-section" id="{id_}"><h2>{heading}</h2>{contents}</section>'

def card(offer, current_path=None):
    guide = offer.get("guide")
    action = link(guide, "Read provider guide") if guide and guide != current_path else link(sources[offer["sources"][0]]["url"], "Read official terms")
    facts = (
      f'<p><strong>{e(offer["configuration"])}</strong></p>'
      f'<p><strong>Term:</strong> {e(offer["duration"])}<br><strong>Region:</strong> {e(offer["region"])}'
      f'<br><strong>Signup:</strong> {e(offer["payment"])}</p>'
      f'<p class="money-trade"><strong>Trade-off:</strong> {e(offer["risk"])}</p>'
      f'<p><strong>Best for:</strong> {e(offer["fit"])}</p>'
    )
    return (f'<article class="money-card" id="{e(offer["id"])}"><header class="money-card-head"><div>'
      f'<p class="money-eyebrow">{label(offer)}</p><h3>{e(offer["provider"])} <span>{e(offer["product"])}</span></h3>'
      f'</div></header><div class="money-stats"><div style="grid-column:1/-1"><small>Included benefit</small>'
      f'<strong>{e(offer["benefit"])}</strong></div></div>{facts}'
      f'<p class="money-muted">Official documentation · Reviewed {e(offer["reviewed_at"])} · Not deployment-tested</p>'
      f'<p class="money-muted">{source_links(offer["sources"][:1])}</p><p>{action}</p></article>')

def cards(records, current_path=None):
    return '<div class="money-results">' + ''.join(card(o, current_path) for o in records) + '</div>'

def comparison(records):
    rows = ''.join(
       f'<tr><th scope="row">{e(o["provider"])}<small>{e(o["product"])}</small></th>'
       f'<td>{label(o)}</td><td>{e(o["benefit"])}</td><td>{e(o["duration"])}</td>'
       f'<td>{e(o["region"])}</td><td>{e(o["risk"])}</td></tr>' for o in records)
    return ('<div class="money-scroll" role="region" aria-label="Free cloud compute comparison" tabindex="0">'
      '<table class="money-table"><thead><tr><th scope="col">Provider / offer</th><th scope="col">Type</th>'
      '<th scope="col">Included benefit</th><th scope="col">Duration</th><th scope="col">Region limits</th>'
      '<th scope="col">Cost or continuity risks</th></tr></thead><tbody>' + rows + '</tbody></table></div>')

def explainer(content):
    return f'<div class="money-explainer">{content}</div>'

def faqs(items):
    return section("faq", "Frequently asked questions",
                   '<div class="money-explainer money-faq">' + ''.join(
                       f'<details><summary>{e(q)}</summary><p>{e(a)}</p></details>' for q,a in items) + '</div>')

def page(path, title, heading, description, lead, sections, records, contents, faq):
    observed = min(o["reviewed_at"] for o in records)
    newest = max(o["reviewed_at"] for o in records)
    due = min(date.fromisoformat(o["reviewed_at"]) for o in records) + timedelta(days=data["review_policy"]["target_review_interval_days"])
    url = BASE + path
    trail = [("Home","/"), ("Buying guides","/guides/")]
    if path != "/best/free-vps/":
        trail.append(("Free VPS comparison","/best/free-vps/"))
    trail.append((heading,path))
    graph = [{"@type":"Article","headline":heading,"description":description,"mainEntityOfPage":url,
              "dateModified":newest, "author":{"@type":"Organization","name":"VPSComparison"},
              "publisher":{"@type":"Organization","name":"VPSComparison"}},
             {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":i+1,
                 "name":n,"item":BASE+p} for i,(n,p) in enumerate(trail)]}]
    if faq:
        graph.append({"@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,
                      "acceptedAnswer":{"@type":"Answer","text":a}} for q,a in faq]})
    structured = json.dumps({"@context":"https://schema.org","@graph":graph},ensure_ascii=False).replace("<",r"\u003c")
    crumb = " / ".join([link(p,n) for n,p in trail[:-1]] + [e(heading)])
    nav = "".join(link("#"+id_,name) for id_,name in sections)
    status = f"Official terms reviewed {observed} to {newest}" if observed != newest else f"Official terms reviewed {observed}"
    text = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(description)}"><link rel="canonical" href="{url}">
<meta property="og:type" content="article"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(description)}"><meta property="og:url" content="{url}"><meta property="og:site_name" content="VPS Comparison"><meta name="twitter:card" content="summary">
<link href="/css/main.css?v=20261222-links" rel="stylesheet"><link href="/css/money-pages.css?v=2" rel="stylesheet"><link href="/favicon.svg" rel="icon" type="image/svg+xml"><link href="/favicon.ico" rel="icon" sizes="32x32"><link href="/apple-touch-icon.png" rel="apple-touch-icon"><script type="application/ld+json">{structured}</script></head>
<body>{header}<main class="money-page"><section class="page-hero"><div class="container"><nav class="breadcrumb" aria-label="Breadcrumb">{crumb}</nav><h1>{e(heading)}</h1><p class="lead">{e(lead)}</p>
<p class="money-muted">{status} · Next planned review by {due} · USD credits · Documentary review, not a lab test. Always check the provider terms.</p><nav class="money-nav" aria-label="Page contents">{nav}</nav></div></section>
{contents}{faqs(faq)}{source_section(records)}</main>{footer}<script src="/js/mobile-nav.js?v=20260825b"></script></body></html>"""
    target = WWW / path.strip("/") / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text+"\n", encoding="utf-8")

ongoing = [o for o in offers if o["kind"] == "ongoing_quota"]
credit = [o for o in offers if o["kind"] == "expiring_credit"]
hub_faq = [
 ("Can I get a VPS for free forever?", "Some providers document ongoing free compute quotas, such as Oracle Cloud and Google Cloud. These quotas have conditions, can change, and do not guarantee server availability or zero total cost."),
 ("Is AWS EC2 free forever?", "No. The current new-customer AWS Free account plan is limited by a six-month period or credit exhaustion, whichever occurs first. EC2 uses credits; it is not a permanently free VPS."),
 ("Can a free instance cost money?", "Yes. Depending on the account plan, extra storage, public IP addresses, data transfer, backups, licenses or resources outside the quota can be billable. Check account limits and billing before creating resources."),
 ("Is a free cloud server suitable for production?", "Free compute is useful for learning and replaceable experiments. If the service needs dependable availability, support, backups or capacity, evaluate paid VPS options and keep a recovery plan.")]
page("/best/free-vps/","Best Free VPS Hosting & Cloud Servers | VPSComparison", 
     "Best Free VPS and Cloud Servers", 
     "Compare ongoing free cloud VM quotas and time-limited credits from Oracle Cloud, Google Cloud and AWS, including restrictions, signup and potential charges.",
     "Find documented free cloud compute, not just a free trial advertised as a permanent VPS. Compare ongoing VM quotas separately from credits that expire.", 
     [("comparison","Compare offers"),("ongoing","Ongoing free quotas"),("credits","Expiring credits"),("choose","How to choose"),("faq","FAQ"),("sources","Official sources")],
     offers,
     section("comparison","Free VPS comparison",explainer('<p><strong>For ongoing use:</strong> Oracle Cloud and Google Cloud document limited recurring VM allowances. <strong>For a temporary project:</strong> AWS, Oracle and Google offer time-limited trial credits. Neither category guarantees a free public server or production-grade availability.</p>')+comparison(offers))+
     section("ongoing","Ongoing free compute quotas",cards(ongoing))+
     section("credits","Trial credits for temporary cloud servers",cards(credit))+
     section("choose","How to choose without an unexpected bill",explainer(
      '<h3>Learning and small side projects</h3><p>Choose the quota that matches your operating system, software architecture and region. An Arm VM may offer more memory but may not run x86-only binaries. Check whether an external IP and outbound traffic are covered.</p>'
      '<h3>Short-lived development</h3><p>Credits can support larger instances briefly. Estimate total resource consumption, set billing notifications and record the expiry date. Budget alerts are not necessarily spending caps. Export critical data before the free period ends.</p>'
      '<h3>Stable hosting and production</h3><p>When you need capacity guarantees, predictable bills or sustained traffic, compare the <a href="/best/cheap-vps/">best cheap VPS hosting</a> and the <a href="/pricing/">paid VPS price database</a>. Free quotas are excluded from the paid-plan cost rankings and performance scores.</p>'
      '<p>Read our <a href="/guides/aws-free-tier/">AWS Free Tier EC2 guide</a> and <a href="/guides/oracle-cloud-free-tier/">Oracle Cloud Free Tier guide</a> for setup and exit checklists.</p>')),hub_faq)

aws = [by_id["aws-free-plan"]]
aws_faq = [
 ("How much AWS Free Tier credit do new users receive?", "Eligible new customers receive $100 at signup and can earn up to another $100 through qualifying activities. See current AWS account eligibility."),
 ("Does AWS require a credit card to sign up?", "AWS says most new customers can sign up without a payment method; it may still request one for identity verification."),
 ("What happens when the AWS Free plan ends?", "The Free account plan closes when the six-month limit or credit balance is exhausted unless you move to a Paid plan. Export resources beforehand and review the paid rates."),
 ("Is EC2 free after six months?", "Not as a permanent VPS under the current Free account plan. Once you need paid EC2 resources, calculate the compute, EBS, network and address charges.")]
page("/guides/aws-free-tier/","AWS Free Tier Guide: EC2 Credits, Limits & Expiry | VPSComparison",
     "AWS Free Tier: EC2 Credits and Limits",
     "Understand the current AWS Free account plan, EC2 credit eligibility, six-month limit, signup requirements and how to avoid unexpected paid usage.",
     "AWS Free Tier supports temporary EC2 experiments through usage credits. It is not an ongoing free virtual server allowance.",
     [("offer","Current offer"),("setup","Setup checklist"),("expiry","When it ends"),("faq","FAQ"),("sources","Official sources")],
     aws,
     section("offer","Current AWS Free account plan",cards(aws, "/guides/aws-free-tier/")+explainer(
       '<p>The documented credit allowance applies to eligible new customers, not existing or returning customers. Other AWS services have recurring free limits, but those do not turn EC2 into an unlimited free VM. Older accounts may be governed by different terms; check the plan shown in Billing and Cost Management.</p>'))+
     section("setup","Before launching an EC2 instance",explainer(
       '<ol><li>Confirm eligibility and choose the Free account plan if offered and appropriate.</li><li>Choose a Linux AMI, instance type and EBS volume marked eligible; availability varies by region.</li><li>Review the estimated resource cost, including persistent disks, network transfer and public IPs.</li><li>Check remaining credits and expiry in the account console. Add billing alerts as a secondary check.</li><li>For a disposable experiment, terminate the VM when finished and check attached disks, snapshots and addresses for remaining charges.</li></ol>'))+
     section("expiry","Plan for the end of the free period",explainer(
       '<p>Do not wait for the account to close. Back up application data and configurations somewhere independent. If you move to a Paid plan, check the actual pricing and charges beyond any remaining credit. If you need an ongoing free quota, compare the <a href="/best/free-vps/#ongoing">ongoing free VM alternatives</a>. For regular hosting with a clearer monthly reference, see our <a href="/best/cheap-vps/">cheap VPS comparison</a>.</p>')),aws_faq)

oracle = [by_id[k] for k in ("oracle-a1","oracle-amd","oracle-trial")]
oracle_faq = [
 ("Is Oracle Cloud Always Free permanent?", "Oracle documents an ongoing free allowance without a preset expiry. Program terms, regional capacity, account status and idle reclamation mean it is not a guarantee of indefinite uninterrupted hosting."),
 ("How much Arm CPU and memory are included?", "The reviewed official documentation lists 1,500 OCPU-hours and 9,000 GB-hours per month for A1 Flex, equivalent to a total of 2 OCPUs and 12 GB of memory for Always Free tenancies."),
 ("What does out of host capacity mean?", "There may be no available free compute capacity in your home region or availability domain. Try an eligible alternative availability domain or return later; paid shapes can incur charges."),
 ("What happens to trial-only resources?", "Oracle's $300 trial lasts up to 30 days. After expiry, trial-only resources are subject to reclamation; stay within ongoing free quotas and keep independent backups.")]
page("/guides/oracle-cloud-free-tier/","Oracle Cloud Free Tier: A1, AMD & Trial Limits | VPSComparison",
     "Oracle Cloud Free Tier: Always Free and Trial",
     "Compare Oracle Cloud Always Free A1 Flex and AMD Micro resources, home-region restrictions, storage quotas, idle reclamation and $300 trial conditions.",
     "Oracle Cloud documents both ongoing compute quotas and temporary trial credits. Check today's resource limits, free labels and home-region capacity before launching.",
     [("always-free","Always Free compute"),("trial","Trial credits"),("setup","Setup checklist"),("faq","FAQ"),("sources","Official sources")],
     oracle,
     section("always-free","Always Free compute limits",cards(oracle[:2], "/guides/oracle-cloud-free-tier/")+explainer(
       '<p>The A1 allowance is a tenancy-wide total, not 12 GB on every VM. '
       'Oracle also documents a shared 200 GB allocation for boot and block volumes, with up to five volume backups. '
       'Free compute and eligible volumes must be in the home region. Oracle may reclaim idle Always Free compute under its documented utilization criteria over a seven-day period.</p>'
       '<p>Do not assume an Arm OCPU is directly comparable to an x86 vCPU, or that capacity is guaranteed. No Oracle free instance has been independently benchmarked by our lab for this guide.</p>'))+
     section("trial","Oracle Free Trial credits",cards(oracle[2:], "/guides/oracle-cloud-free-tier/")+explainer(
       '<p>Trial-only shapes and resource use in excess of Always Free limits are not ongoing free capacity. Before the credit window closes, make sure the total A1 allocation and all other resources fit the ongoing entitlement or prepare to migrate or explicitly pay. Trial resources may be deleted after expiry.</p>'))+
     section("setup","Before launching an Always Free VM",explainer(
       '<ol><li>Choose the home region carefully and confirm free shapes are available.</li><li>Decide whether your OS packages and application dependencies support Arm or need x86.</li><li>Choose the eligible image and size. Review all boot and block storage use across your tenancy.</li><li>Check network, IP, volume and backup charges before creating resources; only eligible use is free.</li><li>Keep a backup outside the VM and check account status. When capacity or reliability matters, plan a migration instead of assuming an entitlement guarantees provisioning.</li></ol>'
       '<p>Compare other <a href="/best/free-vps/">free cloud servers</a>, including the <a href="/guides/aws-free-tier/">AWS Free Tier</a>. Use the <a href="/best/cheap-vps/">cheap VPS comparison</a> if recurring paid hosting fits the workload better.</p>')),oracle_faq)

public = WWW / "data/free-vps/offers.json"
public.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(SOURCE, public)
print(f"Rendered three free-compute guides and {len(offers)} offers.")
