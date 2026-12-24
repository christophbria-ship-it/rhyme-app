"""Compare the P67 rebuilt candidate set with the full P192 review.

Usage: python tools/audit_closed_compounds.py /path/to/rebuilt-P67
The historical checkout must have run build_index.py and build_static.py.
"""
import argparse
import json
import pickle
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("historical", type=Path)
    args = parser.parse_args()
    historical = args.historical.resolve()
    # Import historical engine only in its own subprocess; do not apply new
    # spelling/eligibility changes to the original candidate selection.
    criteria = subprocess.check_output(
        [sys.executable, "-c", "import engine,json; print(json.dumps([sorted(engine.case_only_words()),sorted(engine.LYRIC_SPELLINGS)]))"],
        cwd=historical, text=True,
    )
    case_only, lyrics = map(set, json.loads(criteria))
    with (historical / "data/index.pkl").open("rb") as f:
        info = pickle.load(f)["info"]
    candidates = {
        w for w, rec in info.items() if not rec["pos"] and rec["freq"] < 4.5
        and rec["conf"] != "g2p" and w not in case_only and w not in lyrics
    }
    pairs = {
        (hyphen.replace("-", ""), hyphen)
        for p in (historical / "site/data/definitions").glob("?.json")
        for hyphen in json.loads(p.read_text())
        if "-" in hyphen and hyphen.replace("-", "") in candidates
    }
    ledger = json.loads((ROOT / "docs/closed-compound-review-p192.json").read_text())
    recorded = {(r["closed"], r["hyphen"]) for r in ledger}
    if len(ledger) != len(recorded) or len(candidates) != 83654 or len(pairs) != 43 or recorded != pairs:
        raise SystemExit(f"Historical mismatch: {len(candidates)=} {len(pairs)=}, missing={pairs-recorded}, excess={recorded-pairs}")
    for r in ledger:
        rec = info[r["closed"]]
        if rec["prons"] != r["original_readings"] or rec["conf"] != r["original_confidence"]:
            raise SystemExit(f"Historical pronunciation mismatch: {r['closed']}")
    counts = {status: sum(r["decision"] == status for r in ledger) for status in ("admit", "retain", "withhold")}
    print(json.dumps({"historical_untagged": len(candidates), "matched_pairs": len(pairs), "reviewed": counts}, sort_keys=True))


if __name__ == "__main__":
    main()
