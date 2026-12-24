"""Compare eager and isolated lazy echo-index construction on a slower CPU proxy."""
import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
EAGER='if(cf!==2&&previous>=0)add(idx.echo,ph[previous].slice(0,-1)+" "+ph[last].slice(0,-1),w);'
LAZY='''let lazyEcho=null;
  Object.defineProperty(idx,"echo",{get(){
    if(lazyEcho)return lazyEcho;
    lazyEcho=new Map();
    for(const word of words){
      const entry=info.get(word);
      if(entry.conf==="g2p")continue;
      for(const ph of entry.prons){
        let last=-1,previous=-1;
        for(let i=0;i<ph.length;i++)if(/[012]$/.test(ph[i])){previous=last;last=i;}
        if(previous>=0)add(lazyEcho,ph[previous].slice(0,-1)+" "+ph[last].slice(0,-1),word);
      }
    }
    return lazyEcho;
  }});'''
INIT='''()=>{
  window.echoStartup={};
  function observe(){
    if(window.RHYME_READY&&!window.echoStartup.waiting){
      window.echoStartup.waiting=true;
      window.RHYME_READY.then(()=>window.echoStartup.ready=performance.now());
    }
    const status=document.querySelector("#status");
    if(status?.dataset.state==="done"&&status.querySelector("strong")?.textContent==="forget"
        &&window.echoStartup.result==null){
      window.echoStartup.result=performance.now();
      requestAnimationFrame(()=>requestAnimationFrame(()=>window.echoStartup.frame=performance.now()));
    }
    if(window.echoStartup.frame==null||window.echoStartup.ready==null)requestAnimationFrame(observe);
  }
  requestAnimationFrame(observe);
}'''
PROBE='''async ({query,accent,kind})=>{
  const start=performance.now(),result=await SoundSearch.run(query,{focus:"Vowel echoes",accent,kind});
  const elapsed=performance.now()-start;
  const rows=result.rows.map(r=>[r.word,r.raw?.join(" ")??null,r.type,r.score,r.strength]);
  const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",
    new TextEncoder().encode(JSON.stringify(rows))))).map(v=>v.toString(16).padStart(2,"0")).join("");
  return {query,accent,kind,ms:Math.round(elapsed*100)/100,count:rows.length,digest};
}'''
PROBES=[("warmongering","","Words"),("warmongering","Nonrhotic","Words"),
        ("warmongering","North","Words"),("warmongering","PinPen","Words"),
        ("warmongering","Merged","Words"),("warmongering","Cluster","Words"),
        ("warmongering","Sung","Words"),("warmongering","Flap","Words"),
        ("warmongering","","Words"),("ending","PinPen","Words"),
        ("ending","PinPen","Phrases"),("ending","","Phrases"),("ending","PinPen","Phrases")]

def prepare(site, dest):
    dest.mkdir()
    for f in site.iterdir():
        if f.name != "api-shim.js": os.symlink(f.resolve(),dest/f.name)
    script=(site/"api-shim.js").read_text()
    assert script.count(EAGER)==1
    anchor="  const sorted=words.slice().sort();"
    assert script.count(anchor)==1
    # Only alter the experiment copy. No production source or deployment edit.
    (dest/"api-shim.js").write_text(script.replace(EAGER,"").replace(anchor,LAZY+"\n"+anchor))

def run(site):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_):pass
    out=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        os.symlink(site.resolve(),root/"eager")
        prepare(site,root/"lazy")
        server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=tmp))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for width in [320,360,412]:
                    for variant in (("eager","lazy") if width!=360 else ("lazy","eager")):
                        with browser.new_context(viewport={"width":width,"height":800},has_touch=True,
                                is_mobile=True,device_scale_factor=2) as ctx:
                            page=ctx.new_page(); cdp=ctx.new_cdp_session(page)
                            cdp.send("Emulation.setCPUThrottlingRate",{"rate":4})
                            page.add_init_script("("+INIT+")()")
                            page.on("pageerror",lambda e:print(f"page error: {e}",file=__import__("sys").stderr,flush=True))
                            page.goto(f"http://127.0.0.1:{server.server_address[1]}/{variant}/?w=forget",
                                wait_until="commit",timeout=120000)
                            page.locator("#q").fill("forget",timeout=120000)
                            input_ms=page.evaluate("performance.now()")
                            expect(page.locator("#q")).to_have_value("forget")
                            page.wait_for_function("!!window.RHYME_READY",timeout=30000)
                            ready=page.evaluate("async()=>{await window.RHYME_READY;return performance.now()}")
                            # Submit the typed input if a startup navigation has not yet done so.
                            if page.locator("#status strong").count()==0:
                                page.locator("#q").press("Enter")
                            expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
                            frame=page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(performance.now()))))")
                            page.wait_for_function("!!navigator.serviceWorker.controller",timeout=120000)
                            startup=page.evaluate("window.echoStartup||{}")
                            startup.update({"ready_observed_ms":ready,"frame_observed_ms":frame})
                            ctx.set_offline(True)
                            cdp.send("HeapProfiler.collectGarbage")
                            heap0=cdp.send("Runtime.getHeapUsage")["usedSize"]
                            samples=[]
                            for query,accent,kind in PROBES:
                                samples.append(page.evaluate(PROBE,{"query":query,"accent":accent,"kind":kind}))
                            cdp.send("HeapProfiler.collectGarbage")
                            heap1=cdp.send("Runtime.getHeapUsage")["usedSize"]
                            out.append({"width":width,"variant":variant,"startup":startup,"input_ms":input_ms,
                                "heap_before_bytes":heap0,"heap_after_bytes":heap1,"samples":samples})
                            print(f"{width} {variant} completed",file=__import__("sys").stderr,flush=True)
                version=browser.version
                browser.close()
        finally:server.shutdown()
    return {"protocol":"Three paired fresh primary contexts, 4x CPU, loopback, no network throttling. Input measured after actual Playwright fill; rendered result proxied by two animation frames after done status. Forced GC retained JS heap; not physical phone RAM. Isolated lazy echo experiment only.","browser":version,"rows":out}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site",type=Path,default=ROOT/"site")
    print(json.dumps(run(parser.parse_args().site),indent=2))
