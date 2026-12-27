"""Trial dense numeric codebook lookup and stress marker decoding (compact only)."""
import argparse,json
from pathlib import Path
import audit_phoneme_fastpath as production
import audit_compact_phone_startup as phases
def candidate_source(text):
    old='  const confidence=["dict","derived","g2p"];'
    new=old+'''
  // The compact dictionary uses one ASCII code per phone. Precompute the
  // numeric index and stress classification once instead of slicing each
  // decoded phone on every reading.
  const phoneByCode=new Array(128),stressByCode=new Uint8Array(128);
  for(const [code,phone] of Object.entries(man.phones)){
    if(code.length!==1||code.charCodeAt(0)>=128)throw Error("Invalid phone codebook key");
    const id=code.charCodeAt(0),last=phone[phone.length-1];
    phoneByCode[id]=phone;
    stressByCode[id]=last==="1"?1:last==="2"?2:last==="0"?3:0;
  }
'''
    a='''          const phone=ph[i]=man.phones[code[i]];
          switch(phone[phone.length-1]){
            case "1":primary=i;break;
            case "2":secondary=i;break;
            case "0":weak=i;break;'''
    b='''          const id=code.charCodeAt(i);
          ph[i]=phoneByCode[id];
          if(ph[i]===undefined)throw Error("Invalid dictionary phone code");
          switch(stressByCode[id]){
            case 1:primary=i;break;
            case 2:secondary=i;break;
            case 3:weak=i;break;'''
    assert text.count(old)==1 and text.count(a)==1
    return text.replace(old,new,1).replace(a,b,1)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline",type=Path);p.add_argument("--candidate",type=Path)
    p.add_argument("--apply-to-source",type=Path)
    p.add_argument("--cold",action="store_true");p.add_argument("--repeats",type=int,default=3)
    a=p.parse_args()
    if a.apply_to_source:
        file=a.apply_to_source;file.write_text(candidate_source(file.read_text()));raise SystemExit(0)
    if not a.baseline or not a.candidate:p.error("Supply paired built sites or a disposable source")
    before=a.baseline.resolve();after=a.candidate.resolve()
    assert (after/"phone/api-shim.js").read_text()==candidate_source((before/"phone/api-shim.js").read_text())
    if a.cold:
        production.candidate_source=candidate_source
        result=production.cold_pair(before,after,a.repeats)
    else:result=phases.run(before/"phone",after/"phone",4)
    print(json.dumps(result,indent=2))
