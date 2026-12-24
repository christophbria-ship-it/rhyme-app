"""Measure accessibility in representative offline app states with local axe-core.

Build the site first. Pass axe-core 4.11.1's browser asset; the audit is test
only, uses invented fixture text, and never treats incomplete checks as passes.
"""
import argparse
import functools
import json
import os
from pathlib import Path
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import sync_playwright, expect

TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]


def audit(page):
    return page.evaluate("""async tags=>{
      const result=await axe.run(document,{runOnly:{type:"tag",values:tags}});
      const compact=rules=>rules.map(r=>({rule:r.id,impact:r.impact,help:r.help,
        nodes:r.nodes.map(n=>({target:n.target,summary:n.failureSummary||""}))}));
      const canvas=document.createElement("canvas");canvas.width=canvas.height=1;
      const ctx=canvas.getContext("2d",{willReadFrequently:true});
      const num=s=>{
        if(!CSS.supports("color",s))throw Error("Unsupported computed color: "+s);
        ctx.clearRect(0,0,1,1);ctx.fillStyle=s;ctx.fillRect(0,0,1,1);
        const [r,g,b,a]=ctx.getImageData(0,0,1,1).data;return [r,g,b,a/255];
      };
      const blend=(fg,bg)=>fg.slice(0,3).map((v,i)=>v*(fg[3]??1)+bg[i]*(1-(fg[3]??1)));
      const lum=a=>a.slice(0,3).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
        .reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
      const ratio=(a,b)=>{const f=blend(a,b);return (Math.max(lum(f),lum(b))+.05)/(Math.min(lum(f),lum(b))+.05)};
      const concrete=(value,el)=>{
        const sample=document.createElement("span");sample.style.color=value;
        el.append(sample);const c=num(getComputedStyle(sample).color);sample.remove();return c;
      };
      const manual=[],unresolved=[],manualFailures=[];
      for(const rule of result.incomplete)for(const node of rule.nodes){
        const selector=node.target[0];
        const el=typeof selector==="string"?document.querySelector(selector):null;
        if(rule.id!=="color-contrast"||!el){unresolved.push({rule:rule.id,target:node.target});continue}
        const style=getComputedStyle(el);
        let bgs=[],threshold=4.5;
        if(el.id==="pad"){
          bgs=["--card","--chip"].map(k=>concrete(style.getPropertyValue(k).trim(),el.parentElement));
        }else if(el.matches("button[data-save],.mw i,.rhyme-rank,.badge,.let,#bankCount")||
          (node.failureSummary.includes("overlapped by another element")&&
           el.matches('#mode,.range,[data-rhyme-view="all"],.swlabel,#filters > summary,#bankBox > summary')&&
           !document.querySelector("#sug").hidden&&
           (()=>{const c=num(getComputedStyle(document.querySelector("#sug")).backgroundColor);
             return c.length===3||c[3]===1})())){
          if(el.matches("button[data-save]"))threshold=3;
          const layers=[];
          for(let ancestor=el;ancestor;ancestor=ancestor.parentElement)
            layers.unshift(num(getComputedStyle(ancestor).backgroundColor));
          bgs=[layers.reduce((bg,fg)=>blend(fg,bg),[255,255,255])];
        }
        if(!bgs.length){unresolved.push({rule:rule.id,target:node.target});continue}
        const measured=Math.min(...bgs.map(bg=>ratio(num(style.color),bg)));
        const sample={target:node.target,ratio:measured,threshold};
        manual.push(sample);
        if(measured<threshold)manualFailures.push(sample);
      }
      return {version:axe.version,passed_rules:result.passes.length,
        not_applicable_rules:result.inapplicable.length,
        violations:compact(result.violations),incomplete:compact(result.incomplete),
        manual,manual_failures:manualFailures,unresolved};
    }""",TAGS)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("axe_js",type=Path)
    parser.add_argument("--site",type=Path,default=Path(__file__).resolve().parents[1]/"site")
    parser.add_argument("--width",type=int,default=320)
    args=parser.parse_args()
    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self,*args):
            pass
    states=violations=incomplete=manual_failures=unresolved=0
    with tempfile.TemporaryDirectory() as directory:
        os.symlink(args.site.resolve(),Path(directory)/"rhyme-app")
        server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(QuietHandler,directory=directory))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        url=f"http://127.0.0.1:{server.server_address[1]}/rhyme-app/"
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for scope in ("","phone/"):
                    with browser.new_context(viewport={"width":args.width,"height":780},has_touch=True) as context:
                        page=context.new_page()
                        page.goto(url+scope+"?w=forget")
                        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
                        page.wait_for_function("!!navigator.serviceWorker.controller")
                        context.set_offline(True)
                        page.add_script_tag(path=args.axe_js.resolve())
                        def scan(state):
                            nonlocal states,violations,incomplete,manual_failures,unresolved
                            result=audit(page)
                            if result["version"]!="4.11.1":
                                raise ValueError("Unexpected axe version "+result["version"])
                            states+=1
                            violations+=sum(len(r["nodes"]) for r in result["violations"])
                            incomplete+=sum(len(r["nodes"]) for r in result["incomplete"])
                            manual_failures+=len(result["manual_failures"])
                            unresolved+=len(result["unresolved"])
                            print(json.dumps({"width":args.width,"format":scope or "static","state":state,**result}),flush=True)
                        for dark in (False,True):
                            mode="dark" if dark else "light"
                            page.tap("#t-rhymes")
                            page.fill("#q","forget")
                            page.press("#q","Enter")
                            expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
                            if not page.locator("#filters").evaluate("e=>e.open"):
                                page.tap("#filters summary")
                            page.locator("#night").set_checked(dark)
                            page.locator("#large").check()
                            page.locator(".skip-link").focus()
                            page.evaluate("scrollTo(0,0)")
                            scan(mode+" filters and skip link at page start")
                            page.locator(".skip-link").blur()
                            page.locator("#minl").focus()
                            page.locator("#minl").evaluate("e=>e.scrollIntoView({block:'center'})")
                            scan(mode+" filter targets in view")
                            page.tap("#filters summary")
                            row=page.locator('#results [data-w="regret"]')
                            if row.get_attribute("aria-expanded")!="true":
                                row.tap()
                            expect(page.locator("#results .info")).to_be_visible()
                            scan(mode+" word details")
                            options=page.get_by_role("button",name="Offline data options",exact=True)
                            if options.is_visible():
                                options.tap()
                                expect(page.locator("#devicePanel summary")).to_be_focused()
                                scan(mode+" offline options and keyboard focus")
                                page.tap("#devicePanel summary")
                            page.fill("#q","goooo")
                            page.press("#q","Enter")
                            held=page.get_by_role("button",name="Read as goo",exact=True)
                            expect(held).to_be_visible(timeout=30000)
                            held.focus()
                            scan(mode+" alternate held reading focus")
                            page.press("#q","Escape")
                            page.fill("#q","oran")
                            expect(page.locator('#sug li[data-w="orange"]')).to_be_visible()
                            page.wait_for_function("document.querySelector('#sug').getAnimations({subtree:true}).every(a=>a.playState!=='running')")
                            scan(mode+" autocomplete")
                            page.press("#q","Escape")
                            page.fill("#q","zzzxqv")
                            page.press("#q","Enter")
                            expect(page.locator("#status")).to_contain_text("zzzxqv")
                            scan(mode+" unknown input")
                            page.tap("#t-line")
                            page.tap("#lineSample")
                            expect(page.locator("#lineStatus")).to_contain_text("needs")
                            scan(mode+" line helper")
                            names=page.get_by_role("checkbox",name="Include proper names in endings")
                            names.focus();page.keyboard.press("Space")
                            expect(names).to_be_checked()
                            assert names.locator("xpath=..").bounding_box()["height"]>=44
                            scan(mode+" line helper name-option keyboard focus")
                            names.uncheck()
                            page.tap("#t-pad")
                            page.fill("#pad","seed\nread\nred\nneed\n\ncat\ncap\nmat")
                            expect(page.locator("#scheme")).to_be_visible(timeout=30000)
                            if not page.locator("#combinationBox").evaluate("e=>e.open"):
                                page.tap("#combinationBox summary")
                            expect(page.locator("#combinationList li")).to_have_count(4,timeout=30000)
                            scan(mode+" lyrics and combinations")
                            page.fill("#pad","Cold ice cream melts while I scream")
                            if not page.locator("#internalBox").evaluate("e=>e.open"):
                                page.tap("#internalBox summary")
                            expect(page.locator("#internalList")).to_contain_text("ice cream / i scream")
                            scan(mode+" internal phrase analysis")
                            if not page.locator("#versions").evaluate("e=>e.open"):
                                page.tap("#versions summary")
                            page.tap("#snapshot")
                            scan(mode+" draft history")
                browser.close()
        finally:
            server.shutdown()
    print(json.dumps({"width":args.width,"audited_states":states,
                      "violation_node_appearances":violations,"incomplete_node_appearances":incomplete,"manual_contrast_failures":manual_failures,"unresolved_node_appearances":unresolved}),flush=True)
    # Incomplete automated checks require review, not a false assertion of
    # compliance. Actual violations are an adverse audit result.
    return bool(violations or manual_failures or unresolved)


if __name__=="__main__":
    raise SystemExit(main())
