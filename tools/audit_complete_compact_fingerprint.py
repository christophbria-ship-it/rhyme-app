"""Hash ordered compact dictionary records, postings, and grouped codas after load."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
from threading import Thread
from playwright.sync_api import sync_playwright,expect

JS='''async()=>{
  const {W}=soundData(), encoder=new TextEncoder();
  async function digest(value){return [...new Uint8Array(await crypto.subtle.digest("SHA-256",encoder.encode(JSON.stringify(value))))].map(x=>x.toString(16).padStart(2,"0")).join("")}
  async function ordered(iter){
    let count=0,chunk=[],parts=[];
    for(const value of iter){chunk.push(value);count++;if(chunk.length===1024){parts.push(await digest(chunk));chunk=[]}}
    if(chunk.length)parts.push(await digest(chunk));
    return {count,sha256:await digest(parts)}
  }
  const info=await ordered((function*(){for(const [w,{syl,freq,pos,len,prons,conf}] of W.info)yield[w,syl,freq,pos,len,prons,conf]})());
  const idx={};
  for(const [name,map] of Object.entries(W.idx))idx[name]=await ordered(map);
  const codas=await ordered((function*(){for(const key of W.idx.asson.keys())yield[key,[...(W.assonsig.get(key)||new Map())]]})());
  return {info,idx,codas,words:await ordered(W.words),sorted:await ordered(W.sorted),alternate:await ordered(W.alternate),maxWordLength:W.maxWordLength};
}'''

def run(before,after):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*args):pass
    result={}
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        (root/"baseline").symlink_to(before.resolve(),target_is_directory=True)
        (root/"candidate").symlink_to(after.resolve(),target_is_directory=True)
        server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=temp))
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for v in ("baseline","candidate"):
                    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
                        page=ctx.new_page()
                        page.goto(f"http://127.0.0.1:{server.server_port}/{v}/phone/?w=forget")
                        expect(page.locator("#status strong")).to_have_text("forget",timeout=120000)
                        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=120000)
                        ctx.set_offline(True)
                        result[v]=page.evaluate(JS)
                browser.close()
        finally:server.shutdown()
    if result["baseline"]!=result["candidate"]:raise AssertionError(json.dumps(result,indent=2))
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--candidate",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.baseline,a.candidate),indent=2))
