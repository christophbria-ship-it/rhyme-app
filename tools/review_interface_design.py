"""Capture responsive interface hierarchy and review the writing controls.

Run after build_static.py. Captures are for visual inspection, not a human
designer or actual device acceptance. Optional axe asset is local only.
"""
import argparse
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
from audit_accessibility import audit


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def run(site, output, axe_js):
    output.mkdir(parents=True, exist_ok=True)
    cases=[]
    with ThreadingHTTPServer(("127.0.0.1",0),partial(QuietHandler,directory=str(site))) as srv:
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        url=f"http://127.0.0.1:{srv.server_port}/"
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            for scope in ("", "phone/"):
                for width in (320,360,412):
                    name=("phone" if scope else "primary")+str(width)
                    with browser.new_context(viewport={"width":width,"height":780},
                                             has_touch=True) as ctx:
                        p=ctx.new_page()
                        p.goto(url+scope+"?w=forget")
                        expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
                        p.wait_for_function("!!navigator.serviceWorker.controller")
                        ctx.set_offline(True)
                        if axe_js:
                            p.add_script_tag(path=axe_js.resolve())
                        def capture(state, audit_state=False):
                            p.screenshot(path=str(output/(name+"-"+state+".png")))
                            data=p.evaluate("""()=>({overflow:document.documentElement.scrollWidth>innerWidth,
                                rootFont:getComputedStyle(document.documentElement).fontSize,
                                elements:[...document.querySelectorAll('#lineGo,#aiGo,#lineSample,#lineNames,#pad,.padtools button,.tagrow button')]
                                .filter(e=>e.getClientRects().length)
                                .map(e=>{const r=e.getBoundingClientRect();return {id:e.id||e.textContent.trim(),
                                  x:r.x,y:r.y,w:r.width,h:r.height}})})""")
                            if audit_state and axe_js:
                                data["axe"]=audit(p)
                            cases.append({"case":name,"state":state,**data})
                        capture("rhymes")
                        p.locator("#filters summary").tap()
                        capture("filter")
                        p.locator("#filters summary").tap()
                        p.locator("#t-line").tap()
                        capture("line",True)
                        p.locator("#t-pad").tap()
                        p.locator("#pad").fill("[Verse]\nI wonder why\nBefore the night\nI still try\nTo find the light")
                        p.locator("#pad").blur()
                        capture("pad",True)
                        p.locator("#t-rhymes").tap()
                        p.locator("#results .w").first.tap()
                        capture("detail")
                        p.locator("#t-line").tap()
                        p.eval_on_selector("html","el=>el.style.fontSize='130%'")
                        capture("line-large",True)
                        p.locator("#t-pad").tap()
                        capture("pad-large",True)
                        p.locator("#t-rhymes").tap()
                        if not p.locator("#filters").evaluate("e=>e.open"):
                            p.locator("#filters summary").tap()
                        p.locator("#night").check()
                        p.locator("#t-line").tap()
                        p.eval_on_selector("html","el=>el.style.fontSize='130%'")
                        capture("line-dark-large",True)
                        p.locator("#t-pad").tap()
                        p.eval_on_selector("html","el=>el.style.fontSize='130%'")
                        capture("pad-dark-large",True)
            browser.close()
        srv.shutdown()
    (output/"review.json").write_text(json.dumps(cases,indent=2)+"\n")
    checked=[c for c in cases if "axe" in c]
    print("captures",len(cases),"overflow",sum(c["overflow"] for c in cases),
          "axe states",len(checked),"violations",sum(len(c["axe"]["violations"]) for c in checked),
          "manual failures",sum(len(c["axe"]["manual_failures"]) for c in checked),
          "unresolved",sum(len(c["axe"]["unresolved"]) for c in checked))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site",type=Path,default=Path(__file__).resolve().parents[1]/"site")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--axe",type=Path)
    args=parser.parse_args()
    run(args.site,args.output,args.axe)
