"""Exact compact rhyme-key single-pass allocation experiment."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
import sys
from threading import Thread
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.audit_selective_top_persistence import run as paired_run

OLD='''function keys(ph){const raw=tail(ph),t=raw.map(strip),stressed=raw.some(p=>/[12]$/.test(p));
  return{perfect:t.join(" "),family:t.map(p=>VOWELS.has(p)?p:(FAM[p]||p)).join(" "),
    asson:(stressed?"":"u:")+t.filter(p=>VOWELS.has(p)).join(" "),conson:t.map(p=>VOWELS.has(p)?"*":p).join(" ")}}'''
NEW='''function keys(ph){
  const raw=tail(ph);
  let perfect="",family="",asson="",conson="",stressed=false;
  for(let i=0;i<raw.length;i++){
    const gap=i?" ":"";
    if(!(i in raw)){perfect+=gap;family+=gap;conson+=gap;continue}
    const token=raw[i],p=strip(token),vowel=VOWELS.has(p);
    if(!stressed&&/[12]$/.test(token))stressed=true;
    perfect+=gap+p;
    family+=gap+(vowel?p:(FAM[p]||p));
    conson+=gap+(vowel?"*":p);
    if(vowel)asson+=(asson?" ":"")+p;
  }
  return{perfect,family,asson:(stressed?"":"u:")+asson,conson}
}'''


def candidate_source(text):
    if text.count(OLD)!=1:raise ValueError("Expected unique key block")
    return text.replace(OLD,NEW,1)


def micro(site,repeats):
    source=(site/"phone/api-shim.js").read_text()
    candidate_source(source)
    constants=source[source.index("const VOWELS"):source.index("const STRIPPED")]
    js='''repeats=>{
      const {W,keys:original,tail,strip}=soundData();
      '''+constants+NEW+'''
      const candidate=keys,sample=[];
      let actual=0,synthetic=0;
      function check(ph){
        const e=original(ph),g=candidate(ph);
        if(JSON.stringify(e)!==JSON.stringify(g))throw Error(JSON.stringify({ph,e,g}));
      }
      for(let i=0;i<W.words.length;i++)for(const ph of W.info.get(W.words[i]).prons){
        check(ph);actual++;
        if(i%67===0)sample.push(ph);
      }
      const extra=[[],["R"],["AA0"],["AA1"],["AA2"],["AA1","N","EH2","T"],["AA2","N","EH1","T"],["AA0","N","EH0"],["K","AA","T"],[""],["A1B2","N","AH3"],["AA1","R T"],["AH1",,"T"],["AH0",,"T"],[,],["AH2","N",""],
        ["__proto__"],["constructor"],["AH٠","R"],["AH12","N"]];
      for(const ph of extra){check(ph);sample.push(ph);synthetic++}
      const iterations=60;
      function measure(fn){
        let checksum=0;
        const now=performance.now();
        for(let i=0;i<iterations;i++)for(const ph of sample){
          const k=fn(ph);checksum+=k.perfect.length+k.family.length+k.asson.length+k.conson.length;
        }
        return {ms:Math.round((performance.now()-now)*100)/100,checksum};
      }
      measure(original);measure(candidate);
      const rows=[];
      for(let i=0;i<repeats;i++)for(const variant of i%2?["candidate","baseline"]:["baseline","candidate"])
        rows.push({trial:i+1,variant,...measure(variant==="baseline"?original:candidate)});
      if(new Set(rows.map(r=>r.checksum)).size!==1)throw Error("Unequal key sums");
      return {actual,synthetic,sampled:sample.length,calls_per_trial:sample.length*iterations,rows};
    }'''
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(site)))
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            page=browser.new_page(viewport={"width":360,"height":800},has_touch=True)
            cdp=page.context.new_cdp_session(page)
            cdp.send("Emulation.setCPUThrottlingRate",{"rate":4})
            page.goto(f"http://127.0.0.1:{server.server_port}/phone/?w=hello")
            expect(page.locator("#status strong")).to_have_text("hello",timeout=120000)
            result=page.evaluate(js,repeats);result["browser"]=browser.version
            browser.close()
            return result
    finally:server.shutdown()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--site",type=Path,default=ROOT/"site")
    p.add_argument("--micro",action="store_true")
    p.add_argument("--repeats",type=int,default=3)
    p.add_argument("--checkpoint",type=Path)
    p.add_argument("--production-site",type=Path)
    p.add_argument("--measure-engine",action="store_true")
    args=p.parse_args()
    result=micro(args.site.resolve(),args.repeats) if args.micro else paired_run(
        args.site.resolve(),args.repeats,args.checkpoint,
        args.production_site.resolve() if args.production_site else None,
        candidate_source,"phone/api-shim.js",args.measure_engine)
    print(json.dumps(result,indent=2))
