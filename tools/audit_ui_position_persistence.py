"""P284 paired warm UI and exact response experiment on pre-P284 built site; temporary files only."""
import argparse
import functools
import hashlib
import http.server
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import threading
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.audit_mobile_search_speed import SEARCH_JS,QUERIES,summarize

CASES=[
 ("forget",{}),("night",{}),("break",{}),("fields",{}),("tickets",{}),("motion",{}),("light",{}),("running",{}),
 ("forget",{"range":0}),("forget",{"range":100}),("forget",{"names":True}),("forget",{"kind":"Phrases","range":0}),
 ("warmongering",{"focus":"Vowel echoes","accent":"North"}),("orange",{"focus":"Vowel echoes","kind":"Phrases"}),
 ("door hinge",{"focus":"End rhyme","kind":"Phrases"}),("orange",{"accent":"Merged","range":100}),
 ("love",{"focus":"Embedded","range":100}),("cat",{"focus":"Beginning","range":0}),("orange",{"focus":"Singing"}),
 ("row",{"pron":"1","range":0}),("night",{"endingSize":"1","range":24}),("night",{"theme":"love","only":True}),
 ("near",{"accent":"Nonrhotic","range":100}),("hello world",{"kind":"My lyric lines","lyrics":"Little world\nA cold world","range":100}),
 ("cat",{"focus":"Pararhyme","range":100}),("night",{"mode":"Rhymes and related words","range":24}),("cat",{"sort":"alpha","range":24})
]
def make_candidate(site,dest):
    shutil.copytree(site,dest,copy_function=os.link)
    for scope in ("","phone/"):
        path=dest/scope/"songsheet.js"
        text=path.read_text()
        old='  function snapshot(leaving = false) {'
        assert text.count(old)==1
        text=text.replace(old,'  function snapshot(leaving = false, capture = true) {')
        old='    if (document.body.dataset.tab === "rhymes" && status.dataset.state === "done")\n      capturePosition(leaving);'
        assert text.count(old)==1
        text=text.replace(old,'    if (capture && document.body.dataset.tab === "rhymes" && status.dataset.state === "done")\n      capturePosition(leaving);')
        old='  function persist(leaving = false) {\n    save(key, {\n      ...snapshot(leaving === true),'
        assert text.count(old)==1
        text=text.replace(old,'  function persist(leaving = false, capture = true) {\n    save(key, {\n      ...snapshot(leaving === true,capture),')
        old="""      if (!restoring) {
        if (changed) resultScroll = 0;
        persist();
      }"""
        new="""      if (!restoring) {
        if (changed) resultScroll = 0;
        const savedPosition=resultScroll;
        persist(false,false);
        requestAnimationFrame(()=>requestAnimationFrame(()=>{
          if(signal.aborted||document.body.dataset.tab!=="rhymes"||status.dataset.state!=="done")return;
          capturePosition();
          if(resultScroll!==savedPosition)persist(false,false);
        }));
      }"""
        assert text.count(old)==1
        text=text.replace(old,new)
        path.unlink()
        path.write_text(text)

def capture(site, repeats):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self,*args):
            pass
    outputs=[]
    with tempfile.TemporaryDirectory(dir=site.parent) as t:
        root=Path(t)
        (root/"baseline").symlink_to(site,target_is_directory=True)
        make_candidate(site,root/"candidate")
        server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=t))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for i in range(repeats):
                    for variant in (("baseline","candidate") if i%2==0 else ("candidate","baseline")):
                        for scope in ("","phone/"):
                            with browser.new_context(viewport={"width":412,"height":892},has_touch=True,device_scale_factor=2,service_workers="block") as context:
                                page=context.new_page()
                                cdp=context.new_cdp_session(page);cdp.send("Emulation.setCPUThrottlingRate",{"rate":2})
                                page.goto(f"http://127.0.0.1:{server.server_address[1]}/{variant}/{scope}?w=hello")
                                page.wait_for_function("document.querySelector('#status')?.dataset.state==='done'",timeout=60000)
                                page.evaluate("""()=>{
                                  window.lookupTimes=[];
                                  const run=SoundSearch.run;
                                  SoundSearch.run=async (...args)=>{const t=performance.now();try{return await run(...args)}finally{lookupTimes.push(performance.now()-t)}}
                                }""")
                                samples=[]
                                for q in QUERIES:
                                    row=page.evaluate(SEARCH_JS,q)
                                    row["engine_ms"]=page.evaluate("lookupTimes.at(-1)")
                                    samples.append(row)
                                exact=page.evaluate("""async cases=>{
                                  const out=[];
                                  for(const [word,o] of cases){
                                    const r=await SoundSearch.run(word,{range:24,sort:"score",mode:"Rhymes only",...o});
                                    out.push(r.rows.map(x=>[x.word,x.strength,x.score,x.raw,x.adjustedQuery,x.type]));
                                  }
                                  return out;
                                }""",CASES)
                                digests=[{"case":case,"count":len(rows),"sha256":hashlib.sha256(json.dumps(rows,ensure_ascii=False).encode()).hexdigest()} for case,rows in zip(CASES,exact,strict=True)]
                                entry={"trial":i+1,"variant":variant,"format":scope or "primary","samples":samples,"summary":summarize(samples),"response_digests":digests}
                                outputs.append(entry);print(f"{i+1} {variant} {scope or 'primary'} complete",file=sys.stderr,flush=True)
                browser.close()
        finally:
            server.shutdown();thread.join()
    for trial in range(1,repeats+1):
        for fmt in ("primary","phone/"):
            pair=[row for row in outputs if row["trial"]==trial and row["format"]==fmt]
            assert len(pair)==2 and pair[0]["response_digests"]==pair[1]["response_digests"]
    return outputs
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--site",type=Path,default=ROOT/"site");p.add_argument("--repeats",type=int,default=3);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    a.output.write_text(json.dumps(capture(a.site.resolve(),a.repeats),indent=2)+"\n")
