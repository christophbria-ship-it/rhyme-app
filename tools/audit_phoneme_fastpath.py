"""Evaluate a bounded phoneme normalization fast path, preserving regex fallback.

No production mutation unless independently accepted after current browser
benchmarks. Real phone-format dictionary samples and exact result comparisons.
"""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
from threading import Thread
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.audit_selective_top_persistence import run as paired_run

TABLE_SOURCE='''const STRIPPED=Object.create(null);
for(const p of [...VOWELS,...Object.keys(FAM)]){
  STRIPPED[p]=p;
  for(const s of ["0","1","2"])STRIPPED[p+s]=p;
}
const strip=p=>typeof p==="string"?(STRIPPED[p]??p.replace(/\\d/g,"")):p.replace(/\\d/g,""),isV=p=>VOWELS.has(strip(p))'''


def candidate_source(text):
    old='const strip=p=>p.replace(/\\d/g,""),isV=p=>VOWELS.has(strip(p))'
    if text.count(old)!=1:
        raise ValueError("Expected one original normalization function")
    return text.replace(old,TABLE_SOURCE,1)


def micro(site,repeats):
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
            result=page.evaluate("""repeats=>{
              const {W,strip:original}=soundData();
              const vowel="AA AE AH AO AW AY EH ER EY IH IY OW OY UH UW".split(" ");
              const consonant="B D G P T K V DH Z ZH F TH S SH HH M N NG L R CH JH W Y".split(" ");
              const STRIPPED=Object.create(null);
              for(const p of [...vowel,...consonant]){
                STRIPPED[p]=p;
                for(const s of ["0","1","2"])STRIPPED[p+s]=p;
              }
              const candidate=p=>typeof p==="string"?(STRIPPED[p]??p.replace(/\\d/g,"")):p.replace(/\\d/g,"");
              const actual=new Set();
              // Every decoded dictionary token and a deterministic sample
              // of real pronunciation arrays for the hot-loop workload.
              const sample=[];
              for(let i=0;i<W.words.length;i++){
                const ps=W.info.get(W.words[i]).prons;
                for(const ph of ps)for(const token of ph){
                  actual.add(token);
                  if(i%83===0)sample.push(token);
                }
              }
              const fallback=["","__proto__","constructor","toString","AH3","AA12","A1B2","123","a0","AH1 AH2","AH٠","?","V2","emoji🎵9"];
              const inputs=new Set([...actual,...Object.keys(STRIPPED),...fallback]);
              for(const token of inputs)if(candidate(token)!==original(token))
                throw Error("Normalization difference: "+token);
              for(const invalid of [null,undefined,1,{},[]]){
                let a,b;
                try{original(invalid);a="returned"}catch(e){a=e.name}
                try{candidate(invalid);b="returned"}catch(e){b=e.name}
                if(a!==b)throw Error("Invalid-input behavior changed");
              }
              const iterations=32;
              function measure(fn){
                let checksum=0;
                const start=performance.now();
                for(let i=0;i<iterations;i++)for(const token of sample){
                  const val=fn(token);checksum=(checksum+val.length+val.charCodeAt(0))>>>0;
                }
                return {ms:Math.round((performance.now()-start)*100)/100,checksum};
              }
              measure(original);measure(candidate);
              const rows=[];
              for(let i=0;i<repeats;i++){
                for(const variant of i%2?["candidate","baseline"]:["baseline","candidate"])
                  rows.push({trial:i+1,variant,...measure(variant==="baseline"?original:candidate)});
              }
              if(new Set(rows.map(r=>r.checksum)).size!==1)throw Error("Checksum mismatch");
              return {dictionary_tokens:[...actual].sort(),table_entries:Object.keys(STRIPPED).length,
                verified_inputs:inputs.size,invalid_inputs:5,sample_tokens:sample.length,calls_per_trial:sample.length*iterations,rows};
            }""",repeats)
            result["browser"]=browser.version
            browser.close()
            return result
    finally:
        server.shutdown()


def cold_pair(site,candidate,repeats):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_):pass
    assert (candidate/"phone/api-shim.js").read_text()==candidate_source((site/"phone/api-shim.js").read_text())
    rows=[]
    with tempfile.TemporaryDirectory(dir=site.parent) as temp:
        root=Path(temp)
        (root/"baseline").symlink_to(site,target_is_directory=True)
        (root/"candidate").symlink_to(candidate,target_is_directory=True)
        server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=temp))
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for trial in range(1,repeats+1):
                    for variant in (("baseline","candidate") if trial%2 else ("candidate","baseline")):
                        with browser.new_context(viewport={"width":360,"height":800},has_touch=True,
                                                 is_mobile=True,device_scale_factor=2) as context:
                            page=context.new_page()
                            cdp=context.new_cdp_session(page)
                            cdp.send("Emulation.setCPUThrottlingRate",{"rate":4})
                            errors=[]
                            page.on("pageerror",lambda error:errors.append(str(error)))
                            page.goto(f"http://127.0.0.1:{server.server_port}/{variant}/phone/",wait_until="commit")
                            page.locator("#q").fill("forget",timeout=120000)
                            expect(page.locator("#q")).to_have_value("forget")
                            input_ms=page.evaluate("performance.now()")
                            page.locator("#go").click(timeout=60000)
                            expect(page.locator("#status strong")).to_have_text("forget",timeout=120000)
                            data=page.evaluate('''async()=>{
                              await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
                              return {frame_ms:performance.now(),rows:document.querySelectorAll('#results .w').length};
                            }''')
                            rows.append({"trial":trial,"variant":variant,"input_ms":round(input_ms,2),
                                         "result_frame_ms":round(data["frame_ms"],2),"rows":data["rows"],"page_errors":errors})
                            print(f"cold {trial} {variant} complete",file=sys.stderr,flush=True)
                version=browser.version
                browser.close()
        finally:
            server.shutdown()
    return {"browser":version,"protocol":"Actual paired cold compact builds, alternating order, 360px 4x CPU proxy, loopback without network throttling; timing to confirmed input and two-frame opportunity after first result.","rows":rows}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site",type=Path,default=ROOT/"site")
    parser.add_argument("--micro",action="store_true")
    parser.add_argument("--cold",action="store_true")
    parser.add_argument("--repeats",type=int,default=3)
    parser.add_argument("--checkpoint",type=Path)
    parser.add_argument("--production-site",type=Path)
    parser.add_argument("--measure-engine",action="store_true")
    args=parser.parse_args()
    if args.micro:
        result=micro(args.site.resolve(),args.repeats)
    elif args.cold:
        if not args.production_site:parser.error("--cold requires --production-site")
        result=cold_pair(args.site.resolve(),args.production_site.resolve(),args.repeats)
    else:
        result=paired_run(args.site.resolve(),args.repeats,args.checkpoint,args.production_site.resolve() if args.production_site else None,candidate_source,"phone/api-shim.js",args.measure_engine)
    print(json.dumps(result,indent=2))
