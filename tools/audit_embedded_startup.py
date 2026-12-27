"""Paired embedded-index experiment, single-vowel rendered search and contention."""
import argparse
import functools
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
from playwright.sync_api import sync_playwright,expect
from audit_mobile_search_speed import SEARCH_JS
ROOT=Path(__file__).resolve().parents[1]
EAGER='''          if(cf!==2){
            let next=idx.embedded.get(phone);
            if(!next)idx.embedded.set(phone,next=new Map());
            add(next,ph[i+1],id);
          }'''
LAZY='''let lazyEmbedded=null;
  Object.defineProperty(idx,"embedded",{get(){
    if(lazyEmbedded)return lazyEmbedded;
    lazyEmbedded=new Map();
    words.forEach((word,id)=>{
      const entry=info.get(word);
      if(entry.conf==="g2p")return;
      for(const ph of entry.prons)ph.forEach((phone,i)=>{
        if(!isV(phone))return;
        let next=lazyEmbedded.get(phone);
        if(!next)lazyEmbedded.set(phone,next=new Map());
        add(next,ph[i+1],id);
      });
    });
    return lazyEmbedded;
  }});'''
DIRECT='''async ()=>{
  const start=performance.now();
  const {rows}=await SoundSearch.run("pin",{focus:"Embedded",accent:"PinPen",kind:"Words"});
  const ms=performance.now()-start;
  const bytes=new TextEncoder().encode(JSON.stringify(rows.map(r=>[r.word,r.raw,r.type,r.score,r.strength])));
  const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))).map(v=>v.toString(16).padStart(2,"0")).join("");
  return {ms,count:rows.length,digest};
}'''
WORKER='''()=>{
  const source='setInterval(()=>{const stop=performance.now()+18;while(performance.now()<stop){};},36)';
  const url=URL.createObjectURL(new Blob([source],{type:"text/javascript"}));
  window.embeddedBenchWorker=new Worker(url);
  URL.revokeObjectURL(url);
}'''
def prepare(site,dest):
    dest.mkdir()
    for f in site.iterdir():
        if f.name!="api-shim.js":os.symlink(f.resolve(),dest/f.name)
    s=(site/"api-shim.js").read_text()
    assert s.count(EAGER)==1
    anchor="  const sorted=words.slice().sort();"
    assert s.count(anchor)==1
    (dest/"api-shim.js").write_text(s.replace(EAGER,"").replace(anchor,LAZY+"\n"+anchor))

def run(site):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_):pass
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        os.symlink(site.resolve(),root/"eager")
        prepare(site,root/"lazy")
        server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=tmp))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for width in (320,360,412):
                    for variant in (("eager","lazy") if width!=360 else ("lazy","eager")):
                        with browser.new_context(viewport={"width":width,"height":800},is_mobile=True,has_touch=True,device_scale_factor=2) as ctx:
                            page=ctx.new_page();cdp=ctx.new_cdp_session(page)
                            cdp.send("Emulation.setCPUThrottlingRate",{"rate":4})
                            page.goto(f"http://127.0.0.1:{server.server_address[1]}/{variant}/?w=forget",wait_until="domcontentloaded",timeout=120000)
                            page.wait_for_function("!!window.RHYME_READY")
                            ready=page.evaluate("async()=>{await window.RHYME_READY;return performance.now()}")
                            expect(page.locator("#status strong")).to_have_text("forget",timeout=120000)
                            page.wait_for_function("!!navigator.serviceWorker.controller",timeout=120000)
                            ctx.set_offline(True)
                            cdp.send("HeapProfiler.collectGarbage")
                            heap0=cdp.send("Runtime.getHeapUsage")["usedSize"]
                            first=page.evaluate(DIRECT)
                            cdp.send("HeapProfiler.collectGarbage")
                            heap1=cdp.send("Runtime.getHeapUsage")["usedSize"]
                            page.locator("#filters summary").tap()
                            page.select_option("#focusSound","Embedded")
                            expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
                            samples=[]
                            for busy in ([False,True] if width!=360 else [True,False]):
                                if busy:page.evaluate(WORKER)
                                try:
                                    for word in ["see","go","see"]:
                                        sample=page.evaluate(SEARCH_JS,{"word":word,"kind":"single-vowel"})
                                        sample.update({"contention":busy,"status_text":page.locator("#status").inner_text(),
                                            "visible_words":page.locator("#results .w").all_text_contents(),
                                            "overflow":page.evaluate("document.documentElement.scrollWidth>innerWidth")})
                                        samples.append(sample)
                                finally:
                                    if busy:page.evaluate("window.embeddedBenchWorker.terminate()")
                            rows.append({"width":width,"variant":variant,"ready_ms":ready,"heap_before_bytes":heap0,
                                "heap_after_first_bytes":heap1,"first_embedded":first,"ui":samples})
                            print(f"{width} {variant} completed",file=__import__("sys").stderr,flush=True)
                version=browser.version;browser.close()
        finally:server.shutdown()
    return {"browser":version,"protocol":"Fresh primary contexts in 4x CPU slowdown, loopback/no network slowdown. Eager production index vs isolated lazy index, GC retained JS heap; first embedded direct search and actual single-vowel UI search/render before and with one synthetic competing worker (18 ms busy loop every 36 ms). No claim of measured physical phone hardware.","rows":rows}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--site",type=Path,default=ROOT/"site")
    print(json.dumps(run(p.parse_args().site),indent=2))
