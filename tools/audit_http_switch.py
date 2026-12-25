"""Compare isolated CPython switch intervals against the same 2k HTTP corpus.

This is an experimental diagnostic, not the full stress acceptance harness.
All timing measurements finish before result fingerprint work on each client.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from audit_http_tail import corpus, one, pct


def cpu_ticks():
    with open("/proc/stat") as handle:
        return [int(value) for value in handle.readline().split()[1:]]


def run(repeats):
    words = corpus()
    intervals = (0.005, 0.002, 0.001)
    script = Path(__file__).with_name("switch_interval_server.py")
    rows = []
    baseline = None
    previous = os.environ.get("RHYME_DIAG_SWITCH_INTERVAL")
    try:
        for trial in range(1, repeats + 1):
            for interval in (intervals if trial % 2 else reversed(intervals)):
                os.environ["RHYME_DIAG_SWITCH_INTERVAL"] = str(interval)
                start = cpu_ticks()
                row = one(words, 4, server_script=script, response_digests=True)
                end = cpu_ticks()
                row.update(interval=interval, trial=trial,
                           cpu_stat_delta=[b-a for a,b in zip(start,end)])
                samples = row.pop("samples")
                fingerprints = [(s["word"], s["canonical_sha256"]) for s in samples]
                if baseline is None:
                    baseline = fingerprints
                row["canonical_mismatches"] = sum(a != b for a,b in zip(baseline,fingerprints))
                row["canonical_set_sha256"] = hashlib.sha256(json.dumps(fingerprints).encode()).hexdigest()
                row["top20"] = sorted(samples, key=lambda s: -s["total_ms"])[:20]
                row["phase_p99"] = {key:pct([s[key] for s in samples],99) for key in
                                    ("headers_ms","engine_ms","cpu_ms","total_ms")}
                row["scheduler_gap_p99"] = pct([s["engine_ms"]-s["cpu_ms"] for s in samples],99)
                if len(fingerprints) != len(baseline) or row["canonical_mismatches"]:
                    raise ValueError(f"Canonical response differs: {trial=}, {interval=}")
                rows.append(row)
                print(f"{trial=} {interval=} p99={row['p99_ms']} ms",file=sys.stderr,flush=True)
    finally:
        if previous is None:
            os.environ.pop("RHYME_DIAG_SWITCH_INTERVAL",None)
        else:
            os.environ["RHYME_DIAG_SWITCH_INTERVAL"] = previous
    return {"corpus_sha256":hashlib.sha256("\n".join(words).encode()).hexdigest(),
            "words":len(words), "contexts":len(rows), "rows":rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("repeats must be positive")
    print(json.dumps(run(args.repeats),indent=2))
