"""Reconstruct two possible P56 samples and preserve every competing correction."""
import argparse
import functools
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
AUDIT="""async firstSingletonOnly=>{
  const {W,verifiedResultWord}=soundData(),stride=7919;
  const eligible=w=>/^[a-z]{6,14}$/.test(w)&&/(.)\\1/.test(w)&&verifiedResultWord(w);
  function make(w){
    const i=w.search(/(.)\\1/);
    const single=w.slice(0,i)+w.slice(i+1);
    for(let j=0;j<single.length;j++){
      const c=single[j];
      if(c===w[i]||c===single[j-1]||c===single[j+1])continue;
      const miss=single.slice(0,j)+c+single.slice(j);
      const available=!W.info.has(miss)&&!W.lex.aliases.has(miss);
      if(available||firstSingletonOnly)return available?miss:undefined;
    }
  }
  const cohorts=[];
  for(const [name,words] of [["stride-filtered",W.words.filter(eligible)],["stride-full",W.words]]){
    const seen=new Set(),rows=[];
    for(let step=0;step<words.length&&rows.length<500;step++){
      const source=words[(step*stride)%words.length];
      if(seen.has(source)||!eligible(source))continue;
      seen.add(source);
      const typo=make(source);if(!typo)continue;
      const start=performance.now();
      const r=await SoundSearch.run(typo,{kind:"Words",range:0});
      const ms=performance.now()-start;
      const choices=r.spelling||[];
      const rank=choices.indexOf(source)+1;
      let contextual=null;
      if(rank!==1){
        const ctx=await SoundSearch.run(source+" "+typo,{kind:"Words",range:0});
        contextual={rank:(ctx.spelling||[]).indexOf(source)+1,choices:ctx.spelling||[]};
      }
      rows.push({source,typo,rank,choices,contextual,ms:Math.round(ms*100)/100});
    }
    cohorts.push({name,rows});
  }
  const long=[];
  for(const count of [100,500]){
    const distinct=Array.from({length:count},(_,i)=>"zzqx"+String.fromCharCode(97+Math.floor(i/676))+"v"+
      String.fromCharCode(97+Math.floor(i/26)%26)+"k"+String.fromCharCode(97+i%26)+"qxzz");
    const text="fogret "+distinct.join(" ");
    let ticks=0;const timer=setInterval(()=>ticks++,0),start=performance.now();
    try{
      const r=await SoundSearch.run(text,{kind:"Words",range:0});
      long.push({count,ticks,elapsed_ms:Math.round((performance.now()-start)*100)/100,
        distinct:new Set(distinct).size,correction:r.correction,first:r.spelling?.[0],missing:r.missing?.length,
        source_length:text.length,correction_matches_source:text.slice(r.correction?.start,r.correction?.start+r.correction?.word.length)===r.correction?.word});
    }finally{clearInterval(timer)}
  }
  return {cohorts,long};
}"""

def run(site,scopes,historical_targets=None,first_singleton_only=False):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_):pass
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        os.symlink(site.resolve(),Path(tmp)/"rhyme-app")
        http=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=tmp))
        threading.Thread(target=http.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for scope in scopes:
                    with browser.new_context(viewport={"width":360,"height":780},has_touch=True) as ctx:
                        page=ctx.new_page();devtools=ctx.new_cdp_session(page)
                        devtools.send("Emulation.setCPUThrottlingRate",{"rate":4})
                        page.goto(f"http://127.0.0.1:{http.server_address[1]}/rhyme-app/{scope}?w=forget")
                        expect(page.locator("#status strong")).to_have_text("forget",timeout=120000)
                        page.wait_for_function("!!navigator.serviceWorker.controller")
                        ctx.set_offline(True)
                        result={"format":scope or "primary",**page.evaluate(AUDIT,first_singleton_only)}
                        if historical_targets:
                            result["historical_targets"]=page.evaluate("""async targets=>{
                              const rows=[];
                              for(const {source,typo,historical_rank} of targets){
                                const plain=(await SoundSearch.run(typo,{kind:"Words",range:0})).spelling||[];
                                const contextual=(await SoundSearch.run(source+" "+typo,{kind:"Words",range:0})).spelling||[];
                                rows.push({source,typo,historical_rank,rank:plain.indexOf(source)+1,choices:plain,contextual_rank:contextual.indexOf(source)+1,contextual});
                              }
                              return rows;
                            }""",historical_targets)
                        results.append(result)
                        print(scope or "primary","completed",file=__import__("sys").stderr,flush=True)
                version=browser.version;browser.close()
        finally:http.shutdown()
    return {"browser":version,"protocol":"Two possible reconstructions at stride 7919 using current vocabulary, not the unrecovered historical P56 55. Current paired format runs at 4x CPU, offline, direct analyzer, all ranks and candidates preserved; 100/500 distinct unknown paste probes with actual timer ticks.","results":results}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--site",type=Path,default=ROOT/"site")
    p.add_argument("--primary-only",action="store_true")
    p.add_argument("--first-singleton-only",action="store_true")
    p.add_argument("--historical-targets",type=Path)
    args=p.parse_args()
    targets=None
    if args.historical_targets:
        data=json.loads(args.historical_targets.read_text())
        unique={}
        for cohort in data["results"][0]["cohorts"]:
            for row in cohort["rows"]:
                if row["rank"]!=1:
                    unique[(row["source"],row["typo"]) ]={"source":row["source"],"typo":row["typo"],"historical_rank":row["rank"]}
        targets=list(unique.values())
    print(json.dumps(run(args.site,[""] if args.primary_only else ["","phone/"],targets,args.first_singleton_only),ensure_ascii=False))
