"""Real offline Singing-mode submit/status/frame measurements in paired builds."""
import argparse,json,sys,threading
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.audit_mobile_search_speed import SEARCH_JS,summarize
QUERIES=[{"word":w,"kind":"typical"} for w in ("night","fire","love","around","choir","banjo","didgeridoo","read","singing","heart")]
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*_):pass

def trial(site):
 rows=[]
 with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(site))) as srv:
  threading.Thread(target=srv.serve_forever,daemon=True).start()
  try:
   with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for scope in ("","phone/"):
     with browser.new_context(viewport={"width":360,"height":800},device_scale_factor=2,has_touch=True,is_mobile=True) as ctx:
      page=ctx.new_page();cdp=ctx.new_cdp_session(page);cdp.send("Emulation.setCPUThrottlingRate",{"rate":4})
      page.goto(f"http://127.0.0.1:{srv.server_port}/{scope}?w=hello",timeout=120000)
      expect(page.locator("#status strong")).to_have_text("hello",timeout=120000)
      page.wait_for_function("!!navigator.serviceWorker.controller",timeout=120000);ctx.set_offline(True)
      page.wait_for_function("!navigator.onLine")
      page.locator("#range").fill("46")
      page.locator("#filters summary").tap()
      page.select_option("#focusSound","Singing")
      expect(page.locator("#status")).to_contain_text("Singing estimates sustained vowels",timeout=60000)
      page.locator("#filters summary").tap()
      page.evaluate("scrollTo({top:0,behavior:'instant'})")
      samples=[page.evaluate(SEARCH_JS,q) for q in QUERIES]
      rows.append({"format":scope or "static","samples":samples,"summary":summarize(samples)})
      print("format",scope or "static","complete",flush=True)
    version=browser.version;browser.close()
  finally:srv.shutdown()
 return {"browser":version,"trials":rows}

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--before",type=Path,required=True);p.add_argument("--after",type=Path,required=True);p.add_argument("--output",type=Path,required=True);args=p.parse_args()
 paths={"baseline":args.before.resolve(),"candidate":args.after.resolve()}
 order=(("baseline","candidate"),("candidate","baseline"),("baseline","candidate"))
 rows=[]
 for n,seq in enumerate(order,1):
  for v in seq:
   r=trial(paths[v]);rows.append({"pair":n,"variant":v,**r})
   print(n,v,[(x["format"],x["summary"]["typical_nonempty"]) for x in r["trials"]],flush=True)
   args.output.with_suffix(".partial.json").write_text(json.dumps(rows,indent=2)+"\n")
 totals={v:{s:summarize([q for r in rows if r["variant"]==v for t in r["trials"] if t["format"]==s for q in t["samples"]]) for s in ("static","phone/")} for v in paths}
 args.output.write_text(json.dumps({"protocol":"Actual 360px 4x host-relative CPU warm offline Singing mode; flexibility set to 46 before selecting Singing, not physical-device equivalence.","order":order,"queries":QUERIES,"rows":rows,"totals":totals},indent=2)+"\n")
if __name__=="__main__":main()
