"""Profile real warm query phases in each current phone/primary format.

Run sequentially without other local benchmarks. Chromium 4x CPU is a
host-relative diagnostic, not a physical phone or display benchmark.
"""
import argparse
from collections import Counter
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import statistics
import sys
from threading import Thread
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.audit_mobile_search_speed import SEARCH_JS,QUERIES,summarize

SETUP="""()=>{
    window.phaseCalls=[];
    window.writeCalls=[];
    const run=SoundSearch.run;
    SoundSearch.run=async function(...args){
        const t=performance.now();
        try{return await run.apply(this,args)}
        finally{phaseCalls.push({query:args[0],ms:performance.now()-t})}
    };
    const write=Storage.prototype.setItem;
    Storage.prototype.setItem=function(...args){
        const t=performance.now();
        try{return write.apply(this,args)}
        finally{writeCalls.push(performance.now()-t)}
    };
}"""


def top_functions(profile):
    nodes={node["id"]:node["callFrame"] for node in profile["nodes"]}
    totals=Counter()
    for node,delta in zip(profile.get("samples",[]),profile.get("timeDeltas",[]),strict=True):
        frame=nodes[node]
        name=frame["functionName"] or "(anonymous)"
        # Strip server/port without retaining any private URLs.
        file=frame.get("url","").rsplit("/",1)[-1]
        if file not in ("sounds.js","songsheet.js","api-shim.js","app.js","meanings.js","device.js"):
            continue
        totals[(file,name,frame.get("lineNumber",-1)+1)]+=delta
    return [{"file":file,"function":name,"line":line,"self_sample_ms":round(us/1000,3)}
            for (file,name,line),us in totals.most_common(25)]


def run(site,repeats):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_): pass
    rows=[]
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(site)))
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            for trial in range(1,repeats+1):
                for scope in ("","phone/"):
                    with browser.new_context(viewport={"width":360,"height":800},device_scale_factor=2,
                                             has_touch=True,is_mobile=True) as context:
                        page=context.new_page()
                        client=context.new_cdp_session(page)
                        client.send("Emulation.setCPUThrottlingRate",{"rate":4})
                        page.goto(f"http://127.0.0.1:{server.server_port}/{scope}?w=hello",timeout=120000)
                        expect(page.locator("#status strong")).to_have_text("hello",timeout=120000)
                        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=120000)
                        context.set_offline(True)
                        page.evaluate(SETUP)
                        client.send("Profiler.enable")
                        client.send("Profiler.setSamplingInterval",{"interval":1000})
                        client.send("Profiler.start")
                        samples=[]
                        for q in QUERIES:
                            page.evaluate("()=>{phaseCalls.length=0;writeCalls.length=0}")
                            row=page.evaluate(SEARCH_JS,q)
                            phases=page.evaluate("()=>({runs:phaseCalls,writes:writeCalls})")
                            matching=[v["ms"] for v in phases["runs"] if v["query"]==q["word"]]
                            row["engine_calls"]=len(matching)
                            row["engine_ms"]=round(sum(matching),2) if matching else None
                            row["storage_ms"]=round(sum(phases["writes"]),3)
                            row["storage_writes"]=len(phases["writes"])
                            row["ui_residual_ms"]=round(row["ms"]-row["engine_ms"],2) if row["engine_ms"] is not None else None
                            samples.append(row)
                        profile=client.send("Profiler.stop")["profile"]
                        client.send("Profiler.disable")
                        typical=[q for q in samples if q["kind"]=="typical" and q["engine_ms"] is not None]
                        rows.append({"trial":trial,"format":scope or "static","samples":samples,
                                     "summary":summarize(samples),
                                     "engine_median_ms":round(statistics.median(q["engine_ms"] for q in typical),2),
                                     "ui_residual_median_ms":round(statistics.median(q["ui_residual_ms"] for q in typical),2),
                                     "storage_median_ms":round(statistics.median(q["storage_ms"] for q in typical),3),
                                     "top_js_self_samples":top_functions(profile),
                                     "sample_count":len(profile.get("samples",[]))})
                        print(f"trial {trial} {scope or 'static'} completed",file=sys.stderr,flush=True)
            version=browser.version
            browser.close()
    finally:
        server.shutdown()
    return {"browser":version,"protocol":"4x CPU, offline after ready dictionary, paired 360px contexts; wrapper records engine wall, synchronous storage-call wall and elapsed-to-result status. UI residual is a timing difference, not a pure rendering measurement. CPU profiling adds overhead; self samples cover visible script JS only.","rows":rows}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site",type=Path,default=ROOT/"site")
    parser.add_argument("--repeats",type=int,choices=(1,2,3),default=3)
    args=parser.parse_args()
    print(json.dumps(run(args.site.resolve(),args.repeats),indent=2))
