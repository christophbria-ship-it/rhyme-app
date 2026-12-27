"""Review a bounded, nonexhaustive set of documented omissions and sound decisions."""
import functools
import json
import os
from pathlib import Path
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
WORDS=("briquette","coquette","cuvette","galette","raclette","soubrette","noisette","beignet",
       "annette","babette","bad debt","cold sweat","chess set","not yet","internet","asset","sunset")
def capture():
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_):
            pass
    with tempfile.TemporaryDirectory() as directory:
        os.symlink(ROOT/"site",Path(directory)/"rhyme-app")
        server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=directory))
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        outputs={}
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for scope in ("","phone/"):
                    with browser.new_context(viewport={"width":360,"height":800},service_workers="block") as context:
                        page=context.new_page()
                        page.goto(f"http://127.0.0.1:{server.server_address[1]}/rhyme-app/{scope}?w=forget")
                        page.wait_for_function("document.querySelector('#status')?.dataset.state==='done'")
                        outputs[scope or "primary"]=page.evaluate("""async words=>{
                          const {W}=soundData();
                          const base={range:0,focus:"End rhyme",mode:"Rhymes only"};
                          const strict=await SoundSearch.run("forget",base),
                                names=await SoundSearch.run("forget",{...base,names:true}),
                                broad=await SoundSearch.run("forget",{...base,range:100});
                          const get=(r,w)=>{const row=r.rows.find(x=>x.word===w);return row?[row.strength,row.type,row.m]:null};
                          const list=[];
                          for(const word of words){
                            const record=W.info.get(word);
                            const query=await SoundSearch.run(word,base);
                            list.push({word,record:record?{conf:record.conf,prons:record.prons.map(p=>p.join(" ")),pos:record.pos}:null,
                              case_only:W.lex.caseOnly.has(word),query_readings:query.variants.map(p=>p.join(" ")),
                              default_exact:get(strict,word),names_exact:get(names,word),broad:get(broad,word),
                              reverse_exact:get(query,"forget")});
                          }
                          return {strict_count:strict.rows.length,names_count:names.rows.length,rows:list}
                        }""",list(WORDS))
                browser.close()
        finally:
            server.shutdown()
            thread.join()
    return outputs

if __name__=="__main__":
    print(json.dumps(capture(),indent=2))
