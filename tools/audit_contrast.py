"""Audit browser contrast in both built formats, with manual scoring of axe's glyph/gradient cases.

Build first with python build_static.py. Supply axe-core's pinned 4.11.1 browser
bundle as a local file (no production dependency, network, or user data).
"""
import argparse
import functools
import json
import os
import re
from pathlib import Path
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import sync_playwright, expect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("axe_js", type=Path)
    parser.add_argument("--site", type=Path, default=Path(__file__).resolve().parents[1]/"site")
    parser.add_argument("--width", type=int, default=320)
    args = parser.parse_args()

    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    failures = 0
    count = 0
    with tempfile.TemporaryDirectory() as directory:
        os.symlink(args.site.resolve(), Path(directory)/"rhyme-app")
        server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=directory))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_address[1]}/rhyme-app/"
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                for scope in ("", "phone/"):
                    with browser.new_context(viewport={"width": args.width, "height": 780}, has_touch=True) as context:
                        page = context.new_page()
                        page.goto(url+scope+"?w=forget")
                        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
                        page.wait_for_function("!!navigator.serviceWorker.controller")
                        context.set_offline(True)
                        page.add_script_tag(path=args.axe_js.resolve())

                        def scan(state):
                            nonlocal failures, count
                            data = page.evaluate("""async () => {
                              const a=await axe.run(document,{runOnly:{type:'rule',values:['color-contrast']}});
                              const num=s=>(s.match(/[\\d.]+/g)||[]).map(Number);
                              const lum=a=>a.slice(0,3).map(v=>v/255)
                                .map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
                                .reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
                              const ratio=(a,b)=>(Math.max(lum(a),lum(b))+.05)/(Math.min(lum(a),lum(b))+.05);
                              const concrete=(value,el)=>{
                                const sample=document.createElement('span');
                                sample.style.color=value;
                                el.append(sample);
                                const c=num(getComputedStyle(sample).color);sample.remove();return c;
                              };
                              const manual=[],unresolved=[];
                              const violations=a.violations.flatMap(v=>v.nodes.map(n=>({target:n.target,reason:n.failureSummary})));
                              for(const rule of a.incomplete)for(const node of rule.nodes){
                                const selector=node.target[0];
                                if(typeof selector!=='string'){unresolved.push({target:node.target,reason:'nested target'});continue}
                                const el=document.querySelector(selector);
                                if(!el){unresolved.push({target:node.target,reason:'missing target'});continue}
                                const style=getComputedStyle(el);
                                let bgs=[],threshold=4.5;
                                if(el.id==='pad'){
                                  // These are the two solid stops in the ruled pad.
                                  bgs=['--card','--chip'].map(k=>concrete(style.getPropertyValue(k).trim(),el.parentElement));
                                }else if(el.matches('button[data-save],.mw i,.rhyme-rank,.badge') ||
                                  (node.failureSummary.includes('overlapped by another element') &&
                                   el.matches('#mode,.range,[data-rhyme-view="all"],.swlabel,#filters > summary') &&
                                   !document.querySelector('#sug').hidden &&
                                   (()=>{
                                     const c=num(getComputedStyle(document.querySelector('#sug')).backgroundColor);
                                     return c.length===3||c[3]===1;
                                   })())){
                                  // Non-text controls and stress glyphs use their opaque parent.
                                  // The opaque autocomplete intentionally obscures the controls
                                  // beneath it; measure the exposed colors, not hidden pixels.
                                  if(el.matches('button[data-save]'))threshold=3;
                                  for(let ancestor=el;ancestor;ancestor=ancestor.parentElement){
                                    const bg=num(getComputedStyle(ancestor).backgroundColor);
                                    if(bg.length===3||bg[3]===1){bgs=[bg];break}
                                  }
                                }
                                if(!bgs.length){unresolved.push({target:node.target,reason:node.failureSummary});continue}
                                const color=num(style.color);
                                const measured=Math.min(...bgs.map(bg=>ratio(color,bg)));
                                manual.push({target:node.target,ratio:measured,threshold});
                                if(measured<threshold)violations.push({target:node.target,reason:'manual contrast '+measured+' < '+threshold});
                              }
                              return {passes:a.passes.reduce((sum,r)=>sum+r.nodes.length,0),manual,unresolved,violations};
                            }""")
                            count += 1
                            failures += len(data["violations"])+len(data["unresolved"])
                            print(json.dumps({"format":scope or "static","state":state,"width":args.width,**data}),flush=True)

                        for dark in (False,True):
                            mode = "dark" if dark else "light"
                            page.tap("#t-rhymes")
                            page.fill("#q","forget")
                            page.press("#q","Enter")
                            expect(page.locator("#status strong")).to_have_text("forget")
                            filters=page.locator("#filters")
                            if not filters.evaluate("el=>el.open"):
                                page.tap("#filters summary")
                            page.locator("#night").set_checked(dark)
                            page.locator("#large").check()
                            page.locator(".skip-link").focus()
                            scan(mode+" filters and focused skip link")
                            page.tap("#filters summary")
                            row=page.locator('#results [data-w="regret"]')
                            if row.get_attribute("aria-expanded")!="true":
                                row.tap()
                            expect(page.locator("#results .info")).to_be_visible()
                            scan(mode+" word details")
                            star=page.locator('#results [data-save="regret"]')
                            if not star.evaluate("el=>el.classList.contains('on')"):
                                star.tap()
                            expect(star).to_have_class(re.compile(r"\bon\b"))
                            bank=page.locator("#bankBox")
                            if not bank.evaluate("el=>el.open"):
                                page.tap("#bankBox summary")
                            scan(mode+" word bank and saved result")
                            page.fill("#collection","Synthetic audit "+mode)
                            page.tap("#store")
                            expect(page.locator("#collections")).to_contain_text("Synthetic audit")
                            scan(mode+" saved collection")
                            page.tap("#themebar .switch")
                            page.wait_for_function("document.querySelector('#theme').options.length>1")
                            scan(mode+" theme enabled")
                            page.tap("#themebar .switch")
                            page.fill("#q","oran")
                            expect(page.locator('#sug li[data-w="orange"]')).to_be_visible()
                            scan(mode+" autocomplete")
                            page.press("#q","Escape")
                            page.fill("#q","zzzxqv")
                            page.press("#q","Enter")
                            expect(page.locator("#status")).to_contain_text("zzzxqv")
                            scan(mode+" unknown input")
                            report=page.get_by_text("Offline data & diagnostics",exact=True)
                            report.tap()
                            page.tap("#diagnose")
                            scan(mode+" local diagnostics")
                            report.tap()
                            page.tap("#t-line")
                            page.tap("#lineSample")
                            expect(page.locator("#lineStatus")).to_contain_text("needs")
                            scan(mode+" line helper")
                            page.tap("#t-pad")
                            page.fill("#pad","I feel a light\nI meet the night")
                            expect(page.locator("#scheme")).to_contain_text("AA")
                            if not page.locator("#versions").evaluate("el=>el.open"):
                                page.tap("#versions summary")
                            page.tap("#snapshot")
                            scan(mode+" pad and history")
                browser.close()
        finally:
            server.shutdown()
    print(json.dumps({"audited_states":count,"failures_or_unresolved":failures}),flush=True)
    return bool(failures)


if __name__=="__main__":
    raise SystemExit(main())
