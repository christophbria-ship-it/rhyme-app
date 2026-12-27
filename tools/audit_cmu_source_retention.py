"""Check raw CMUdict pronunciation retention against the built trusted index.

This checks preservation and explicit review exceptions; it does not recertify
every review source or assert that CMUdict itself is error-free.
"""
import collections
import json
import pickle
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
D=ROOT/"data"
def main():
    source=collections.defaultdict(set)
    for line in (D/"cmudict.dict").read_text(encoding="utf-8").splitlines():
        line=line.split("#")[0].strip()
        if not line:
            continue
        word,*phones=line.split()
        source[re.sub(r"\(\d+\)$","",word).lower()].add(" ".join(phones))
    index=pickle.load(open(D/"index.pkl","rb"))["info"]
    reviewed=json.loads((D/"reviewed-words.json").read_text())
    moved={(entry["separate_from"],entry["phones"]):w for w,entry in reviewed.items() if entry.get("separate_from")}
    missing_words=[]
    differences=[]
    common=readings=0
    for word,raw in source.items():
        record=index.get(word)
        if not record:
            missing_words.append({"word":word,"recorded_policy":"unreviewed dotted form" if "." in word else "unexplained"})
            continue
        common+=1
        readings+=len(raw)
        missing=raw-set(record["prons"])
        for pronunciation in sorted(missing):
            destination=moved.get((word,pronunciation))
            if pronunciation in reviewed.get(word,{}).get("excluded_phones",[]):
                reason="explicit reviewed exclusion"
            elif destination and pronunciation in index.get(destination,{}).get("prons",[]):
                reason="retained under separated initialism"
            else:
                reason="unexplained"
            differences.append({"word":word,"raw":pronunciation,"reason":reason,"destination":destination})
    result={"source_words":len(source),"source_words_in_index":common,"source_readings_on_shared_words":readings,
            "missing_words":missing_words,"changed_readings":differences,
            "unexplained":sum(x["recorded_policy"]=="unexplained" for x in missing_words)+sum(x["reason"]=="unexplained" for x in differences)}
    print(json.dumps(result,indent=2))
    if result["unexplained"]:
        raise SystemExit(1)
if __name__=="__main__":main()
