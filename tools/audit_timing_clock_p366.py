"""Reproduce the independent clock, actual helper, and canonical HTTP timing audits."""
import argparse
import hashlib
import json
import os
import platform
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def independent(output):
    raw = getattr(time, "CLOCK_MONOTONIC_RAW", None)
    out = {"platform": platform.platform(),
           "clock_info": {k: vars(time.get_clock_info(k)) for k in ("perf_counter", "thread_time", "monotonic")},
           "raw_clock_resolution": time.clock_getres(raw) if raw is not None else None, "samples": []}
    for i in range(30):
        raw0 = time.clock_gettime_ns(raw) if raw is not None else None
        wall0 = time.perf_counter_ns()
        cpu0 = time.thread_time_ns()
        stop = wall0 + int((25, 75, 150, 550)[i % 4] * 1e6)
        n = 0
        while time.perf_counter_ns() < stop:
            n += 1
        cpu1 = time.thread_time_ns()
        wall1 = time.perf_counter_ns()
        raw1 = time.clock_gettime_ns(raw) if raw is not None else None
        out["samples"].append({"trial": i + 1, "iterations": n, "wall_ms": (wall1-wall0)/1e6,
                               "cpu_ms": (cpu1-cpu0)/1e6, "raw_wall_ms": (raw1-raw0)/1e6 if raw0 is not None else None})
    output.write_text(json.dumps(out, indent=2) + "\n")


def helper(output):
    sys.path.insert(0, str(ROOT))
    import server
    rows = []
    for i in range(40):
        start = server.start_rhyme_clocks()
        until = time.perf_counter_ns() + int((25, 75, 150, 550)[i % 4] * 1e6)
        n = 0
        while time.perf_counter_ns() < until:
            n += 1
        wall, timing, status = server.finish_rhyme_clocks(start)
        metrics = dict(z.split(";dur=") for z in timing.split(", "))
        cpu = float(metrics["rhyme-cpu"])
        assert wall == float(metrics["rhyme"]) and bool(status) == (cpu > wall)
        rows.append({"trial": i+1, "iterations": n, "wall_ms": wall, "cpu_ms": cpu, "status": status})
    output.write_text(json.dumps(rows, indent=2) + "\n")


def http(server, output):
    rows, logs = [], []
    queries = ["Silver", "night", "forget", "banjo", "heart", "sorrow", "orange", "love", "purple",
               "month", "promise", "truth", "silver", "forget", "night", "recheck", "tomorrow",
               "lost", "hope", "illusion", "silver"]
    for trip in range(3):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        error_path = output.with_name(output.stem + f"-stderr-{trip}.log")
        with error_path.open("w") as stderr:
            proc = subprocess.Popen([sys.executable, str(server.resolve()), str(port)],
                                    stdout=subprocess.PIPE, stderr=stderr, text=True,
                                    env={**os.environ, "WORKERS": "1"})
            try:
                assert f"listening on :{port} " in proc.stdout.readline()
                with urllib.request.urlopen(base + "/api/health", timeout=30) as response:
                    assert response.status == 200
                for i, w in enumerate(queries):
                    start = time.perf_counter_ns()
                    with urllib.request.urlopen(base + f"/api/rhymes?word={w}&syllables=3&limit=10",
                                                timeout=30) as response:
                        body = json.loads(response.read())
                        client = (time.perf_counter_ns()-start)/1e6
                        assert response.status == 200
                        st = response.headers["Server-Timing"]
                        parts = dict(x.split(";dur=",1) for x in st.split(", "))
                        cpu, elapsed = float(parts["rhyme-cpu"]), float(parts["rhyme"])
                        assert elapsed == body.pop("elapsed_ms")
                        rows.append({"trip": trip+1, "index": i, "word": w, "server_timing": st,
                                     "elapsed_ms": elapsed, "cpu_ms": cpu, "client_ms": client,
                                     "cpu_minus_wall_ms": round(cpu-elapsed,2),
                                     "clock_status": response.headers.get("X-Rhyme-Timing-Clock-Status"),
                                     "body_sha256": hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()})
            finally:
                proc.terminate()
                proc.wait(timeout=30)
        logs.append({"file":error_path.name, "lines":error_path.read_text().splitlines()})
    output.write_text(json.dumps({"samples":rows,"logs":logs},indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("independent", "helper", "http"))
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--server", type=Path, default=ROOT/"server.py")
    args = p.parse_args()
    if args.mode == "independent":
        independent(args.output)
    elif args.mode == "helper":
        helper(args.output)
    else:
        http(args.server,args.output)
