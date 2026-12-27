"""Inventory present source artifacts; hashes identify local bytes, not upstream origin."""
import argparse
from collections import Counter
import hashlib
import json
import pickle
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(root=ROOT):
    data = root / "data"
    files = sorted(subprocess.check_output(
        ["git", "ls-files", "data"], cwd=root, text=True).splitlines())
    files.append("data/wordnet.zip")  # existing build verifies the archive's fixed digest
    artifacts = {}
    for name in sorted(set(files)):
        path = root / name
        artifacts[name] = {"sha256": sha(path), "bytes": path.stat().st_size}
    with (data / "index.pkl").open("rb") as f:
        info = pickle.load(f)["info"]  # locally generated build index
    words = set()
    for file in sorted((data / "wordnet").glob("index.*")):
        for line in file.read_text().splitlines():
            if line and not line.startswith(" "):
                word = line.split()[0]
                if re.fullmatch("[a-zA-Z][a-zA-Z'-]*", word):
                    words.add(word.lower())
    missing = words - info.keys()
    return {
        "scope": "Local inventory, not upstream license clearance",
        "artifacts": artifacts,
        "indexed_spellings": len(info),
        "extra_word_rows": dict(Counter(line.split("\t")[1] for line in
                                     (data / "extra_words.tsv").read_text().splitlines())),
        "phrase_rows": dict(Counter(line.split("\t")[-1] for line in
                                    (data / "phrases.txt").read_text().splitlines())),
        "association_words": len(json.loads((data / "assoc/vocab.json").read_text())["words"]),
        "wordnet_single_spelling_probes": len(words),
        "wordnet_spellings_absent_from_index": len(missing),
        "missing_examples": sorted(missing)[:25],
        "scope_warning": "Missing spellings are candidates only: includes ambiguous, rare, names and forms without verified readings. No automatic import."
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = json.dumps(audit(), indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(result)
    else:
        print(result, end="")
