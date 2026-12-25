"""Compare bounded coda-scoring allocation reduction; exact result parity required."""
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

OLD='''  const changes=a.map((x,i)=>x.join(" ")===b[i].join(" ")?-1:i).filter(i=>i>=0);
  if(changes.length!==1)return 0;
  const i=changes[0],x=a[i],y=b[i];
  if(x.length===y.length){
    const edits=x.flatMap((p,j)=>p===y[j]?[]:[[p,y[j]]]);
    if(edits.length===1){
      const [p,q]=edits[0];'''
NEW='''  let i=-1;
  for(let j=0;j<a.length;j++){
    const left=a[j],right=b[j];
    let equal=left.length===right.length;
    if(equal)for(let k=0;k<left.length;k++)if(left[k]!==right[k]){equal=false;break}
    // Keep the original join-equivalence fallback for noncanonical inputs.
    if(equal||left.join(" ")===right.join(" "))continue;
    if(i>=0)return 0;
    i=j;
  }
  if(i<0)return 0;
  const x=a[i],y=b[i];
  if(x.length===y.length){
    let edit=-1,multiple=false;
    for(let j=0;j<x.length;j++)if(j in x&&x[j]!==y[j]){
      if(edit>=0){multiple=true;break}
      edit=j;
    }
    if(edit>=0&&!multiple){
      const p=x[edit],q=y[edit];'''

def candidate_source(text):
    if text.count(OLD)!=1:raise ValueError("Expected unique coda allocation block")
    return text.replace(OLD,NEW,1)


def micro(site,repeats):
    source=(site/"phone/api-shim.js").read_text()
    candidate=candidate_source(source)
    code=candidate[candidate.index("function verifiedInnerChange("):candidate.index("function consSim(")]
    # Actual pairs from each selected pronunciation and relevant assonance bucket,
    # plus independent synthetic pairs covering substitutions, omissions and clusters.
    js='''repeats=>{
      const {W,keys,segments,closeCodaScore:original}=soundData();
      '''+code+'''
      const candidate=closeCodaScore, pairs=[];
      const queries=["forget","time","night","love","heart","fire","orange","nation","pain","blue","wolf","silver","world","song","run","strength","rhythm","give","believe","machine","understand","unbelievable","separation","beautiful","through","one","done","right","pride","breath","shadows","existence"];
      for(const w of queries)for(const ph of W.info.get(w)?.prons||[]){
        const a=segments(ph),k=keys(ph).asson;
        for(const {sig} of (W.assonsig.get(k)||new Map()).values())pairs.push([a,sig]);
      }
      const realCount=pairs.length;
      const codas=[[],["R"],["L"],["T"],["D"],["S"],["TH"],["M"],["N"],["NG"],["N","D"],["M","B"],["NG","G"],["R","T"],["R","S"],["T","S"],["L","D"],["SH"],["CH"],["S","T","R"],["T","R"],["DH"],["Z"]];
      for(const a of codas)for(const b of codas){
        pairs.push([[a],[b]],[[a,["L"]],[b,["L"]]],[[["L"],a],[["R"],b]],[[a,[]],[[],b]]);
      }
      const counts={};
      for(const [a,b] of pairs){
        const expected=original(a,b),actual=candidate(a,b);
        if(expected!==actual)throw Error("Coda score difference "+JSON.stringify({a,b,expected,actual}));
        counts[actual]=(counts[actual]||0)+1;
      }
      const iterations=40;
      function measure(fn){
        let checksum=0;
        const now=performance.now();
        for(let i=0;i<iterations;i++)for(const [a,b] of pairs)checksum+=fn(a,b);
        return {ms:Math.round((performance.now()-now)*100)/100,checksum};
      }
      measure(original);measure(candidate);
      const rows=[];
      for(let i=0;i<repeats;i++)for(const variant of i%2?["candidate","baseline"]:["baseline","candidate"])
        rows.push({trial:i+1,variant,...measure(variant==="baseline"?original:candidate)});
      if(new Set(rows.map(r=>r.checksum)).size!==1)throw Error("Unequal score sums");
      return {queries,real_pairs:realCount,synthetic_pairs:pairs.length-realCount,score_counts:counts,calls_per_trial:pairs.length*iterations,rows};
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
