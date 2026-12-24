"""Audit local line-helper name preference and pre-limit lexical prioritization."""
import argparse
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from engine import Engine

WORDS="feet night light forget love rain time heart soul day dream grief pain sorrow sound ground cold fall down back free sky clear fear mind kind world word go flow fire desire true blue see me you stay away home alone".split()
TIERS=("perfect","near","slant")

def oracle(engine,prev,cur,include_names,limit=40,theme=None,theme_only=False):
    p,l=engine.analyze(prev+"\n"+cur)["lines"]
    needed=p["syllables"]-l["syllables"]
    fit=needed>=1 and p["words"][-1]["known"]
    def lookup(syllables):
        raw=engine.rhymes(p["end"],syllables=syllables,min_freq=2,limit=5000,theme=theme,theme_only=theme_only)
        rows={}
        for tier in TIERS:
            candidates=[x for x in raw[tier] if x["conf"] in ("dict","derived")
                        and re.search(r"[aeiouy]",x["word"]) and (include_names or x["word"] not in engine.case_only)]
            # Original full ordering already places theme matches first.
            # Preserve that priority while demoting only unclassified forms.
            candidates.sort(key=lambda x:(not x["themed"] if theme else False,
                                            not x["pos"] and not engine.verified_result_word(x["word"])))
            rows[tier]=candidates[:limit]
        return rows
    rows=lookup([needed] if fit else None)
    if fit and not (rows["perfect"] or rows["near"]):
        rows=lookup(None);fit=False
    return rows,fit

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output", type=Path,required=True)
    args=p.parse_args()
    e=Engine()
    rows=[]
    queries=[("I remember "+w,"I still") for w in WORDS]+[("The waves were crashing at my feet","My heart was skipping")]
    for prev,cur in queries:
        for theme in (None,"love"):
            for names in (False,True):
                actual=e.line_help(prev,cur,theme=theme,include_names=names)
                expected,fit=oracle(e,prev,cur,names,theme=theme)
                assert actual["suggestions"]==expected and actual["fits_count"]==fit,(prev,cur,names,theme)
                items=[x for tier in actual["suggestions"].values() for x in tier]
                if not names:assert not any(x["word"] in e.case_only for x in items)
                if actual["fits_count"]:assert all(x["syllables"]==actual["needed"] for x in items)
                rows.append({"previous":prev,"current":cur,"theme":theme,"include_names":names,
                             "fit":fit,"needed":actual["needed"],"count":len(items),
                             "proper_names":[x["word"] for x in items if x["word"] in e.case_only],
                             "top":{tier:[x["word"] for x in actual["suggestions"][tier][:8]] for tier in TIERS}})
    args.output.write_text(json.dumps(rows,indent=2)+"\n")
    print("cases",len(rows),"rows",sum(r["count"] for r in rows),"opt-in names",sum(len(r["proper_names"]) for r in rows))

if __name__=="__main__":main()
