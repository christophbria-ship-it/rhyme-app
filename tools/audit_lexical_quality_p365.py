"""Actual disconnected browser line and rhyme result evidence for reviewed vocabulary."""
import argparse,json,hashlib,threading
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
WORDS="shame flame blame pain strain heart break lost lonely memory promise betray gone deceive breath hope remorse forgive regret truth trust doom illusion confusion fate meant survive alive farewell goodbye tomorrow west".split()
class H(SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
p=argparse.ArgumentParser(description=__doc__);p.add_argument("--site",type=Path,required=True);p.add_argument("--output",type=Path,required=True);args=p.parse_args()
out={}
with ThreadingHTTPServer(("127.0.0.1",0),partial(H,directory=str(args.site.resolve()))) as srv:
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch()
   for scope in ("","phone/"):
    with b.new_context(viewport={"width":360,"height":800},has_touch=True) as c:
     page=c.new_page();page.goto(f"http://127.0.0.1:{srv.server_port}/{scope}?w=forget")
     expect(page.locator("#status strong")).to_have_text("forget",timeout=60000);page.wait_for_function("!!navigator.serviceWorker.controller");c.set_offline(True);page.wait_for_function("!navigator.onLine")
     lines=[];rhymes=[]
     for w in WORDS:
      for line in ("I still","I will never"):
       for names in (False,True):
        req={"prev":"I remember "+w,"line":line,"names":"1" if names else "0","limit":"40"}
        r=page.evaluate("""async req=>{const r=await fetch("api/line?"+new URLSearchParams(req));if(!r.ok)throw Error("line HTTP "+r.status);return r.json()}""",req)
        lines.append({"q":w,"current":line,"names":names,"response":r})
      for names in (False,True):
       options={"kind":"Words","focus":"End rhyme","range":24,"names":names}
       r=page.evaluate("""async ({q,options})=>{const r=await SoundSearch.run(q,options);return {rows:r.rows.map(x=>[x.word,x.strength,x.score,x.type,x.raw,x.adjustedQuery,x.adjustedWord,x.syl,x.m,x.record.pos,x.record.freq,x.record.conf,x.original]),variants:r.variants,missing:r.missing}}""",{"q":w,"options":options})
       rhymes.append({"q":w,"options":options,"response":r})
      if len(lines)%32==0:print(scope or "primary",w,len(lines),len(rhymes),flush=True)
     out[scope or "primary"]={"lines":lines,"rhymes":rhymes}
    args.output.write_text(json.dumps(out,separators=(",",":"),ensure_ascii=False)+"\n")
   b.close()
 finally:srv.shutdown()
