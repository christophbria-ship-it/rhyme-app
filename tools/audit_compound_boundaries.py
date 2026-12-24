"""Audit all shipped expression suffix boundaries against current dictionary readings."""
import hashlib
import json
from pathlib import Path
from collections import Counter
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from engine import Engine
from build_index import strip,is_v


def audit():
    engine=Engine()
    primary=(ROOT/"site/data/expressions.json").read_bytes()
    preview=(ROOT/"site/phone/data/expressions.json").read_bytes()
    assert primary==preview
    rows=json.loads(primary)
    hist=Counter()
    uncertain=[]
    for phrase,reading in rows.items():
        raw=reading.split();last=phrase.split()[-1]
        prons=engine.info.get(last,{}).get("prons",[])
        matches=[p.split() for p in prons if len(p.split())<len(raw) and
                 [strip(x) for x in p.split()]==[strip(x) for x in raw[-len(p.split()):]]]
        sizes={sum(is_v(x) for x in p) for p in matches}
        if len(sizes)!=1:
            uncertain.append({"phrase":phrase,"last":last,"phones":reading,"sizes":sorted(sizes)})
        else:hist[str(next(iter(sizes)))]+=1
    return {"records":len(rows),"identical_format_sha256":hashlib.sha256(primary).hexdigest(),
            "unique_final_syllable_size":sum(hist.values()),"final_syllable_count_histogram":dict(sorted(hist.items())),
            "uncertain":uncertain,"protocol":"Every shipped expression; compare exact terminal phone sequence ignoring stress to each recorded last-word variant. Different matching syllable lengths or no matching suffix are uncertain; do not infer a strict span from an unsupported split."}

if __name__=="__main__":
    print(json.dumps(audit(),indent=2))
