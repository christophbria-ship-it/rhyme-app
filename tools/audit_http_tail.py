"""Reproduce the fixed 2k cold HTTP request corpus with scheduler telemetry.

No acceptance thresholds changed. Compare worker counts under the same 16
clients; the historical runner had no per-request context-switch data.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import random
import socket
import statistics
import subprocess
import sys
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from engine import Engine

def corpus():
    e=Engine()
    r=random.Random(42)
    common=[w for w in e.words if e.info[w]["freq"]>=3 and w.isalpha()]
    qs=r.sample(common,5000)+r.sample(e.words,4000)+[
        "".join(r.choices("abcdefghijklmnopqrstuvwxyz",k=r.randint(4,10))) for _ in range(1000)]
    r.shuffle(qs)
    return [w for w in qs if w.isalpha()][:2000]

def pct(xs,p):
    xs=sorted(xs)
    return xs[min(len(xs)-1,int(len(xs)*p/100))]
def pss(pid):
    try:return sum(int(x.split()[1]) for x in open(f"/proc/{pid}/smaps_rollup") if x.startswith("Pss:"))/1024
    except OSError:return None

def canonical_response_digest(body):
    """Exclude only the measured wall-time field; preserve all result arrays."""
    payload = json.loads(body)
    payload.pop("elapsed_ms")
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def one(words,workers,threads=0,engine_slots=0,*,server_script=None,response_digests=False):
    with socket.socket() as s:
        s.bind(("127.0.0.1",0));port=s.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    script=server_script or ROOT/("tools/gc_profile_server.py" if os.environ.get("RHYME_DIAG_GC")=="1" else "server.py")
    proc=subprocess.Popen([sys.executable,str(script),str(port)],stdout=subprocess.PIPE,
        text=True,env={**os.environ,"WORKERS":str(workers),"RHYME_DIAG_SWITCHES":"1","RHYME_MAX_THREADS":str(threads),"RHYME_ENGINE_SLOTS":str(engine_slots)})
    try:
        if f"listening on :{port} " not in proc.stdout.readline():raise RuntimeError("Server startup failed")
        with urllib.request.urlopen(base+"/api/health",timeout=30) as r:assert r.status==200
        def hit(word):
            start=time.perf_counter()
            start_ns=time.perf_counter_ns()
            with urllib.request.urlopen(f"{base}/api/rhymes?word={word}&limit=300",timeout=30) as r:
                headers=time.perf_counter();body=r.read();end=time.perf_counter()
                metrics=dict(item.split(";dur=",1) for item in r.headers["Server-Timing"].split(", "))
                switches=r.headers.get("X-Rhyme-Context-Switches")
                voluntary,involuntary=map(int,switches.split(",")) if switches else (None,None)
                pid=r.headers.get("X-Rhyme-Worker")
                clock_status=r.headers.get("X-Rhyme-Timing-Clock-Status")
                assert r.status==200
            sample={"word":word,"start_ns":start_ns,"end_ns":time.perf_counter_ns(),"pid":pid,"total_ms":round((end-start)*1000,3),
                "headers_ms":round((headers-start)*1000,3),"engine_ms":float(metrics["rhyme"]),
                "cpu_ms":float(metrics["rhyme-cpu"]),"clock_status":clock_status,"voluntary":voluntary,"involuntary":involuntary,
                "bytes":len(body)}
            if response_digests:
                sample["body_sha256"]=hashlib.sha256(body).hexdigest()
                sample["canonical_sha256"]=canonical_response_digest(body)
            return sample
        t=time.perf_counter()
        with ThreadPoolExecutor(16) as pool:
            rows=list(pool.map(hit,words))
        elapsed=time.perf_counter()-t
        kids=subprocess.run(["pgrep","-P",str(proc.pid)],capture_output=True,text=True).stdout.split()
        memory=[pss(pid) for pid in [str(proc.pid),*kids]]
        return {"workers":workers,"threads_per_worker":threads,"engine_slots_per_worker":engine_slots,"total_pss_mib":sum(memory) if all(m is not None for m in memory) else None,
            "throughput":len(words)/elapsed,"p99_ms":pct([r["total_ms"] for r in rows],99),
            "engine_p99_ms":pct([r["engine_ms"] for r in rows],99),
            "cpu_p99_ms":pct([r["cpu_ms"] for r in rows],99),"clock_inconsistent_count":sum(bool(r["clock_status"]) for r in rows),"samples":rows}
    finally:
        proc.terminate();proc.wait(timeout=30)

def run(repeats,worker_counts,thread_counts=(0,),engine_counts=(0,)):
    words=corpus(); rows=[]
    for trial in range(repeats):
        order=[(w,t,e) for w in worker_counts for t in thread_counts for e in engine_counts]
        if trial%2:order.reverse()
        for workers,threads,engine_slots in order:
            row=one(words,workers,threads,engine_slots);row["trial"]=trial+1;rows.append(row)
            print(f"trial {trial+1} workers {workers} threads {threads} engine_slots {engine_slots}: p99 {row['p99_ms']} ms",file=sys.stderr,flush=True)
    return {"cpu_count":os.cpu_count(),"affinity_count":len(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else None,
        "corpus_sha256":hashlib.sha256("\n".join(words).encode()).hexdigest(),"words":len(words),
        "clients":16,"gate_ms":200,"rows":rows}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repeats",type=int,default=3)
    p.add_argument("--workers",type=int,nargs="+",default=[4,8])
    p.add_argument("--threads",type=int,nargs="+",default=[0])
    p.add_argument("--engine-slots",type=int,nargs="+",default=[0])
    a=p.parse_args()
    print(json.dumps(run(a.repeats,a.workers,a.threads,a.engine_slots),separators=(",",":")))
