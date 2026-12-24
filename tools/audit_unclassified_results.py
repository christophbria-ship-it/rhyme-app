"""Identify unclassified high-ranked entries; this is not an automatic word deletion tool."""
from pathlib import Path
import json
import functools
import os
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
QUERIES=("banjo","forget","night","heart","love","rain","motion","light","break","fields","tickets","orange","purple","silver","month","didgeridoo","purple","cat","pain","time")
def capture():
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_):
            pass
    outputs={}
    with tempfile.TemporaryDirectory() as t:
        os.symlink(ROOT/"site",Path(t)/"rhyme-app")
        server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=t))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for scope in ("","phone/"):
                    with browser.new_context(viewport={"width":360,"height":800},service_workers="block") as ctx:
                        page=ctx.new_page();page.goto(f"http://127.0.0.1:{server.server_address[1]}/rhyme-app/{scope}?w=forget")
                        page.wait_for_function("document.querySelector('#status')?.dataset.state==='done'")
                        outputs[scope or "primary"]=page.evaluate("""async queries=>{
                          const {W,verifiedResultWord}=soundData();let out=[];
                          for(const word of queries)for(const range of [0,24,100]){
                            const r=await SoundSearch.run(word,{kind:"Words",range,sort:"score",mode:"Rhymes only",focus:"End rhyme"});
                            const top=r.rows.slice(0,25).map((x,i)=>({rank:i+1,word:x.word,strength:x.strength,
                              conf:x.record.conf,pos:x.record.pos,freq:x.record.freq,verified:!!verifiedResultWord(x.word),case_only:W.lex.caseOnly.has(x.word),
                              reviewed:W.lex.reviewedWords.has(x.word),reading:x.raw.join(" ")}));
                            out.push({query:word,range,count:r.rows.length,top});
                          }
                          return out
                        }""",list(dict.fromkeys(QUERIES)))
                browser.close()
        finally:
            server.shutdown();thread.join()
    return outputs
if __name__=="__main__":
    print(json.dumps(capture(),indent=2))
