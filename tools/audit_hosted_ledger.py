"""Validate an immutable hosted acceptance snapshot without hiding failures."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "docs/hosted-acceptance-ledger-p124-p173.json"
RUN_URL = "https://github.com/christophbria-ship-it/rhyme-app/actions/runs/"


def validate_ledger(data, commits):
    checkpoints = list(range(data["first_checkpoint"], data["last_checkpoint"] + 1))
    records = data["records"]
    if [r["checkpoint"] for r in records] != checkpoints:
        raise ValueError("Missing, duplicate or unordered checkpoint")
    runs = set()
    counts = Counter()
    for r in records:
        if commits.get(r["checkpoint"]) != r["commit"]:
            raise ValueError("Commit mismatch: " + str(r["checkpoint"]))
        if r["run_id"] in runs or r["url"] != RUN_URL + str(r["run_id"]):
            raise ValueError("Duplicate run or invalid run link")
        runs.add(r["run_id"])
        if r["status"] != "completed":
            if r["conclusion"] is not None:
                raise ValueError("Incomplete run given a conclusion")
            counts["incomplete"] += 1
        elif r["conclusion"] == "success":
            if r.get("failed_tests") or r.get("timeout") or r.get("failed_steps"):
                raise ValueError("Successful run contains adverse evidence")
            counts["success"] += 1
        else:
            if not r["conclusion"] or not r.get("failed_steps") or not (
                    r.get("failed_tests") or r.get("timeout") or r.get("reported_counts")):
                raise ValueError("Missing adverse result evidence")
            counts["non_success"] += 1
    if sum(counts.values()) != len(checkpoints):
        raise ValueError("Denominator mismatch")
    return {"checkpoints": len(checkpoints), **{k: counts[k] for k in ("success", "non_success", "incomplete")}}


def commit_index(ref):
    result = subprocess.check_output(["git", "-C", str(ROOT), "log", "--first-parent",
                                      "--format=%H%x09%s", ref], text=True)
    commits = {}
    for line in result.splitlines():
        sha, subject = line.split("\t", 1)
        match = re.match(r"P(\d+) ", subject)
        if match:
            number = int(match[1])
            if number in commits:
                raise ValueError("Duplicate named checkpoint: " + str(number))
            commits[number] = sha
    return commits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, default=LEDGER)
    parser.add_argument("--ref", default="HEAD")
    args = parser.parse_args()
    print(json.dumps(validate_ledger(json.loads(args.ledger.read_text()), commit_index(args.ref)), indent=2))


if __name__ == "__main__":
    main()
