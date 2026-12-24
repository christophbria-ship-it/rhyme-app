"""Comparable retrieval criteria; unavailable observations are never zero scores."""
import argparse
from collections import OrderedDict
from html.parser import HTMLParser
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.audit_result_relevance import capture, load_cmu
PROBES = OrderedDict(cat=["bat","hat","gnat"], night=["light","flight","knight"],
    forget=["regret","upset","silhouette"], love=["glove","above","shove"],
    time=["rhyme","chime","climb"], sound=["bound","ground","around"])
PRODUCTS = ("RhymeZone","Rhymer","RapPad","MasterWriter","LyricStudio","B-Rhymes","Songcraft","RhymeBrain")


def normalize(w):
    return w.strip().casefold()


class ResultLinks(HTMLParser):
    """Only result-word anchors, not navigation/body mentions."""
    def __init__(self, product):
        super().__init__(convert_charrefs=True)
        self.product = product
        self.words = []
        self.buffer = None

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "a" and (
            (self.product == "Rhymer" and {"btn","c"} <= set(attr.get("class","").split()))
            or (self.product == "RapPad" and attr.get("href","").startswith("/rhymes-with/"))):
            self.buffer = []

    def handle_data(self, value):
        if self.buffer is not None:
            self.buffer.append(value)

    def handle_endtag(self, tag):
        if tag == "a" and self.buffer is not None:
            self.words.append(normalize("".join(self.buffer)))
            self.buffer = None


def evaluate(query, words, exact, source, mode, count_kind, digest=None, **extra):
    targets = PROBES[query]
    all_words = set(map(normalize, words)) if words is not None else None
    exact_words = set(map(normalize, exact)) if exact is not None else None
    if exact_words is not None and (all_words is None or not exact_words <= all_words):
        raise ValueError("Exact set must be a subset of observed results")
    return {"query":query,"source":source,"mode":mode,"count_kind":count_kind,"sha256":digest,
            "rows":len(all_words) if all_words is not None else None,
            "exact_rows":len(exact_words) if exact_words is not None else None,
            "listed":{w:w in all_words if all_words is not None else None for w in targets},
            "native_exact":{w:w in exact_words if exact_words is not None else None for w in targets},
            **extra}


def aggregate(rows, key):
    if [r["query"] for r in rows] != list(PROBES):
        raise ValueError("Each product must use every shared query in order")
    statuses = [value for row in rows for value in row[key].values()]
    return {"found":sum(v is True for v in statuses),"missed":sum(v is False for v in statuses),
            "unmeasured":sum(v is None for v in statuses),"possible":18}


def capture_public(raw):
    result = {}
    for name,prefix in (("Rhymer","rhymer"),("RapPad","rappad"),("RhymeBrain","rhymebrain")):
        rows=[]
        for q,targets in PROBES.items():
            if name=="RhymeBrain":
                path=raw/f"{prefix}-{q}.json"
                payload=path.read_bytes()
                items=json.loads(payload)
                if not isinstance(items,list) or not items:
                    raise ValueError("No usable API data")
                words=[r["word"] for r in items]
                exact=[r["word"] for r in items if int(r["score"])>=300]
                scores={w:next((int(r["score"]) for r in items if normalize(r["word"])==w),None) for w in targets}
                rows.append(evaluate(q,words,exact,f"https://rhymebrain.com/talk?function=getRhymes&word={q}",
                    "API: score >= 300 according to publisher docs","distinct returned spellings",hashlib.sha256(payload).hexdigest(),
                    target_scores=scores, highest_score=max(int(r["score"]) for r in items)))
            else:
                path=raw/f"{prefix}-{q}.html";payload=path.read_bytes()
                parser=ResultLinks(name);parser.feed(payload.decode("utf-8",errors="replace"))
                if not parser.words:
                    raise ValueError("No result-word links")
                url=(f"https://www.rhymer.com/{q}.html" if name=="Rhymer" else
                     f"https://www.rappad.co/rhymes-with?word={q}")
                rows.append(evaluate(q,parser.words,parser.words if name=="Rhymer" else None,url,
                    "End rhymes" if name=="Rhymer" else "Mixed list; no explicit exact filter retrieved",
                    "distinct linked entries",hashlib.sha256(payload).hexdigest()))
        result[name]=rows
    return result


def load_reviewed_observations():
    # Manual evidence for cached result pages and non-comparable access paths.
    data=json.loads((ROOT/"docs/competitor-observations-p179.json").read_text())
    result={}
    for name,entry in data.items():
        if name=="RhymeZone":
            result[name]=[]
            for q,targets in PROBES.items():
                row=entry["queries"][q]
                observation=evaluate(q,row["observed_targets"],row["observed_targets"],row["source"],
                   "Rhymes (exact); indexed result-page snapshot","publisher-reported total",direct_http=403)
                # The checked targets are not the whole list; preserve reported
                # totals in a separate field, not a synthetic distinct count.
                observation["rows"]=None
                observation["exact_rows"]=None
                observation["reported_rows"]=row["reported_rows"]
                result[name].append(observation)
        else:
            result[name]=[evaluate(q,None,None,entry["source"],entry["reason"],"unmeasured",access=entry["access"]) for q in PROBES]
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw",type=Path,required=True,help="Locally downloaded public response snapshots")
    p.add_argument("--site",type=Path,default=ROOT/"site")
    args=p.parse_args()
    data={**load_reviewed_observations(),**capture_public(args.raw)}
    if set(data)!=set(PRODUCTS):
        raise ValueError("Incomplete or unexpected competitor cohort")
    cases=[{"query":q,"range":0,"kind":"Words","good":targets,"bad":[]} for q,targets in PROBES.items()]
    builds=capture(args.site,cases,load_cmu(ROOT/"data/cmudict.dict"))
    output={"protocol":"Same six inputs and exact whole-word spelling, case-folded, anywhere in returned results. Evaluate native declared exact mode separately. Blocked/unknown = unmeasured, never zero. Reported counts, distinct linked counts, mixed/API modes and caches are not equivalent.",
            "probes":PROBES,"competitors":{name:{"listed":aggregate(data[name],"listed"),"native_exact":aggregate(data[name],"native_exact"),"queries":data[name]} for name in PRODUCTS},
            "development":builds}
    print(json.dumps(output,indent=2))


if __name__=="__main__":
    main()
