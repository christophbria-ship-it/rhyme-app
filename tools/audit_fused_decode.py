"""Test fused compact pronunciation decoding/index scan without caches or extra data."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import audit_phoneme_fastpath as production
import audit_compact_phone_startup as phases

OLD_DECODE='''  function decode(reading){
    const ph=new Array(reading.length);
    for(let i=0;i<ph.length;i++)ph[i]=man.phones[reading[i]];
    return ph;
  }
'''
OLD_SCAN='''      const pl=encoded.map(decode);
      info.set(w,{syl,freq,pos:positions.get(pos),len:w.length,prons:pl,segs:null,conf:confidence[cf||0]});
      for(let reading=0;reading<pl.length;reading++){
        const ph=pl[reading];
        let primary=-1,secondary=-1,weak=-1,previous=-1,lastVowel=-1;
        for(let i=0;i<ph.length;i++){
          const phone=ph[i];'''
NEW_SCAN='''      const pl=new Array(encoded.length);
      info.set(w,{syl,freq,pos:positions.get(pos),len:w.length,prons:pl,segs:null,conf:confidence[cf||0]});
      for(let reading=0;reading<encoded.length;reading++){
        const code=encoded[reading],ph=pl[reading]=new Array(code.length);
        let primary=-1,secondary=-1,weak=-1,previous=-1,lastVowel=-1;
        // Decode and locate the same stress/vowel boundaries in a single pass.
        // No new cache or shared mutable pronunciation arrays.
        for(let i=0;i<code.length;i++){
          const phone=ph[i]=man.phones[code[i]];'''

def candidate_source(text):
    if text.count(OLD_DECODE)!=1 or text.count(OLD_SCAN)!=1:raise ValueError("Expected unique compact decoder blocks")
    return text.replace(OLD_DECODE,"",1).replace(OLD_SCAN,NEW_SCAN,1)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--cold",action="store_true")
    p.add_argument("--repeats",type=int,default=3)
    args=p.parse_args()
    before=args.baseline.resolve();after=args.candidate.resolve()
    assert (after/"phone/api-shim.js").read_text()==candidate_source((before/"phone/api-shim.js").read_text())
    if args.cold:
        production.candidate_source=candidate_source
        result=production.cold_pair(before,after,args.repeats)
    else:result=phases.run(before/"phone",after/"phone",4)
    print(json.dumps(result,indent=2))
