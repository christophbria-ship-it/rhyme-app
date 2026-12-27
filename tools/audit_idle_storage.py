"""Sequential Chromium CPU/task/network proxies, never physical battery data.

Fresh contexts use synthetic lyric drafts. The visibility handler is invoked
with a synthetic hidden property/event; desktop headless tab activation does
not provide genuine Android backgrounding or OS timer suspension.
"""
import argparse
from contextlib import ExitStack
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import time
from playwright.sync_api import expect, sync_playwright

ROOT=Path(__file__).resolve().parents[1]
PROBE="""(()=>{
  window.idleProbe={reads:0,writes:0,scheduled:0,fired:0,canceled:0};
  for(const [method,field] of [["getItem","reads"],["setItem","writes"]]){
    const original=Storage.prototype[method];
    Storage.prototype[method]=function(key,...args){
      if(String(key).endsWith("rhymer-snapshots-v1"))idleProbe[field]++;
      return original.call(this,key,...args);
    };
  }
  const set=window.setTimeout.bind(window),clear=window.clearTimeout.bind(window),active=new Set();
  window.setTimeout=(fn,delay,...args)=>{
    if(delay!==12000)return set(fn,delay,...args);
    idleProbe.scheduled++;let id;
    id=set(()=>{active.delete(id);idleProbe.fired++;fn(...args)},delay);
    active.add(id);return id;
  };
  window.clearTimeout=id=>{if(active.delete(id))idleProbe.canceled++;clear(id);};
})()"""
DRAFT="\n".join("I see the light" if i%2 else "I remember the night" for i in range(100))

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*_):pass


def measure(browser,url,scope,trial,version):
    row={"scope":scope or "primary","trial":trial,"version":version,"phases":[],"errors":[]}
    with browser.new_context(viewport={"width":360,"height":780},has_touch=True) as ctx:
        page=ctx.new_page()
        page.add_init_script(PROBE)
        page.on("pageerror",lambda error:row["errors"].append(str(error)))
        requests=[]
        page.on("request",lambda req:requests.append({"url":req.url,"kind":req.resource_type}))
        cdp=ctx.new_cdp_session(page)
        cdp.send("Performance.enable")
        def mark():
            metrics={m["name"]:m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
            return {"clock":time.monotonic(),"metrics":metrics,"storage":page.evaluate("idleProbe"),"requests":len(requests)}
        def interval(label,start,end):
            selected=("TaskDuration","ScriptDuration","LayoutDuration","RecalcStyleDuration",
                      "LayoutCount","RecalcStyleCount","JSHeapUsedSize")
            row["phases"].append({"label":label,"wall_seconds":end["clock"]-start["clock"],
                "metrics":{k:end["metrics"][k]-start["metrics"][k] for k in selected},
                "storage":{k:end["storage"][k]-start["storage"][k] for k in start["storage"]},
                "requests":requests[start["requests"]:end["requests"]]})
        page.goto(url+scope+"?w=night")
        expect(page.locator("#status strong")).to_have_text("night",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        start=mark()
        page.wait_for_timeout(5000)
        interval("idle_after_ready",start,mark())
        page.tap("#t-pad")
        page.fill("#pad",DRAFT)
        expect(page.locator("#padLines li")).to_have_count(100,timeout=30000)
        start=mark()
        page.evaluate("""Object.defineProperty(document,"hidden",{configurable:true,value:true});
                         document.dispatchEvent(new Event("visibilitychange"));""")
        immediate=mark()
        interval("synthetic_hide_save",start,immediate)
        page.wait_for_timeout(13500)
        final=mark()
        interval("after_save_idle",immediate,final)
        key=("phone-" if scope else "")+"rhymer-snapshots-v1"
        saved=page.evaluate("k=>JSON.parse(localStorage.getItem(k))",key)
        assert saved[0]["text"]==DRAFT
        assert page.locator("#pad").input_value()==DRAFT
        row["saved_count"]=len(saved)
        row["draft_sha256"]=hashlib.sha256(saved[0]["text"].encode()).hexdigest()
        if row["errors"]:raise RuntimeError(row["errors"])
    return row


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline",type=Path,required=True)
    parser.add_argument("--site",type=Path,default=ROOT/"site")
    parser.add_argument("--repeats",type=int,default=3)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    rows=[]
    with ExitStack() as stack:
        servers={}
        for label,path in (("baseline",args.baseline),("candidate",args.site)):
            srv=stack.enter_context(ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(path))))
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            stack.callback(srv.shutdown)
            servers[label]=f"http://127.0.0.1:{srv.server_port}/"
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            for trial in range(1,args.repeats+1):
                for scope in ("","phone/"):
                    order=["baseline","candidate"]
                    if (trial+bool(scope))%2:order.reverse()
                    for version in order:
                        row=measure(browser,servers[version],scope,trial,version)
                        rows.append(row)
                        print(trial,scope or "primary",version,row["phases"][-1]["storage"],flush=True)
                        args.output.write_text(json.dumps({"browser":browser.version,"rows":rows},indent=2)+"\n")
            browser.close()


if __name__=="__main__":main()
