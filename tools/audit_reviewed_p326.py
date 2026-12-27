"""Compare real offline result lists before and after reviewing exact spellings."""
import argparse
import functools
import json
import os
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

QUERIES=("didgeridoo","cat","love","purple","month","banjo")
WORDS=("into","of","although","non-fat","great-circle","number-one","true-view")
def capture(site):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_): pass
    outputs={}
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
                        outputs[scope or "primary"]=page.evaluate("""async ([queries,words])=>{
                          const {W,verifiedResultWord}=soundData(),out={};
                          for(const q of queries)for(const names of [false,true])for(const range of [0,24,100]){
                            const r=await SoundSearch.run(q,{kind:"Words",range,sort:"score",mode:"Rhymes only",focus:"End rhyme",names});
                            out[q+":"+names+":"+range]=r.rows.map(x=>[x.word,x.strength,x.type,x.m,x.raw]);
                          }
                          return {rows:out,records:Object.fromEntries(words.map(w=>[w,{verified:!!verifiedResultWord(w),case_only:W.lex.caseOnly.has(w),pos:W.info.get(w).pos,review:W.lex.reviewedWords.get(w)||null}]))}
                        }""",[list(QUERIES),list(WORDS)])
                browser.close()
        finally: server.shutdown();thread.join()
    return outputs

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("site",type=Path);args=p.parse_args()
    print(json.dumps(capture(args.site),separators=(",",":")))
