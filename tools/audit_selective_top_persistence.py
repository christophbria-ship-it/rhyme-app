"""Compare a narrowly gated compact query snapshot candidate with the current build.

Experimental temporary copies only. Preserve baseline, exact result responses
and adverse timings. Actual 4x host Chromium, not physical phone performance.
"""
import argparse
import functools
import hashlib
import http.server
import json
import os
from pathlib import Path
import shutil
import statistics
import sys
import tempfile
import threading
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.audit_mobile_search_speed import SEARCH_JS,QUERIES,summarize
from tools.audit_ui_position_persistence import CASES


def candidate_source(text):
    replacements=[
      ('  let pendingPosition = null, lastVisibleY = 0, departurePosition = null;',
       '  let pendingPosition = null, lastVisibleY = 0, departurePosition = null;\n  let scrollRevision = 0, pendingTopCommit = null;'),
      ('''  addEventListener("scroll", () => {
    if (departurePosition === null && !document.hidden && document.body.dataset.tab === "rhymes" &&
        status.dataset.state === "done") lastVisibleY = scrollY;
  }, { passive: true });''',
       '''  addEventListener("scroll", () => {
    scrollRevision++;
    if (departurePosition === null && !document.hidden && document.body.dataset.tab === "rhymes" &&
        status.dataset.state === "done") {
      lastVisibleY = scrollY;
      if (pendingTopCommit && pendingTopCommit.visit === visit &&
          !pendingTopCommit.signal.aborted && lastVisibleY !== 0) {
        pendingTopCommit = null;
        resultScroll = lastVisibleY;
        persist(false, false);
      }
    }
  }, { passive: true });'''),
      ('  function snapshot(leaving = false) {\n    if (document.body.dataset.tab === "rhymes" && status.dataset.state === "done")',
       '  function snapshot(leaving = false, capture = true) {\n    if (capture && document.body.dataset.tab === "rhymes" && status.dataset.state === "done")'),
      ('  function persist(leaving = false) {\n    save(key, {\n      ...snapshot(leaving === true),',
       '  function persist(leaving = false, capture = true) {\n    save(key, {\n      ...snapshot(leaving === true, capture),'),
      ('''    if (word !== prior || directTabChange) rememberVisit();
    cancelPosition();''',
       '''    if (word !== prior || directTabChange) rememberVisit();
    const topNewQuery = word !== prior && !directTabChange && !restoring &&
      status.dataset.state === "done" && document.body.dataset.tab === "rhymes" &&
      pendingPosition === null && departurePosition === null && resultScroll === 0;
    const queryScrollRevision = scrollRevision;
    pendingTopCommit = null;
    cancelPosition();'''),
      ('''      if (!restoring) {
        if (changed) resultScroll = 0;
        persist();
      }''',
       '''      if (!restoring) {
        if (changed) resultScroll = 0;
        if (topNewQuery && queryScrollRevision === scrollRevision &&
            !document.hidden && document.body.dataset.tab === "rhymes") {
          // A fresh query submitted at the top without intervening movement
          // already has a known position. Avoid a forced post-insertion
          // layout. Actual scrolling, restore, filter and departure continue
          // to record their position normally.
          pendingTopCommit = {visit, signal};
          persist(false, false);
        } else persist();
      }'''),
    ]
    for old,new in replacements:
        if text.count(old)!=1:
            raise ValueError("Patch anchor not unique: "+old[:80])
        text=text.replace(old,new,1)
    return text


