"""Evidence-bounded songwriter choice evaluation.

Recheck the fixed P179 reference sample using current development builds.
The competitor observations are deliberately historical, not fresh live tests.
Recorded workflow reviews support use-case choices, not winner rankings.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.audit_competitor_criteria import PROBES, PRODUCTS, aggregate
from tools.audit_result_relevance import capture, load_cmu

def evidence(path):
    return json.loads(path.read_text())

def counts(review, key, network, errors):
    rows=review[key]
    if len(rows)!=6 or {(r["scope"],r["trial"]) for r in rows}!={(s,i) for s in ("primary","phone/") for i in (1,2,3)}:
        raise ValueError("Expected six reviewed format contexts")
    task_names=[tuple(t["task"] for t in r["tasks"]) for r in rows]
    if len(set(task_names))!=1 or len(task_names[0])!=6 or len(set(task_names[0]))!=6:
        raise ValueError("Incomplete or inconsistent reviewed workflow set")
    tasks=[t for r in rows for t in r["tasks"]]
    return {"contexts":len(rows),"passed":sum(t["passed"] is True for t in tasks),
            "total":len(tasks),"external_requests":sum(len(r[network]) for r in rows),
            "page_errors":sum(len(r[errors]) for r in rows)}

def comparison(ledger):
    if set(ledger["competitors"])!=set(PRODUCTS) or ledger["probes"]!=PROBES:
        raise ValueError("Comparator protocol changed")
    summary={}
    for name in PRODUCTS:
        data=ledger["competitors"][name]
        summary[name]={}
        for mode in ("listed","native_exact"):
            result=aggregate(data["queries"],mode)
            if result!=data[mode]:
                raise ValueError(f"Invalid recorded comparison counts: {name}/{mode}")
            summary[name][mode]=result
    return summary

def evaluate(site, docs):
    names=["competitor-criteria-p179.json","frustration-review-p243.json",
           "rapper-workflow-review-p230.json","recording-workflow-review-p232.json",
           "speed-review-p239.json","accuracy-review-p241.json"]
    source={n:evidence(docs/n) for n in names}
    cases=[{"query":q,"range":0,"kind":"Words","good":targets,"bad":[]} for q,targets in PROBES.items()]
    builds=capture(site,cases,load_cmu(ROOT/"data/cmudict.dict"))
    return {
        "scope":"Writer choice by task; no combined score or universal winner",
        "competitor_observation":"P179 dated Dec 24, 2026; not refetched; exact and mixed modes differ",
        "reference_probes":PROBES, "competitors":comparison(source[names[0]]),
        "current_development":builds,
        "workflow_reviews":{
            "songwriter":counts(source[names[1]],"corrected_workflow","external_requests","page_errors"),
            "rapper":counts(source[names[2]],"final","external","errors"),
            "recording_text":counts(source[names[3]],"final","external","errors")},
        "source_sha256":{n:hashlib.sha256((docs/n).read_bytes()).hexdigest() for n in names},
        "limits":["Only a fixed 18-word exact-reference sample is shared with external products.",
                  "Unmeasured comparator modes are not zero.",
                  "No independent artist preference panel or physical Galaxy A16 results.",
                  "Offline text workflows are not actual vocal-delivery models.",
                  "Cold startup, broader search latency and semantic relevance remain open.",
                  "The current development build is not the pinned preview or production release."]}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--site",type=Path,default=ROOT/"site")
    p.add_argument("--docs",type=Path,default=ROOT/"docs")
    args=p.parse_args()
    print(json.dumps(evaluate(args.site,args.docs),indent=2))
