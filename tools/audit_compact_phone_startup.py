"""Compare the old text-phone build and candidate compact phone build.

Fresh cold, loopback, configurable CPU-throttled mobile browser contexts; no service
worker or network throttling here. Record transfer sizes separately. The
retained heap is measured after explicit Chromium garbage collection.
"""
import argparse
import functools
import gzip
import hashlib
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
import sys

from playwright.sync_api import sync_playwright,expect
from audit_startup_phases import instrument, INIT

CASES=[["forget",{"range":0}],["does",{"range":0}],["row",{"range":0,"pron":"1"}],
       ["orange",{"range":100}],["warmongering",{"focus":"Vowel echoes"}],
       ["pin",{"focus":"Embedded","accent":"PinPen"}],["book",{"focus":"Embedded","accent":"North"}],
       ["never met",{"kind":"Phrases","range":100}],["cat",{"focus":"Opening vowel"}],
       ["night",{"focus":"First syllable"}],["love",{"range":100,"mode":"Related words only"}]]
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*_):pass

def bytes_for(site):
    files=sorted((site/"data").glob("words-*.json"))
    return {"raw":sum(f.stat().st_size for f in files),
            "gzip":sum(len(gzip.compress(f.read_bytes(),mtime=0)) for f in files)}

def run(before,after,cpu_rate=4):
    rows=[]
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        for name,site in (("before",before),("after",after)):
            instrument(site,root/name,True)
        with ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=temp)) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            with sync_playwright() as p:
                b=p.chromium.launch()
                for width in (320,360,412):
                    order=("before","after") if width!=360 else ("after","before")
                    for version in order:
                        with b.new_context(viewport={"width":width,"height":800},has_touch=True,
                                            is_mobile=True,device_scale_factor=2,
                                            service_workers="block") as ctx:
                            page=ctx.new_page()
                            cdp=ctx.new_cdp_session(page)
                            cdp.send("Emulation.setCPUThrottlingRate",{"rate":cpu_rate})
                            cdp.send("Performance.enable")
                            page.add_init_script(INIT)
                            page.goto(f"http://127.0.0.1:{server.server_port}/{version}/",wait_until="commit")
                            page.wait_for_function("!!window.songSheet",timeout=30000)
                            page.locator("#q").fill("forget",timeout=120000)
                            input_at=page.evaluate("performance.now()")
                            page.press("#q","Enter")
                            expect(page.locator("#status strong")).to_have_text("forget",timeout=120000)
                            expect(page.locator("#results .w").first).to_be_visible()
                            frame=page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(performance.now()))))")
                            metrics=page.evaluate("""()=>({marks:Object.fromEntries(performance.getEntriesByType('mark').map(m=>[m.name,m.startTime])),
                                                       longTasks:window.phaseTasks,rows:document.querySelectorAll('#results .rhyme-row').length})""")
                            def heap():
                                return next(m["value"] for m in cdp.send("Performance.getMetrics")["metrics"] if m["name"]=="JSHeapUsedSize")
                            initial_heap=heap()
                            cdp.send("HeapProfiler.collectGarbage")
                            retained_heap=heap()
                            responses=page.evaluate("""async cases=>{
                                const out=[];
                                for(const [q,opt] of cases){
                                    const started=performance.now(),result=await SoundSearch.run(q,opt);
                                    out.push({query:q,ms:performance.now()-started,count:result.rows.length,rows:result.rows.map(r=>[r.word,r.strength,r.type,r.score,r.raw,r.adjustedQuery])});
                                }
                                for(const q of ["forget","orange","does","row","zzqxnight","love"]){
                                    for(const mode of ["","&verified_words=1"]){
                                        const data=await (await fetch("api/rhymes?limit=5000&word="+q+mode)).json();
                                        delete data.elapsed_ms;out.push({query:q+mode,rows:data});
                                    }
                                }
                                return out;
                            }""",CASES)
                            checks=[{"query":r["query"],"count":r.get("count"),
                                     "digest":hashlib.sha256(json.dumps(r["rows"],ensure_ascii=False).encode()).hexdigest()} for r in responses]
                            record={"width":width,"version":version,"input_ms":input_at,"frame_ms":frame,
                                    "used_heap":initial_heap,"retained_heap":retained_heap,"phase_metrics":metrics,"checks":checks,
                                    "query_timings":[{"query":r["query"],"ms":r["ms"]} for r in responses if "ms" in r]}
                            rows.append(record)
                            print(json.dumps({"width":width,"version":version,"input":input_at,"frame":frame,"retained":retained_heap,
                                  "index_ms":metrics["marks"]["index-built"]-metrics["marks"]["shards-decoded"]}),file=sys.stderr,flush=True)
                b.close()
            server.shutdown()
    report={"protocol":f"Cold loopback {cpu_rate}x CPU proxy, three paired widths, no service worker or network throttle; GC-forced JS heap, not handset RAM.", "cpu_rate":cpu_rate,
            "word_shard_bytes":{"before":bytes_for(before),"after":bytes_for(after)},"rows":rows}
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--before",type=Path,required=True)
    p.add_argument("--after",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--cpu",type=float,choices=[1,2,4],default=4)
    args=p.parse_args()
    report=run(args.before,args.after,args.cpu)
    args.output.write_text(json.dumps(report,indent=2)+"\n")
    for width in (320,360,412):
        old,new=(next(r for r in report["rows"] if r["width"]==width and r["version"]==v) for v in ("before","after"))
        assert old["checks"]==new["checks"],(width,old["checks"],new["checks"])
