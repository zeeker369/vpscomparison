#!/usr/bin/env python3
"""Notify IndexNow of deployed canonical pages; state is an Actions artifact."""
import argparse
import hashlib
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

HOST = "www.vpscomparison.com"
BASE = "https://" + HOST
KEY = "929896848dacd43513e5a53841cf8b99557a8f1053e21e47"
ENDPOINT = "https://api.indexnow.org/indexnow"
ROOT = Path(__file__).resolve().parents[1] / "www"
STATE_VERSION = 1
BATCH = 100
DEPENDENCIES = {
    "/": ["/data/finder-index.js", "/data/search-catalog.js"],
    "/catalogue/": ["/data/catalogue/index.json"],
    "/reviews/siteground/": ["/data/wordpress-pricing/manual/siteground/current.json"],
    "/reviews/kinsta/": ["/data/wordpress-pricing/kinsta/current.json"],
    "/reviews/wp-engine/": ["/data/wordpress-pricing/manual/wpengine/current.json"],
    "/best/wordpress-hosting/": [
        "/data/wordpress-pricing/current.json",
        "/data/wordpress-pricing/kinsta/current.json",
        "/data/wordpress-pricing/manual/siteground/current.json",
        "/data/wordpress-pricing/manual/wpengine/current.json",
    ],
    "/benchmarks/hostinger/kvm-1/": ["/data/benchmarks/hostinger-kvm-1/history.json"],
    "/benchmarks/vultr/high-performance-4gb/": ["/data/benchmarks/vultr-high-performance-4gb/history.json"],
    "/benchmarks/digitalocean/basic-4gb/": ["/data/benchmarks/digitalocean-basic-4gb/history.json"],
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(url, payload=None):
    headers = {"User-Agent": "VPSComparison-IndexNow/1.0", "Accept-Encoding": "identity",
               "Cache-Control": "no-cache"}
    if payload is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
    req = Request(url, data=payload, headers=headers)
    try:
        with build_opener(NoRedirect()).open(req, timeout=15) as res:
            return res.status, res.read(32 * 1024 * 1024 + 1), res.headers
    except HTTPError as exc:
        return exc.code, b"", exc.headers


def digest(data):
    return hashlib.sha256(data).hexdigest()


def page_path(url):
    u = urlsplit(url)
    if (u.scheme != "https" or u.netloc != HOST or u.query or u.fragment
            or not re.fullmatch(r"/(?:[a-zA-Z0-9_-]+/)*", u.path)):
        raise ValueError("Unexpected sitemap URL: " + url)
    return u.path


def sitemap(data):
    tree = ET.fromstring(data)
    if tree.tag != "{http://www.sitemaps.org/schemas/sitemap/0.9}urlset":
        raise ValueError("Expected a single XML urlset")
    urls = [x.text.strip() for x in tree.findall("{*}url/{*}loc") if x.text]
    if not urls or len(urls) != len(set(urls)):
        raise ValueError("Empty or duplicate sitemap")
    return {url: page_path(url) for url in urls}


def manifest(root, urls):
    result = {}
    for url, path in sorted(urls.items()):
        html = root / path.strip("/") / "index.html"
        body = html.read_bytes()
        # Canonicals must identify the actual sitemap URL.
        canonical = re.findall(rb'<link\b[^>]*\brel=["\x27]canonical["\x27][^>]*>', body, re.I)
        if len(canonical) != 1 or not re.search(
                rb'\bhref=["\x27]' + re.escape(url.encode()) + rb'["\x27]', canonical[0], re.I):
            raise ValueError("Canonical mismatch: " + url)
        for tag in re.findall(rb'<meta\b[^>]*>', body, re.I):
            if (re.search(rb'\bname=["\x27](robots|bingbot)["\x27]', tag, re.I)
                    and re.search(rb'\bnoindex\b', tag, re.I)):
                raise ValueError("Noindex URL in sitemap: " + url)
        assets = {url: digest(body)}
        for dep in DEPENDENCIES.get(path, []):
            assets[BASE + dep] = digest((root / dep.lstrip("/")).read_bytes())
        result[url] = {"fingerprint": digest(json.dumps(assets, sort_keys=True).encode()),
                       "assets": assets}
    return result


def state_load(path):
    if not path.exists():
        return {"version": STATE_VERSION, "accepted": {}, "retry_after": 0}
    state = json.loads(path.read_text(encoding="utf-8"))
    if state.get("version") != STATE_VERSION or not isinstance(state.get("accepted"), dict):
        raise ValueError("Invalid previous state")
    for url, value in state["accepted"].items():
        page_path(url)
        if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value):
            raise ValueError("Invalid previous fingerprint")
    if not isinstance(state.get("retry_after", 0), (int, float)):
        raise ValueError("Invalid retry timestamp")
    return state


