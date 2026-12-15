#!/usr/bin/env python3
"""Publish a strictly allowlisted V1.2 benchmark history snapshot. Dry-run by default."""
import argparse, base64, datetime as dt, hashlib, json, math, os, pathlib, re, stat, sys
import urllib.request, urllib.error

REPO = "zeeker369/vpscomparison"
PROFILES = {
    "hostinger-kvm-1": ("Hostinger","KVM 1","Boston 2, US",("kvm 1",),("boston 2, us","boston 2, usa","boston 2")),
    "vultr-high-performance-4gb": ("Vultr","High Performance 4GB (vhp-2c-4gb)","New York, US",("high performance 4gb (vhp-2c-4gb)","vhp-2c-4gb","high performance 4gb","high performance 4 gb"),("new york, us","new york, usa","new york")),
    "digitalocean-basic-4gb": ("DigitalOcean","Basic Regular 4GB (s-2vcpu-4gb)","New York NYC3, US",("basic regular 4gb (s-2vcpu-4gb)","s-2vcpu-4gb","basic regular 4gb","basic regular 4 gb"),("new york nyc3, us","new york nyc3, usa","nyc3","new york nyc3")),
}
METRICS = {
    "cpu_single_eps":"events/s", "cpu_all_eps":"events/s",
    "memory_write_mib_s":"MiB/s", "memory_read_mib_s":"MiB/s",
    "ping_cloudflare_ms":"ms", "ping_google_ms":"ms",
    "ping_cloudflare_loss_pct":"%", "ping_google_loss_pct":"%",
    "download_mbps":"Mbps", "upload_mbps":"Mbps", "cpu_steal_pct":"%",
    "disk_4k_read_iops":"IOPS", "disk_4k_write_iops":"IOPS",
    "disk_4k_read_mib_s":"MiB/s", "disk_4k_write_mib_s":"MiB/s",
    "disk_1m_read_mib_s":"MiB/s", "disk_1m_write_mib_s":"MiB/s",
    "disk_1m_write_wall_mib_s":"MiB/s",
}
LATENCY = {k for k in METRICS if k.startswith("ping_")}
DISK = {k for k in METRICS if k.startswith("disk_")}
DAILY = set(METRICS) - DISK
SCOPES = {"daily": DAILY, "latency": LATENCY, "disk": DISK, "full": set(METRICS)}
def timestamp(v):
    if not isinstance(v, str): raise ValueError("Invalid timestamp")
    t = dt.datetime.fromisoformat(v.replace("Z","+00:00"))
    if t.tzinfo is None: raise ValueError("Timestamp lacks timezone")
    return t.astimezone(dt.timezone.utc).isoformat().replace("+00:00","Z")
def number(v):
    return type(v) in (float,int) and math.isfinite(v) and v >= 0
def normalize(d, profile):
    provider, plan, region, plans, regions = PROFILES[profile]
    if type(d.get("schema_version")) is not int or d["schema_version"] != 1 or not isinstance(d.get("runs"),list):
        raise ValueError("Unsupported input schema")
    if d.get("unreadable_reports") != []: raise ValueError("Unreadable reports; refusing publication")
    generated = timestamp(d["generated_utc"])
    output = {}
    excluded = 0
    for r in d["runs"]:
        if not isinstance(r,dict): raise ValueError("Invalid run")
        if str(r.get("engine_version")).removeprefix("v") != "1.2":
            excluded += 1; continue
        if r.get("provider","").strip().casefold() != provider.casefold() or r.get("plan","").strip().casefold() not in plans:
            raise ValueError("Unexpected provider or plan in V1.2 history")
        if r.get("region","").strip().casefold() not in regions:
            raise ValueError("Unexpected region; verify server configuration before publishing")
        scope = r.get("scope")
        if scope not in SCOPES or r.get("status") != "complete" or r.get("error_count") != 0:
            excluded += 1; continue
        start, end = timestamp(r["started_utc"]), timestamp(r["finished_utc"])
        if dt.datetime.fromisoformat(end.replace("Z","+00:00")) < dt.datetime.fromisoformat(start.replace("Z","+00:00")):
            raise ValueError("Invalid session interval")
        if dt.datetime.fromisoformat(end.replace("Z","+00:00")) > dt.datetime.fromisoformat(generated.replace("Z","+00:00")):
            raise ValueError("Run after export timestamp")
        requested = r.get("rounds_requested")
        if type(requested) is not int or not 1 <= requested <= 100: raise ValueError("Invalid sample request")
        ms = r.get("metrics")
        if not isinstance(ms,dict): raise ValueError("Invalid metrics")
        out = {}
        for k,m in ms.items():
            if k not in SCOPES[scope]: continue
            if not isinstance(m,dict) or m.get("unit") != METRICS[k]: raise ValueError("Invalid metric unit: "+k)
            n = m.get("samples")
            if type(n) is not int or not 1 <= n <= requested: raise ValueError("Invalid samples: "+k)
            lo, mid, hi = (m.get(x) for x in ("min","median","max"))
            if not all(number(x) for x in (lo,mid,hi)) or not lo <= mid <= hi: raise ValueError("Invalid values: "+k)
            if METRICS[k] == "%" and hi > 100: raise ValueError("Invalid percentage")
            spread = m.get("spread_pct")
            if spread is not None and not number(spread): raise ValueError("Invalid spread")
            out[k] = {"unit":METRICS[k],"min":lo,"median":mid,"max":hi,"samples":n,"spread_pct":spread}
        if not out: raise ValueError("No eligible metrics in complete run")
        # Never expose raw run IDs, hostnames, IPs, logs, system data or price fields.
        key = hashlib.sha256((profile+"|1.2|"+scope+"|"+start).encode()).hexdigest()[:24]
        row = {"id":key,"scope":scope,"started_utc":start,"finished_utc":end,"rounds_requested":requested,"metrics":out}
        if key in output and output[key] != row: raise ValueError("Conflicting duplicate session")
        output[key] = row
    runs = sorted(output.values(),key=lambda r:(r["started_utc"],r["id"]))
    if not runs: raise ValueError("No complete V1.2 sessions eligible")
    return {"schema_version":1,"provider":provider,"plan":plan,"region":region,"engine_version":"1.2","runs":runs},excluded

