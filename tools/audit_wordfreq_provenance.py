"""Read-only reproduction of stored frequency data against a pinned public wheel.

Install wordfreq 3.1.1 in a separate audit environment. Verify the official
wheel against https://pypi.org/pypi/wordfreq/3.1.1/json before installing.
No pronunciation generation, dictionary changes, or network access here.
Optional upstream CMUdict clone must contain the pinned verification commit.
"""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess

from wordfreq import top_n_list, zipf_frequency
import wordfreq

ROOT = Path(__file__).resolve().parents[1]
WHEEL_SHA = "4b1c6ecffc6198be3396d5cf871c4423ca71c907c231348d352dd54d62b97473"
ENGLISH_SHA = "dffae8066b78dce0a6667cf5f58e567054f902674667090a7ac8a8a44628b05c"
CMU_COMMIT = "74790861f652b15e4ac49015a90074ad62a27690"
CMU_PATH_COMMIT = "0f8072f814306c5ee4fbf992ed853601b12c01f9"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def run(wheel, upstream):
    d = ROOT / "data"
    wheel_hash = sha(wheel.read_bytes())
    assert wheel_hash == WHEEL_SHA
    assert importlib.metadata.version("wordfreq") == "3.1.1"
    language_data = Path(wordfreq.__file__).parent / "data" / "large_en.msgpack.gz"
    assert sha(language_data.read_bytes()) == ENGLISH_SHA
    source = d / "cmudict.dict"
    cmu = set()
    for line in source.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            cmu.add(re.sub(r"\(\d+\)$", "", line.split()[0]).lower())
    extra = [line.split("\t", 1)[0] for line in (d / "extra_words.tsv").read_text().splitlines()]
    top = top_n_list("en", 1_000_000, wordlist="large")
    ok = re.compile(r"^[a-z][a-z'\-]*[a-z]$")
    candidates = [w for w in top if ok.match(w) and w not in cmu and "--" not in w]
    prefix = candidates[:len(extra)+1]
    # The observed selection is otherwise exactly this ordered prefix.
    # No claim about why this one source candidate was omitted.
    assert set(prefix)-set(extra) == {"nwc"} and not set(extra)-set(prefix)
    assert [w for w in prefix if w != "nwc"] == extra
    positive = {w: zipf_frequency(w, "en", wordlist="large") for w in cmu | set(extra)}
    positive = {w: z for w, z in positive.items() if z > 0}
    regenerated = "".join(f"{w}\t{positive[w]}\n" for w in sorted(positive)).encode()
    stored = (d / "zipf.tsv").read_bytes()
    assert regenerated == stored
    result = {
        "wordfreq": {
            "version": "3.1.1",
            "wheel_sha256": wheel_hash,
            "english_data_sha256": ENGLISH_SHA,
            "dependencies": {n: importlib.metadata.version(n) for n in
                ("ftfy", "langcodes", "locate", "msgpack", "regex", "wcwidth")},
            "zipf_sha256": sha(stored),
            "regenerated_sha256": sha(regenerated),
            "frequency_rows": len(positive),
            "exact_frequency_file_bytes": True,
            "extra_sha256": sha((d / "extra_words.tsv").read_bytes()),
            "extra_rows": len(extra),
            "source_top_count": len(top),
            "cmu_keys": len(cmu),
            "inferred_target": len(cmu)+len(prefix),
            "omitted_candidate": "nwc",
            "omitted_candidate_zero_based_index": prefix.index("nwc"),
            "exact_order_except_omission": True,
        }
    }
    packaged = (d / "WORDFREQ-NOTICE.txt").read_bytes()
    notice = packaged.split(b"===== BEGIN UPSTREAM WORDFREQ NOTICE =====\n",1)[1].split(b"\n===== END UPSTREAM WORDFREQ NOTICE =====",1)[0]
    license_notice = packaged.split(b"===== BEGIN UPSTREAM WORDFREQ PACKAGE LICENSE =====\n",1)[1].split(b"\n===== END UPSTREAM WORDFREQ PACKAGE LICENSE =====",1)[0]
    assert sha(notice) == "d9b104dafe63886af55e7cea7484824e32e12d4e1f57f319923dd643b36d6b15"
    assert sha(license_notice) == "262b51ebd3e7e29d3e5b82cb1fceefcf0a0db5627f119d4ad85157adfb6e16fe"
    result["wordfreq"].update({
        "upstream_notice_commit": "912caf64b657478d1dff1138efdc078947d54bb1",
        "upstream_notice_sha256": sha(notice),
        "upstream_package_license_sha256": sha(license_notice),
        "packaged_notice_sha256": sha(packaged),
    })
    if upstream:
        git = lambda *args: subprocess.check_output(["git", "-C", str(upstream), *args])
        official_dict = git("show", f"{CMU_COMMIT}:cmudict.dict")
        official_license = git("show", f"{CMU_COMMIT}:LICENSE")
        prior_dict = git("show", f"{CMU_PATH_COMMIT}:cmudict.dict")
        assert official_dict == prior_dict == source.read_bytes()
        assert official_license == (d / "CMUdict-LICENSE.txt").read_bytes()
        result["cmudict"] = {
            "verified_commit": CMU_COMMIT,
            "matching_path_commit": CMU_PATH_COMMIT,
            "dictionary_blob": git("rev-parse", f"{CMU_COMMIT}:cmudict.dict").decode().strip(),
            "dictionary_sha256": sha(official_dict),
            "license_sha256": sha(official_license),
            "exact_dictionary_bytes": True,
            "exact_license_bytes": True,
        }
    return result

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wheel", type=Path, required=True)
    p.add_argument("--cmudict-upstream", type=Path)
    p.add_argument("--output", type=Path, required=True)
    a=p.parse_args()
    a.output.write_text(json.dumps(run(a.wheel, a.cmudict_upstream), indent=2)+"\n")