def retry_at(headers):
    value = headers.get("Retry-After", "")
    try:
        return time.time() + max(0, int(value))
    except ValueError:
        try:
            return max(time.time(), parsedate_to_datetime(value).timestamp())
        except (ValueError, TypeError, OverflowError):
            return time.time() + 7200


def plan(current, accepted):
    return sorted(url for url, rec in current.items()
                  if accepted.get(url) != rec["fingerprint"]), sorted(set(accepted) - set(current))


def check_live(url, expected, get, memo):
    if url not in memo:
        try:
            code, body, _ = get(url)
            memo[url] = (code, digest(body))
        except (OSError, URLError):
            memo[url] = (0, "")
    return memo[url] == (200, expected)


def run(root, state, dry=False, get=request, post=request):
    urls = sitemap((root / "sitemap.xml").read_bytes())
    current = manifest(root, urls)
    changed, removed = plan(current, state["accepted"])
    report = {"utc": datetime.now(timezone.utc).isoformat(), "dry_run": dry,
              "pages": len(current), "changed": changed, "removed": removed,
              "ready": [], "deferred": [], "responses": [], "errors": []}
    if not changed and not removed:
        return report
    if not dry and time.time() < state.get("retry_after", 0):
        report["deferred"] = changed + removed
        report["errors"].append("Retry-After cooldown active")
        return report
    # Validate production key and sitemap before touching the API.
    code, body, _ = get(BASE + "/" + KEY + ".txt")
    if code != 200 or body.decode("utf-8").strip() != KEY:
        raise ValueError("Production key not yet available")
    code, body, _ = get(BASE + "/sitemap.xml")
    if code != 200 or sitemap(body) != urls:
        raise ValueError("Production sitemap not aligned with checked-out main")
    memo = {}
    for url in changed:
        if all(check_live(u, h, get, memo) for u, h in current[url]["assets"].items()):
            report["ready"].append(url)
        else:
            report["deferred"].append(url)
    for url in removed:
        try:
            code, _, headers = get(url)
            # Notify only confirmed deletions or permanent redirects.
            location = headers.get("Location", "")
            valid = code in (404, 410) or (code in (301, 308) and bool(location))
        except (OSError, URLError):
            valid = False
        report["ready" if valid else "deferred"].append(url)
    if dry:
        return report
    ready = report["ready"]
    for i in range(0, len(ready), BATCH):
        batch = ready[i:i+BATCH]
        payload = json.dumps({"host": HOST, "key": KEY,
                              "keyLocation": BASE + "/" + KEY + ".txt",
                              "urlList": batch}).encode("utf-8")
        try:
            status, _, headers = post(ENDPOINT, payload)
        except (OSError, URLError) as exc:
            report["errors"].append("Network failure: " + str(exc))
            break
        report["responses"].append({"status": status, "urls": batch,
                                    "key_verification_pending": status == 202})
        if status not in (200, 202):
            if status == 429 or headers.get("Retry-After"):
                state["retry_after"] = retry_at(headers)
            report["errors"].append("IndexNow HTTP " + str(status))
            break
        state["retry_after"] = 0
        for url in batch:
            if url in current:
                state["accepted"][url] = current[url]["fingerprint"]
            else:
                state["accepted"].pop(url, None)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    state = state_load(args.state)
    try:
        report = run(ROOT, state, args.dry_run)
    except (ValueError, OSError, URLError, ET.ParseError) as exc:
        report = {"dry_run": args.dry_run, "errors": [str(exc)]}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if not args.dry_run:
        args.state.parent.mkdir(parents=True, exist_ok=True)
        args.state.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 1 if report.get("errors") or report.get("deferred") else 0


if __name__ == "__main__":
    raise SystemExit(main())
