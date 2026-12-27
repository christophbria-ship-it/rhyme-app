"""Frozen songwriter result-relevance probes; both shipped offline formats.

Labels are manual examples, not complete relevance judgments. A second measure
evaluates strict top-ten candidates using raw CMUdict, not the search scorer.
"""
import argparse
from collections import defaultdict
import functools
import hashlib
import json
from pathlib import Path
import os
import re
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
K = 10


def load_cmu(path):
    dictionary = defaultdict(set)
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith(";;;"):
            continue
        word, *phones = line.split()
        stressed = [i for i, phone in enumerate(phones) if phone.endswith(("1", "2"))]
        if stressed:
            dictionary[re.sub(r"\(\d+\)$", "", word.lower())].add(
                tuple(re.sub(r"\d$", "", phone) for phone in phones[stressed[-1]:]))
    return dictionary


def grade(case, rows, cmu):
    query = case["query"]
    good, bad = set(case["good"]), set(case["bad"])
    if not good or good & bad or query in good | bad:
        raise ValueError(f"Invalid judgments for {query}")
    ranks = {row["word"]: i for i, row in enumerate(rows, 1)}
    if len(ranks) != len(rows):
        raise ValueError(f"Duplicate result rows for {query}")
    top = rows[:K]
    good_ranks = {w: ranks.get(w) for w in sorted(good)}
    bad_ranks = {w: ranks[w] for w in sorted(bad) if w in ranks}
    matched = [r for r in good_ranks.values() if r is not None]
    # This is reference agreement, not an exhaustive truth label: variants
    # absent from the raw source are explicitly unjudged.
    strict_reference = None
    if case["range"] == 0:
        strict_reference = {"matching": [], "divergent": [], "unjudged": []}
        for row in top:
            word = row["word"]
            key = ("unjudged" if not cmu.get(query) or not cmu.get(word)
                   else "matching" if cmu[query] & cmu[word] else "divergent")
            strict_reference[key].append(word)
    return {
        "query": query, "range": case["range"], "count": len(rows),
        "top": top, "positive_ranks": good_ranks, "negative_ranks": bad_ranks,
        "positives_found": len(matched), "positives_total": len(good),
        "positive_hits_at_10": sum(r <= K for r in matched),
        "negative_hits_at_10": sum(r <= K for r in bad_ranks.values()),
        "reciprocal_rank": round(1/min(matched), 6) if matched else 0,
        "judged_top_10": sum(row["word"] in good | bad for row in top),
        "reference_strict_top_10": strict_reference,
    }


def summarize(rows):
    reference = [r["reference_strict_top_10"] for r in rows if r["reference_strict_top_10"] is not None]
    return {
        "queries": len(rows),
        "empty_queries": [r["query"] for r in rows if not r["count"]],
        "labeled_positives_found": sum(r["positives_found"] for r in rows),
        "labeled_positives_total": sum(r["positives_total"] for r in rows),
        "labeled_positive_hits_at_10": sum(r["positive_hits_at_10"] for r in rows),
        "labeled_negative_hits_at_10": sum(r["negative_hits_at_10"] for r in rows),
        "queries_with_labeled_positive_at_10": sum(r["positive_hits_at_10"] > 0 for r in rows),
        "mean_reciprocal_rank": round(sum(r["reciprocal_rank"] for r in rows)/len(rows), 6) if rows else None,
        "judged_top_10": sum(r["judged_top_10"] for r in rows),
        "actual_top_10_slots": sum(len(r["top"]) for r in rows),
        "strict_reference_top_10": {k: sum(len(r[k]) for r in reference) for k in ("matching", "divergent", "unjudged")},
    }


def capture(site, cases, cmu):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *_):
            pass
    formats = []
    with tempfile.TemporaryDirectory() as directory:
        os.symlink(site.resolve(), Path(directory)/"rhyme-app")
        server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=directory))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                for scope in ("", "phone/"):
                    with browser.new_context(viewport={"width":360, "height":800}, has_touch=True) as context:
                        page = context.new_page()
                        page.goto(f"http://127.0.0.1:{server.server_address[1]}/rhyme-app/{scope}?w=night")
                        expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
                        page.wait_for_function("!!navigator.serviceWorker.controller")
                        context.set_offline(True)
                        data = page.evaluate("""async cases => {
                          const out=[];
                          for (const c of cases) {
                            const result=await SoundSearch.run(c.query,{range:c.range,sort:"score",mode:"Rhymes only",focus:"End rhyme",...(c.kind?{kind:c.kind}:{})});
                            out.push(result.rows.filter(r=>c.range!==0||r.strength===100).map(r=>({word:r.word,strength:r.strength,type:r.type,
                                score:Math.round(r.score*1000)/1000})));
                          }
                          return out;
                        }""", cases)
                        details = [grade(c, r, cmu) for c, r in zip(cases, data, strict=True)]
                        formats.append({"format": scope or "static",
                            "strict": summarize([r for r in details if r["range"] == 0]),
                            "near": summarize([r for r in details if r["range"] != 0]),
                            "all": summarize(details), "cases": details})
                browser.close()
        finally:
            server.shutdown()
    return formats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=ROOT/"site")
    parser.add_argument("--cases", type=Path, default=ROOT/"docs/relevance-audit-cases.json")
    args = parser.parse_args()
    cmu_path = ROOT/"data/cmudict.dict"
    cases = json.loads(args.cases.read_text())["cases"]
    if len({r["query"] for r in cases}) != len(cases):
        raise ValueError("Duplicate query")
    results = capture(args.site, cases, load_cmu(cmu_path))
    print(json.dumps({"case_source_sha256":hashlib.sha256(args.cases.read_bytes()).hexdigest(),
        "cmudict_sha256":hashlib.sha256(cmu_path.read_bytes()).hexdigest(),
        "formats":results, "top_k":K,
        "measurement_only":"Adverse rankings and unjudged results are retained, not treated as a passed quality gate."}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
