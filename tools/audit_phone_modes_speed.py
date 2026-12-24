"""Measure cold shell/first result and representative special sound modes.

Sequential fresh local Chromium 4x CPU proxy contexts. No actual device or
internet-latency claim; keep hashes/counts to compare output identity.
"""
import argparse
import hashlib
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

FIXTURES=[
 ("cat",{"focus":"Opening vowel","kind":"Words"}),
 ("cat",{"focus":"First syllable","kind":"Words"}),
 ("pin",{"focus":"Opening vowel","kind":"Words","accent":"PinPen"}),
 ("read",{"focus":"First syllable","kind":"Words"}),
 ("cat",{"focus":"Alliteration","kind":"Words"}),
 ("north",{"focus":"Beginning","kind":"Words","accent":"Nonrhotic"}),
 ("amateur",{"focus":"Opening vowel","kind":"Words","accent":"North"}),
 ("warmongering",{"focus":"Vowel echoes","kind":"Words"}),
 ("running",{"focus":"Vowel echoes","kind":"Words","accent":"North"}),
 ("warmongering",{"focus":"Vowel echoes","kind":"Phrases","accent":"Nonrhotic"}),
 ("cat",{"focus":"Opening vowel","kind":"Phrases"}),
 ("forget",{"range":100,"kind":"Phrases"}),
 ("never met",{"focus":"Vowel echoes","kind":"Phrases"}),
 ("pin",{"focus":"Opening vowel","kind":"Words","accent":"PinPen"}),
 ("cat",{"focus":"First syllable","kind":"Words"}),
]
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
def run(site,scopes,widths):
 out=[]
 with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(site))) as server:
  threading.Thread(target=server.serve_forever,daemon=True).start()
  root=f"http://127.0.0.1:{server.server_port}/"
  with sync_playwright() as pw:
   browser=pw.chromium.launch()
   for width in widths:
    for scope in scopes:
     with browser.new_context(viewport={"width":width,"height":800},has_touch=True,is_mobile=True,device_scale_factor=2) as context:
      p=context.new_page()
      cdp=context.new_cdp_session(p);cdp.send("Emulation.setCPUThrottlingRate",{"rate":4})
      p.goto(root+scope,wait_until="commit",timeout=120000)
      p.locator("#q").fill("forget",timeout=120000)
      start=p.evaluate("performance.now()")
      p.locator("#q").press("Escape")
      p.locator("#go").tap()
      expect(p.locator("#status strong")).to_have_text("forget",timeout=60000)
      result=p.evaluate("""()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(performance.now()))))""")
      p.wait_for_function("!!navigator.serviceWorker.controller",timeout=120000)
      context.set_offline(True)
      rows=[]
      for term,opts in FIXTURES:
       r=p.evaluate("""async ([term,opts])=>{
       const start=performance.now();const data=await SoundSearch.run(term,opts);
       const ms=performance.now()-start;
       return {ms,rows:data.rows.map(r=>[r.word,r.type,r.strength,r.score,r.raw,r.opening||""])}
       }""",[term,opts])
       words=r.pop("rows")
       rows.append({"query":term,"options":opts,"ms":r["ms"],"count":len(words),
                    "hash":hashlib.sha256(json.dumps(words,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()})
      out.append({"scope":scope or "root","width":width,"input_observed_ms":start,
                  "first_result_frame_observed_ms":result,"rows":rows})
      print("complete",scope or "root",width,flush=True)
   browser.close()
  server.shutdown()
 return out
if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--site",type=Path,default=Path(__file__).resolve().parents[1]/"site")
 p.add_argument("--output",type=Path,required=True)
 p.add_argument("--scope",choices=("both","phone"),default="both")
 p.add_argument("--widths",type=int,nargs="+",default=[320,360,412]);a=p.parse_args()
 result=run(a.site,("","phone/") if a.scope=="both" else ("phone/",),a.widths)
 a.output.write_text(json.dumps(result,indent=2)+"\n")
