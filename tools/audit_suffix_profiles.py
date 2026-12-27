"""Host-relative mobile cold-load, suffix miss and retained-heap comparison."""
import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import statistics
import tempfile
import threading
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
WIDTHS=[320,360,412]
# Fixed unknown-like strings cover distinct ASCII and accented endings,
# edits to the same ending and a very long uninterrupted pad token.
PROBES=["x"*9999,"zzqx","blorfify","fogret","zthump","zquation","plonzight",
        "vrankle","schmoodle","zgroove","frannish","zzacker","crunzeld",
        "zzotion","blookify","blookifys","niftle","trummage","zzécole",
        "zzçade","zzïve","zzång","zzöme","zzüber","zzñon","zzœur","zzàte",
        "zzxq","zqxx","zzlume","zzplume","zzluma"]
SAMPLE_JS="""async probes=>{
  const {W}=soundData(),out=[];
  for(const word of probes){
    const start=performance.now();
    const response=await fetch("api/analyze",{method:"POST",body:JSON.stringify({text:word})});
    const result=await response.json(),elapsed=performance.now()-start;
    const suffixes={};
    for(let n=2;n<=Math.min(6,word.length);n++){
      const key=word.slice(-n);suffixes[key]=W.suffix.get(key)??null;
    }
    out.push({token:word.length>60?"<9999 x characters>":word,ms:Math.round(elapsed*100)/100,
      status:response.status,known:result.lines?.[0]?.words?.[0]?.known??null,suffixes});
  }
  return out;
}"""


def distribution(values):
    values=sorted(values)
    return {"count":len(values),"median_ms":round(statistics.median(values),2) if values else None,
            "p95_ms":round(values[math.ceil(.95*len(values))-1],2) if values else None,
            "max_ms":max(values) if values else None}


def measure(site):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_):pass
    rows=[]
    with tempfile.TemporaryDirectory() as temp:
        os.symlink(site.resolve(),Path(temp)/"rhyme-app")
        http=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=temp))
        threading.Thread(target=http.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for width in WIDTHS:
                    for scope in ("","phone/"):
                        with browser.new_context(viewport={"width":width,"height":800},device_scale_factor=2,
                                is_mobile=True,has_touch=True) as ctx:
                            page=ctx.new_page();cdp=ctx.new_cdp_session(page)
                            cdp.send("Emulation.setCPUThrottlingRate",{"rate":4})
                            page.goto(f"http://127.0.0.1:{http.server_address[1]}/rhyme-app/{scope}?w=hello",wait_until="domcontentloaded",timeout=120000)
                            page.wait_for_function("!!window.RHYME_READY",timeout=120000)
                            ready=page.evaluate("async()=>{await window.RHYME_READY;return Math.round(performance.now())}")
                            expect(page.locator("#status strong")).to_have_text("hello",timeout=120000)
                            page.wait_for_function("!!navigator.serviceWorker.controller",timeout=120000)
                            ctx.set_offline(True)
                            cdp.send("HeapProfiler.collectGarbage")
                            heap0=cdp.send("Runtime.getHeapUsage")["usedSize"]
                            samples=page.evaluate(SAMPLE_JS,PROBES)
                            cdp.send("HeapProfiler.collectGarbage")
                            heap1=cdp.send("Runtime.getHeapUsage")["usedSize"]
                            rows.append({"width":width,"format":scope or "static","ready_ms":ready,
                                "heap_before_bytes":heap0,"heap_after_bytes":heap1,"samples":samples,
                                "first_unknown_ms":samples[0]["ms"],"later":distribution([s["ms"] for s in samples[1:]])})
                            print(f"{width} {scope or 'static'} completed",file=__import__("sys").stderr,flush=True)
                version=browser.version;browser.close()
        finally:http.shutdown()
    return {"browser":version,"protocol":"Fresh loopback load, CPU 4x, no network throttling; ready observation at promise resolution, forced-GC retained JS heap, offline single-token analyzer probes. Not native typing or a physical handset test.","widths":WIDTHS,"rows":rows}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--site",type=Path,default=ROOT/"site")
    args=p.parse_args()
    print(json.dumps(measure(args.site),indent=2))
