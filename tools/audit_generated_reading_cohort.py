"""Compare a frozen high-frequency generated cohort to source-reviewed readings.

Peer counts use the P201 verified dictionary as a fixed reference universe;
a shared stressed ending signature is a phonetic proxy, not a rating of
lyrical usefulness. Requires the rebuilt P201 index and current index.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from engine import Engine
from build_index import keys, rhyme_tail, strip, VOWELS, DOCUMENTED_WORDS


def signature(phones):
    tail=rhyme_tail(phones)
    if not any(p[-1] in "12" for p in tail):
        return None
    stress=tuple("1" if p[-1] in "12" else "0" for p in tail if strip(p) in VOWELS)
    return keys(phones)[0],stress


def peers(reference, phones, excluded):
    target=signature(phones)
    if not target:return set()
    return {w for i in reference.idx["perfect"].get(target[0],())
            if (w:=reference.words[i]) not in excluded and reference.verified_result_word(w)
            and any(signature(p.split())==target for p in reference.info[w]["prons"])}


def audit(before_path,cohort_path):
    reference=Engine(str(before_path))
    current=Engine()
    cohort=json.loads(cohort_path.read_text())
    expected={w for w,entry in reference.info.items() if entry["conf"]=="g2p" and entry["freq"]>=3.5}
    assert expected=={r["word"] for r in cohort["cohort"]} and len(expected)==57
    results=[]
    for record in cohort["cohort"]:
        w=record["word"];before=reference.info[w];after=current.info[w]
        assert before["prons"]==record["raw_phones"] and before["freq"]==record["frequency"]
        decision=record["decision"];canonical=reference.lookup_aliases.get(w)
        q=current.rhymes(w,verified_words=True,limit=1)
        raw=peers(reference,before["prons"][0].split(),{w})
        row={"word":w,"decision":decision,"before_phones":before["prons"],"after_phones":after["prons"],
             "after_confidence":after["conf"],"verified_result_eligible":current.verified_result_word(w),
             "before_verified_exact_query_count":record["before_verified_perfect_count"],
             "after_verified_exact_query_count":q["perfect_total"],
             "hypothetical_raw_exact_peers":len(raw)}
        if decision=="admit_source_reviewed":
            assert w in DOCUMENTED_WORDS and after["conf"]=="dict" and row["verified_result_eligible"]
            assert after["prons"]==record["source_recorded_phones"]
            verified=set().union(*(peers(reference,p.split(),{w}) for p in after["prons"]))
            row.update(verified_reference_peers=len(verified),
                       shared_guess_peers=len(raw&verified),
                       guess_only_peers=len(raw-verified),
                       source_only_peers=len(verified-raw))
            common=lambda ws:sorted(ws,key=lambda name:(-reference.info[name]["freq"],name))
            row["common_source_peer_examples"]=common(verified)[:5]
            row["common_guess_only_examples"]=common(raw-verified)[:5]
            row["common_source_only_examples"]=common(verified-raw)[:5]
            if verified:
                anchor=(common({v for v in verified if len(v)>=3}) or common(verified))[0]
                strict=current.rhymes(anchor,verified_words=True,limit=5000)
                assert any(x["word"]==w for x in strict["perfect"]),(w,anchor)
                row["verified_receiver_query"]=anchor
            else:row["verified_receiver_query"]=None
        elif decision=="retain_input_alias":
            assert canonical==record["existing_alias"]==current.lookup_aliases[w]
            assert after["conf"]=="g2p" and not row["verified_result_eligible"]
            row["query_alias"]=canonical
            assert q["confidence"] in ("dict","derived")
        else:
            assert decision=="withhold_estimate" and after["conf"]=="g2p" and not row["verified_result_eligible"]
            assert q["perfect_total"]==0
        results.append(row)
    accepted=[r for r in results if r["decision"]=="admit_source_reviewed"]
    summary={k:sum(r[k] for r in accepted) for k in ("hypothetical_raw_exact_peers","verified_reference_peers","shared_guess_peers","guess_only_peers","source_only_peers","before_verified_exact_query_count","after_verified_exact_query_count")}
    summary["admitted_count"]=len(accepted)
    summary["admitted_with_reference_peers"]=sum(bool(r["verified_receiver_query"]) for r in accepted)
    summary["aliases_unchanged"]=sum(r["decision"]=="retain_input_alias" for r in results)
    summary["withheld"]=sum(r["decision"]=="withhold_estimate" for r in results)
    return {"protocol":"Frozen P201 Zipf >=3.50 cohort; strictly stressed exact-ending reference signature over the fixed P201 verified peer vocabulary. Raw peers are hypothetical, not exposed by the verified search; count word/peer pairs, not unique peer spellings or subjective musical usefulness.","summary":summary,"records":results}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline",required=True,type=Path)
    parser.add_argument("--cohort",type=Path,default=ROOT/"docs/generated-reading-cohort-p202.json")
    args=parser.parse_args()
    print(json.dumps(audit(args.baseline,args.cohort),indent=2,ensure_ascii=False))
