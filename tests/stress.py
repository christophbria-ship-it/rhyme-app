"""Stress: 10k engine lookups (cold + warm) and 2k HTTP lookups at 16 concurrency against a separate
multi-worker server process; latency percentiles + memory."""
import urllib.error, sys, os, time, random, resource, statistics, subprocess, urllib.request
from typing import NamedTuple
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
def pct(xs, p): xs = sorted(xs); return xs[min(len(xs) - 1, int(len(xs) * p / 100))]
def rep(name, lat):
    print(f"{name}: n={len(lat)} mean={statistics.mean(lat):.2f}ms p50={pct(lat,50):.2f} p90={pct(lat,90):.2f} p95={pct(lat,95):.2f} p99={pct(lat,99):.2f} max={max(lat):.2f}")
    return pct(lat, 95), pct(lat, 99)
def rss_mb(pid):
    try: return int([l for l in open(f"/proc/{pid}/status") if l.startswith("VmRSS")][0].split()[1]) / 1024
    except Exception: return 0
def pss_mb(pid):
    try: return sum(int(l.split()[1]) for l in open(f"/proc/{pid}/smaps_rollup") if l.startswith("Pss:")) / 1024
    except Exception: return 0
rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
t = time.perf_counter(); from engine import Engine; e = Engine(); load = time.perf_counter() - t
print(f"index load: {load*1000:.0f}ms, RSS after load: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.1f} MB (baseline {rss0/1024:.1f} MB)")
random.seed(42)
common = [w for w in e.words if e.info[w]["freq"] >= 3 and w.isalpha()]
qs = random.sample(common, 5000) + random.sample(e.words, 4000) + ["".join(random.choices("abcdefghijklmnopqrstuvwxyz", k=random.randint(4, 10))) for _ in range(1000)]
random.shuffle(qs)
def run(label):
    lat = []; t = time.perf_counter()
    for w in qs:
        s = time.perf_counter()
        try: e.rhymes(w, limit=300)
        except ValueError: pass
        lat.append((time.perf_counter() - s) * 1000)
    r = rep(label, lat); print(f"  throughput={len(qs)/(time.perf_counter()-t):.0f} q/s"); return r
c95, c99 = run("engine 10k lookups (cold cache)")
run("engine 10k lookups (warm cache)")
print(f"  engine RSS max={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.1f} MB")
class RhymeTiming(NamedTuple):
    word: str
    total: float
    headers: float
    engine: float
    cpu: float
    clock_status: str | None = None

def hit(word):
    start = time.perf_counter()
    with urllib.request.urlopen(f"{base}/api/rhymes?word={word}&limit=300", timeout=30) as response:
        headers = time.perf_counter()
        response.read()
        end = time.perf_counter()
        timing = dict(metric.split(";dur=", 1) for metric in response.headers["Server-Timing"].split(", "))
        clock_status = response.headers.get("X-Rhyme-Timing-Clock-Status")
    return RhymeTiming(word, (end - start) * 1000, (headers - start) * 1000,
                       float(timing["rhyme"]), float(timing["rhyme-cpu"]), clock_status)

def report_http(cache, samples):
    result = rep(f"HTTP 2k lookups, 16 concurrent, {cache}", [item.total for item in samples])
    rep("  engine wall", [item.engine for item in samples])
    rep("  engine CPU (independent clock, raw)", [item.cpu for item in samples])
    flagged = [item for item in samples if item.clock_status]
    print(f"  clock-inconsistent samples: {len(flagged)} (raw timing retained; do not infer off-CPU gap for flagged samples)")
    rep("  before headers outside engine", [item.headers - item.engine for item in samples])
    rep("  after headers", [item.total - item.headers for item in samples])
    if cache == "cold":
        for item in sorted(samples, key=lambda item: item.total, reverse=True)[:5]:
            print(f"  {item.word!r}: total={item.total:.2f}ms engine={item.engine:.2f}ms "
                  f"cpu={item.cpu:.2f}ms outside_before_headers={item.headers-item.engine:.2f}ms "
                  f"after_headers={item.total-item.headers:.2f}ms"
                  + (f" timing_clock_status={item.clock_status}" if item.clock_status else ""))
    return result

def hit_rel(word):
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(f"{base}/api/related?word={word}&limit=300&phrases=120", timeout=30) as response:
            response.read()
    except urllib.error.HTTPError as exc:
        # Words here are the fixed synthetic stress cohort, never user lyrics.
        raise RuntimeError(f"Related stress request failed for {word!r}: HTTP {exc.code}") from exc
    return (time.perf_counter() - start) * 1000

port = 18000 + random.randint(0, 999)
base = f"http://127.0.0.1:{port}"
srv = subprocess.Popen([sys.executable, os.path.join(ROOT, "server.py"), str(port)],
                       stdout=subprocess.PIPE, text=True)
try:
    if f"listening on :{port} " not in srv.stdout.readline():
        raise RuntimeError(f"Stress server failed to bind to port {port}")
    with urllib.request.urlopen(base + "/api/health", timeout=30) as response:
        if response.status != 200:
            raise RuntimeError("Stress server did not report healthy")
    words = [w for w in qs if w.isalpha()][:2000]
    start = time.perf_counter()
    with ThreadPoolExecutor(16) as ex:
        hl = list(ex.map(hit, words))
    duration = time.perf_counter() - start
    h95, h99 = report_http("cold", hl)
    print(f"  throughput={len(words)/duration:.0f} req/s")
    with ThreadPoolExecutor(16) as ex:
        report_http("warm", list(ex.map(hit, words)))

    rel_words = [w for w in words if e.info.get(w, {}).get("freq", 0) >= 4][:500]
    start = time.perf_counter()
    with ThreadPoolExecutor(16) as ex:
        related = list(ex.map(hit_rel, rel_words))
    r95, _ = rep(f"HTTP {len(rel_words)} related (300 words + phrases), 16 concurrent", related)
    print(f"  throughput={len(rel_words)/(time.perf_counter()-start):.0f} req/s")
    kids = subprocess.run(["pgrep", "-P", str(srv.pid)], capture_output=True, text=True).stdout.split()
    print(f"  server memory: master RSS={rss_mb(srv.pid):.0f} MB; workers={len(kids)}, RSS each≈{max([rss_mb(k) for k in kids] or [0]):.0f} MB, total PSS={pss_mb(srv.pid)+sum(pss_mb(k) for k in kids):.0f} MB")
finally:
    srv.terminate()
    srv.wait()
ok = c95 < 50 and h99 < 200 and r95 < 2000
print("STRESS", "PASS" if ok else "FAIL", f"(criteria: engine p95<50ms, HTTP cold p99<200ms, related p95<2000ms at 16 concurrent on a shared CI runner)"); sys.exit(0 if ok else 1)
