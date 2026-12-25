"""Measure actual filter recall and unfiltered rank preservation across two offline builds."""
import argparse
import functools
import json
import os
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

CASES=(("hand","conj","and"),("cause","conj","because"),("cliff","conj","if"),
       ("guess","conj","unless"),("weather","conj","whether"),("door","conj","nor"),
       ("jazz","conj","whereas"),("prince","conj","since"),("still","prep","until"),
       ("myth","prep","with"),("doubt","prep","without"),("drum","prep","from"),
       ("enduring","prep","during"),("fenced","prep","against"),("sung","prep","among"),("on","prep","upon"))

def capture(site):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_): pass
    results={}
    with tempfile.TemporaryDirectory() as t:
        os.symlink(site.resolve(),Path(t)/"rhyme-app")
        server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=t))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for scope in ("","phone/"):
                    with browser.new_context(viewport={"width":360,"height":800}) as ctx:
                        page=ctx.new_page();page.goto(f"http://127.0.0.1:{server.server_port}/rhyme-app/{scope}?w=forget")
                        page.wait_for_function("document.querySelector('#status')?.dataset.state==='done'",timeout=120000)
                        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=120000)
                        ctx.set_offline(True)
                        results[scope or "primary"]=page.evaluate("""async cases=>{
                          const base={kind:"Words",range:100,sort:"score",mode:"Rhymes only",focus:"End rhyme"},out=[];
                          const shape=r=>r.rows.map(x=>[x.word,x.strength,x.type,x.m,x.raw]);
                          for(const [q,pos,target] of cases){
                            const all=shape(await SoundSearch.run(q,base));
                            const filtered=shape(await SoundSearch.run(q,{...base,pos}));
                            out.push({q,pos,target,all,filtered});
                          }
                          return out;
                        }""",CASES)
                browser.close()
        finally: server.shutdown();thread.join()
    return results

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("site",type=Path);args=parser.parse_args()
    print(json.dumps(capture(args.site),separators=(",",":")))