def run(site,repeats,checkpoint=None,production_site=None,patch_source=candidate_source,target_asset="phone/songsheet.js",measure_engine=False):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self,*_): pass
    outputs=[]
    with tempfile.TemporaryDirectory(dir=site.parent) as temp:
        root=Path(temp)
        os.symlink(site.resolve(),root/"baseline")
        candidate=root/"candidate"
        if production_site:
            expected=patch_source((site/target_asset).read_text())
            assert (production_site/target_asset).read_text()==expected
            os.symlink(production_site.resolve(),candidate)
        else:
            shutil.copytree(site,candidate,copy_function=os.link)
            path=candidate/target_asset
            text=patch_source(path.read_text())
            path.unlink()
            path.write_text(text)
        server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=temp))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for trial in range(1,repeats+1):
                    variants=("baseline","candidate") if trial%2 else ("candidate","baseline")
                    for variant in variants:
                        with browser.new_context(viewport={"width":360,"height":800},device_scale_factor=2,has_touch=True,is_mobile=True,service_workers="allow" if production_site else "block") as context:
                            page=context.new_page()
                            client=context.new_cdp_session(page)
                            client.send("Emulation.setCPUThrottlingRate",{"rate":4})
                            page.goto(f"http://127.0.0.1:{server.server_port}/{variant}/phone/?w=hello",timeout=120000)
                            expect(page.locator("#status strong")).to_have_text("hello",timeout=120000)
                            if production_site:
                                page.wait_for_function("!!navigator.serviceWorker.controller",timeout=120000)
                                context.set_offline(True)
                            if measure_engine:
                                page.evaluate("""()=>{
                                  const original=SoundSearch.run;
                                  window.pairedEngineCalls=[];
                                  SoundSearch.run=async function(...args){
                                    const start=performance.now();
                                    try{return await original.apply(this,args)}
                                    finally{pairedEngineCalls.push({q:args[0],ms:performance.now()-start})}
                                  };
                                }""")
                                samples=[]
                                for q in QUERIES:
                                    page.evaluate("()=>{pairedEngineCalls.length=0;}")
                                    row=page.evaluate(SEARCH_JS,q)
                                    times=page.evaluate("q=>pairedEngineCalls.filter(x=>x.q===q).map(x=>x.ms)",q["word"])
                                    row["engine_ms"]=round(sum(times),2) if times else None
                                    row["ui_residual_ms"]=round(row["ms"]-row["engine_ms"],2) if times else None
                                    samples.append(row)
                            else:
                                samples=[page.evaluate(SEARCH_JS,q) for q in QUERIES]
                            # Exact results are independent of CPU emulation.
                            # Use unthrottled correctness sweeps after timing to
                            # avoid spending the test window on slow edge cases.
                            client.send("Emulation.setCPUThrottlingRate",{"rate":1})
                            exact=page.evaluate("""async cases=>{
                                const out=[];
                                for(const [word,o] of cases){
                                    const r=await SoundSearch.run(word,{range:24,sort:"score",mode:"Rhymes only",...o});
                                    out.push(r.rows.map(x=>[x.word,x.strength,x.score,x.raw,x.adjustedQuery,x.type]));
                                }
                                return out;
                            }""",CASES)
                            digests=[{"case":case,"count":len(rows),"sha256":hashlib.sha256(json.dumps(rows,ensure_ascii=False).encode()).hexdigest()} for case,rows in zip(CASES,exact,strict=True)]
                            entry={"trial":trial,"variant":variant,"samples":samples,"summary":summarize(samples),"response_digests":digests}
                            outputs.append(entry)
                            if checkpoint:
                                checkpoint.write_text(json.dumps(outputs,indent=2))
                            print(f"trial {trial} {variant} completed",file=sys.stderr,flush=True)
                version=browser.version;browser.close()
        finally:
            server.shutdown();thread.join()
    for trial in range(1,repeats+1):
        pair=[r for r in outputs if r["trial"]==trial]
        assert len(pair)==2 and pair[0]["response_digests"]==pair[1]["response_digests"]
    mode="actual offline UI after controller/dictionary ready" if production_site else "loopback UI, service workers blocked for temporary mutation"
    return {"browser":version,"protocol":f"Paired current compact format, alternating order, 4x host CPU, 360px {mode}; same path for both. Exact API response digests run later at normal CPU. Two animation frames are a paint opportunity, not native display latency.","rows":outputs}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site",type=Path,default=ROOT/"site")
    parser.add_argument("--repeats",type=int,choices=(1,2,3),default=3)
    parser.add_argument("--checkpoint",type=Path)
    parser.add_argument("--production-site",type=Path)
    args=parser.parse_args()
    print(json.dumps(run(args.site.resolve(),args.repeats,args.checkpoint,args.production_site.resolve() if args.production_site else None),indent=2))