def encode(d):
    return (json.dumps(d,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def request(url,token,method="GET",payload=None):
    req=urllib.request.Request(url,data=None if payload is None else json.dumps(payload).encode(),method=method,
      headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28","Content-Type":"application/json","User-Agent":"VPSComparison-Benchmark-Publisher"})
    with urllib.request.urlopen(req,timeout=30) as res: return json.load(res)
def publish(d,token_path,profile):
    API = "https://api.github.com/repos/" + REPO + "/contents/www/data/benchmarks/" + profile + "/history.json"
    p=pathlib.Path(token_path)
    if stat.S_IMODE(p.stat().st_mode)&0o077: raise ValueError("Token file must have mode 600 or stricter")
    token=p.read_text().strip()
    if not token or any(c.isspace() for c in token): raise ValueError("Invalid token")
    content=encode(d)
    if len(content)>900000: raise ValueError("History nearing API size limit; shard by year before continuing")
    try: old=request(API+"?ref=main",token)
    except urllib.error.HTTPError as e:
        if e.code != 404: raise
        old=None
    payload={"message":"Update sanitized benchmark history: "+profile,"content":base64.b64encode(content).decode(),"branch":"main"}
    if old:
        old_bytes=base64.b64decode(old["content"])
        if old_bytes==content: print("No changes; skipped publication"); return
        previous=json.loads(old_bytes)
        if any(previous.get(k) != d[k] for k in ("provider","plan","region","engine_version")):
            raise ValueError("Published identity mismatch")
        incoming={x["id"]:x for x in d["runs"]}
        if any(incoming.get(x["id"]) != x for x in previous["runs"]):
            raise ValueError("Would remove or alter previously published sessions; refusing")
        payload["sha"]=old["sha"]
    res=request(API,token,"PUT",payload)
    print("Published commit:",res["commit"]["sha"])

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--profile",choices=sorted(PROFILES),default=os.environ.get("BENCHMARK_PROFILE"))
    p.add_argument("--input",default="/root/benchmarks/export/history.json")
    p.add_argument("--output",default="/root/benchmarks/export/history-public.json")
    p.add_argument("--token-file",default="/root/.config/vpscomparison/github-token")
    p.add_argument("--publish",action="store_true")
    a=p.parse_args()
    if a.profile not in PROFILES: p.error("Choose --profile or BENCHMARK_PROFILE")
    d,excluded=normalize(json.loads(pathlib.Path(a.input).read_text()),a.profile)
    dest=pathlib.Path(a.output)
    if dest.resolve()==pathlib.Path(a.input).resolve(): raise ValueError("Output must differ from input")
    tmp=dest.with_suffix(".tmp")
    tmp.write_bytes(encode(d)); os.chmod(tmp,0o600); tmp.replace(dest)
    counts={s:sum(r["scope"]==s for r in d["runs"]) for s in SCOPES}
    print("Eligible V1.2 sessions:",len(d["runs"]),"Excluded:",excluded,"Scopes:",counts)
    print("Sanitized file:",dest)
    if a.publish: publish(d,a.token_file,a.profile)
    else: print("DRY RUN: no network or GitHub changes")
if __name__=="__main__":
    try: main()
    except urllib.error.HTTPError as e: sys.exit("GitHub request failed (HTTP "+str(e.code)+"); no token printed")
    except Exception as e: sys.exit(str(e))
