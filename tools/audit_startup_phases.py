"""Instrument the cold-load phases in temporary copies of both static formats."""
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
INIT="""(()=>{
  window.phaseTasks=[];
  try{new PerformanceObserver(list=>{for(const t of list.getEntries())
    window.phaseTasks.push({start:t.startTime,duration:t.duration});}).observe({type:"longtask",buffered:true});}catch(e){}
})()"""

def instrument(source, dest, phone):
    dest.mkdir()
    for file in source.iterdir():
        if file.name!="api-shim.js":os.symlink(file.resolve(),dest/file.name)
    s=(source/"api-shim.js").read_text()
    def patch(old,new):
        nonlocal s
        if s.count(old)!=1:raise ValueError("Missing or ambiguous anchor: "+old)
        s=s.replace(old,new,1)
    legacy_phone = phone and "async function bootstrapFile(path){" in s
    if legacy_phone:
        patch("async function bootstrapFile(path){","async function bootstrapFile(path){performance.mark('file-start:'+path);")
        patch("  return response.json();","  performance.mark('file-headers:'+path);const result=await response.json();performance.mark('file-json:'+path);return result;")
        patch("let W=null;const ready=(async()=>{","let W=null;const ready=(async()=>{performance.mark('dictionary-start');")
        patch("  const words=[],info=new Map()","  performance.mark('shards-decoded');const words=[],info=new Map()")
    else:
        patch("function dictionaryFile(name,expected){","function dictionaryFile(name,expected){performance.mark('file-start:'+name);")
        if "          const data=await response.json();" in s:
            patch("          const data=await response.json();","          performance.mark('file-headers:'+name);const data=await response.json();performance.mark('file-json:'+name);")
        else:
            patch("          const data=/^words-","          performance.mark('file-headers:'+name);const data=/^words-")
            patch("            : await response.json();","            : await response.json();performance.mark('file-json:'+name);")
        patch("async function buildDictionary(){","async function buildDictionary(){performance.mark('dictionary-start');")
        patch("  for(const name of pendingFiles.keys())if(name!==","  performance.mark('shards-decoded');for(const name of pendingFiles.keys())if(name!==")
    patch("  const assonsig=new Map();","  performance.mark('index-built');const assonsig=new Map();")
    patch("  const sorted=words.slice().sort();","  performance.mark('sort-start');const sorted=words.slice().sort();performance.mark('sort-end');")
    if legacy_phone:
        anchor = "  W={words,maxWordLength,info,idx,suffix,sorted,assonsig:{get:getSegments},alternate,themes,tsets,lex};})();"
        if anchor not in s: anchor = anchor.replace("maxWordLength,","")
        patch(anchor, anchor.replace("})();","performance.mark('dictionary-ready');})();"))
    else:
        patch("  W={words,maxWordLength,info,idx,suffix,sorted,assonsig:{get:getSegments},alternate,...moodData,lex};","  W={words,maxWordLength,info,idx,suffix,sorted,assonsig:{get:getSegments},alternate,...moodData,lex};performance.mark('dictionary-ready');")
    (dest/"api-shim.js").write_text(s)

def run(site, widths=(320,360,412)):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_):pass
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        instrument(site,root/"primary",False)
        instrument(site/"phone",root/"preview",True)
        server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=tmp))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                b=p.chromium.launch()
                for width in widths:
                    for format in ("primary","preview"):
                        with b.new_context(viewport={"width":width,"height":800},has_touch=True,
                                            is_mobile=True,device_scale_factor=2) as ctx:
                            page=ctx.new_page();cdp=ctx.new_cdp_session(page)
                            cdp.send("Emulation.setCPUThrottlingRate",{"rate":4})
                            page.add_init_script(INIT)
                            page.on("pageerror",lambda e:print(f"page error: {e}",file=__import__("sys").stderr,flush=True))
                            page.goto(f"http://127.0.0.1:{server.server_address[1]}/{format}/",wait_until="commit")
                            page.wait_for_function("!!window.songSheet",timeout=30000)
                            page.locator("#q").fill("forget",timeout=120000)
                            input_time=page.evaluate("performance.now()")
                            expect(page.locator("#q")).to_have_value("forget")
                            page.locator("#q").press("Escape")
                            page.locator("#go").click(timeout=30000)
                            expect(page.locator("#status strong")).to_have_text("forget",timeout=45000)
                            frame=page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(performance.now()))))")
                            metrics=page.evaluate("""()=>({marks:performance.getEntriesByType("mark").map(x=>({name:x.name,ms:x.startTime})),
                                tasks:window.phaseTasks,resources:performance.getEntriesByType("resource").filter(x=>x.name.includes("/data/")).map(x=>({
                                file:x.name.split("/").at(-1),start:x.startTime,headers:x.responseStart,end:x.responseEnd,bytes:x.transferSize})),
                                paint:performance.getEntriesByType("paint").map(x=>({name:x.name,ms:x.startTime})),rows:document.querySelectorAll("#results .w").length})""")
                            rows.append({"width":width,"format":format,"input_ms":input_time,"result_frame_observed_ms":frame,**metrics})
                            print(json.dumps({"completed":rows[-1]}),file=__import__("sys").stderr,flush=True)
                version=b.version;b.close()
        finally:server.shutdown()
    return {"browser":version,"protocol":"Fresh cold loopback contexts under 4x CPU proxy, instrumented temporary copies, no network throttling. Mark JSON completion, index, sort, readiness, first input and rendered result frame proxy; retain long-task observations. Not physical phone performance.","rows":rows}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site",type=Path,default=ROOT/"site")
    parser.add_argument("--widths",type=int,nargs="+",default=[320,360,412])
    args=parser.parse_args()
    print(json.dumps(run(args.site,args.widths),indent=2))
