"""Compare removing only transient singleton reading wrappers and posting iterators."""
import argparse
import json
from pathlib import Path
import audit_phoneme_fastpath as production
import audit_compact_phone_startup as phases

OLD='''      const encoded=raw.includes("|")?raw.split("|"):[raw];
      const pl=new Array(encoded.length);
      info.set(w,{syl,freq,pos:positions.get(pos),len:w.length,prons:pl,segs:null,conf:confidence[cf||0]});
      for(let reading=0;reading<encoded.length;reading++){
        const code=encoded[reading],ph=pl[reading]=new Array(code.length);'''
NEW='''      // Allocate an alternate-reading container only for actual alternatives.
      const alternatives=raw.includes("|")?raw.split("|"):null,count=alternatives?alternatives.length:1;
      const pl=new Array(count);
      info.set(w,{syl,freq,pos:positions.get(pos),len:w.length,prons:pl,segs:null,conf:confidence[cf||0]});
      for(let reading=0;reading<count;reading++){
        const code=alternatives?alternatives[reading]:raw,ph=pl[reading]=new Array(code.length);'''
OLD_POST='''        for(const ids of endingIndexes(encoded[reading],ph,start,id))append(ids,id);'''
NEW_POST='''        const targets=endingIndexes(code,ph,start,id);
        for(let j=0;j<targets.length;j++)append(targets[j],id);'''
def candidate_source(text):
    if text.count(OLD)!=1 or text.count(OLD_POST)!=1:
        raise ValueError("Expected unique compact reading and posting blocks")
    return text.replace(OLD,NEW,1).replace(OLD_POST,NEW_POST,1)
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline",type=Path)
    parser.add_argument("--candidate",type=Path)
    parser.add_argument("--apply-to-source",type=Path,help="Only a disposable copy of the original source")
    parser.add_argument("--cold",action="store_true")
    parser.add_argument("--repeats",type=int,default=3)
    a=parser.parse_args()
    if a.apply_to_source:
        p=a.apply_to_source; p.write_text(candidate_source(p.read_text())); raise SystemExit(0)
    if not a.baseline or not a.candidate:parser.error("Supply paired builds or an explicit disposable source")
    before=a.baseline.resolve();after=a.candidate.resolve()
    assert (after/"phone/api-shim.js").read_text()==candidate_source((before/"phone/api-shim.js").read_text())
    if a.cold:
        production.candidate_source=candidate_source
        result=production.cold_pair(before,after,a.repeats)
    else:
        result=phases.run(before/"phone",after/"phone",4)
    print(json.dumps(result,indent=2))
