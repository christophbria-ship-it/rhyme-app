"""Measure real offline search UI on fixed synthetic CPU/viewport profiles.

Not a hardware emulation or claim about any specific physical handset.
Measurements include adverse timings and empty/error outcomes. Run without
other local CPU-intensive tests; Chromium CPU rate is relative to this host.
"""
import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import platform
import statistics
import tempfile
import threading

from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
PROFILES=[
    {"id":"desktop-baseline","width":1366,"height":900,"dpr":1,"touch":False,"cpu":1},
    {"id":"midrange-mobile-proxy","width":412,"height":892,"dpr":2,"touch":True,"cpu":2},
    {"id":"budget-mobile-proxy","width":360,"height":800,"dpr":2,"touch":True,"cpu":4},
]
QUERIES=[
    {"word":w,"kind":"typical"} for w in
    ["night","forget","love","heart","time","running","rain","motion","light","break","fields","tickets"]
]+[{"word":w,"kind":"edge"} for w in ["orange","banjo","better yet","fogret"]]


def select_profiles(profile=None):
    if profile is None:
        return list(PROFILES)
    selected=[p for p in PROFILES if p["id"]==profile]
    if not selected:
        raise ValueError("Unknown browser profile")
    return selected


def p95(values):
    if not values:return None
    return round(sorted(values)[math.ceil(.95*len(values))-1],2)


def summarize(samples):
    valid=[x for x in samples if x["state"] in ("done","empty") and x["ms"] is not None]
    typical=[x for x in valid if x["kind"]=="typical" and x["state"]=="done"]
    def stats(rows):
        values=[x["ms"] for x in rows]
        frames=[x["frame_ms"] for x in rows if x["frame_ms"] is not None]
        return {"count":len(values),"median_ms":round(statistics.median(values),2) if values else None,
                "p95_ms":p95(values),"max_ms":round(max(values),2) if values else None,
                "over_100_ms":sum(n>=100 for n in values),
                "frame_proxy_p95_ms":p95(frames)}
    return {"total":len(samples),"completed":len(valid),
            "errors_or_timeouts":[{"word":x["word"],"state":x["state"]} for x in samples if x not in valid],
            "empty":[x["word"] for x in valid if x["state"]=="empty"],
            "typical_nonempty":stats(typical),"all_completed":stats(valid)}


SEARCH_JS="""async ({word,kind})=>{
    const status=document.querySelector("#status"),results=document.querySelector("#results"),
        input=document.querySelector("#q"),form=document.querySelector("#f");
    const start=performance.now();
    let observer,timeout,initial=false;
    const outcome=new Promise(resolve=>{
        const finish=(state)=>{
            clearTimeout(timeout);observer.disconnect();
            const elapsed=performance.now()-start,visibleRows=results.querySelectorAll(".w").length;
            resolve({state,ms:elapsed,visible_rows:visibleRows});
        };
        observer=new MutationObserver(()=>{
            const state=status.dataset.state;
            if(state==="loading")initial=true;
            if(initial&&["done","empty","error","err"].includes(state))finish(state);
        });
        observer.observe(status,{attributes:true,childList:true,subtree:true,characterData:true});
        timeout=setTimeout(()=>finish("timeout"),20000);
        input.value=word;
        input.dispatchEvent(new Event("input",{bubbles:true}));
        form.requestSubmit();
        if(status.dataset.state==="loading")initial=true;
        // The synchronous validation path can finish before the observer.
        if(["done","empty","error","err"].includes(status.dataset.state)&&
            status.querySelector("strong")?.textContent.trim()===word)finish(status.dataset.state);
    });
    const result=await outcome;
    let frame_ms=null;
    if(result.state==="done"||result.state==="empty"){
        frame_ms=await Promise.race([
            new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(performance.now()-start)))),
            new Promise(resolve=>setTimeout(()=>resolve(null),2000))
        ]);
    }
    return {word,kind,...result,ms:Math.round(result.ms*100)/100,
      frame_ms:frame_ms===null?null:Math.round(frame_ms*100)/100};
}"""


def run(site,repeats,profiles=None):
    profiles=select_profiles() if profiles is None else profiles
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_):pass
    results=[]
    with tempfile.TemporaryDirectory() as temp:
        os.symlink(site.resolve(),Path(temp)/"rhyme-app")
        server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=temp))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                version=browser.version
                for trial in range(1,repeats+1):
                    for prof in profiles:
                        for scope in ("","phone/"):
                            with browser.new_context(viewport={"width":prof["width"],"height":prof["height"]},
                                    device_scale_factor=prof["dpr"],has_touch=prof["touch"],is_mobile=prof["touch"]) as context:
                                page=context.new_page()
                                devtools=context.new_cdp_session(page)
                                devtools.send("Emulation.setCPUThrottlingRate",{"rate":prof["cpu"]})
                                page.goto(f"http://127.0.0.1:{server.server_address[1]}/rhyme-app/{scope}?w=hello",timeout=120000)
                                expect(page.locator("#status strong")).to_have_text("hello",timeout=120000)
                                page.wait_for_function("!!navigator.serviceWorker.controller",timeout=120000)
                                context.set_offline(True)
                                # Keep warmup same for every trial; no app history
                                # or personal data is supplied to the benchmark.
                                samples=[]
                                for q in QUERIES:
                                    samples.append(page.evaluate(SEARCH_JS,q))
                                results.append({"trial":trial,"profile":prof["id"],"format":scope or "static",
                                    "samples":samples,"summary":summarize(samples)})
                                print(f"trial {trial} {prof['id']} {scope or 'static'} completed",file=__import__("sys").stderr,flush=True)
                browser.close()
        finally:
            server.shutdown()
    combined=[]
    for prof in profiles:
        for scope in ("static","phone/"):
            samples=[x for r in results if r["profile"]==prof["id"] and r["format"]==scope for x in r["samples"]]
            combined.append({"profile":prof["id"],"format":scope,"summary":summarize(samples)})
    return {"browser":version,"platform":platform.system(),"architecture":platform.machine(),
            "protocol":"Actual submit-to-result-status/DOM while offline after ready dictionary; two animation frames are a paint-opportunity proxy, not hardware display latency. No network throttling or actual device equivalence.",
            "profiles":profiles,"queries":QUERIES,"trials":results,"combined":combined}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site",type=Path,default=ROOT/"site")
    parser.add_argument("--repeats",type=int,default=3)
    parser.add_argument("--profile",choices=[p["id"] for p in PROFILES])
    args=parser.parse_args()
    if not 1<=args.repeats<=3:raise ValueError("Expected 1–3 fresh trials")
    profiles=select_profiles(args.profile)
    print(json.dumps(run(args.site,args.repeats,profiles),indent=2))


if __name__=="__main__":
    main()
