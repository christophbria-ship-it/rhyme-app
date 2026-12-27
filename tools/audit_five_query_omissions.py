"""Exact before/after review for five historical strict queries and a bounded new cohort."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
QUERIES=["forget","orange","purple","silver","month"]
COHORT=["unmet","unset","luncheonette","nyet","charrette","charette","vedette","falconet","piquette","rillette","piquet"]
CONTROL=["brett","annette","babette","non-jet","tete","quiksilver","kirpal","onthe","kunth","munthe","beignet"]

def capture(site):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(site)))
    Thread(target=server.serve_forever,daemon=True).start()
    out={}
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            for scope in ("","phone/"):
                with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
                    page=ctx.new_page()
                    page.goto(f"http://127.0.0.1:{server.server_port}/{scope}?w=forget")
                    expect(page.locator("#status strong")).to_have_text("forget",timeout=120000)
                    page.wait_for_function("!!navigator.serviceWorker.controller",timeout=120000)
                    ctx.set_offline(True)
                    out[scope or "primary"]=page.evaluate('''({queries,cohort,control})=> (async()=>{
                      const {W}=soundData(),base={range:0,focus:"End rhyme",mode:"Rhymes only"};
                      const show=r=>r.rows.map(x=>[x.word,x.strength,x.type,x.m,x.raw]);
                      const strict={},named={};
                      for(const w of queries){
                        strict[w]=show(await SoundSearch.run(w,base));
                        named[w]=show(await SoundSearch.run(w,{...base,names:true}));
                      }
                      const entries={};
                      for(const word of [...cohort,...control]){
                        const z=W.info.get(word);
                        const r=await SoundSearch.run(word,base);
                        entries[word]={record:z?{conf:z.conf,pos:z.pos,prons:z.prons}:null,
                          reverseForget:show(r).find(x=>x[0]==="forget")||null};
                      }
                      return {strict,named,entries}
                    })()''',{"queries":QUERIES,"cohort":COHORT,"control":CONTROL})
            browser.close()
    finally:server.shutdown()
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--site",type=Path,default=ROOT/"site")
    args=p.parse_args()
    print(json.dumps(capture(args.site.resolve()),indent=2))
