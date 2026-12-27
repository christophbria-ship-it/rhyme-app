"""First-use heuristic inspection of the actual mobile app, not a novice panel."""
import argparse,json,threading,time
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
class H(SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
def review(browser,url,scope,trial):
    result={"scope":scope or "primary","trial":trial,"tasks":[],"external":[],"errors":[]}
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True,permissions=["clipboard-read","clipboard-write"]) as ctx:
        p=ctx.new_page();p.set_default_timeout(10000)
        p.on("request",lambda r:result["external"].append(r.url) if r.url.startswith(("http:","https:")) and not r.url.startswith(url) else None)
        p.on("pageerror",lambda e:result["errors"].append(str(e)))
        start=time.perf_counter();p.goto(url+scope)
        expect(p.locator("#q")).to_be_visible()
        result["first_input_visible_ms"]=round((time.perf_counter()-start)*1000,2)
        p.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        def query(word):
            p.fill("#q",word);p.tap("#go")
            expect(p.locator("#status strong")).to_have_text(word,timeout=30000)
        def task(name,fn):
            t=time.perf_counter();row={"task":name}
            try:row.update(passed=True,observations=fn())
            except Exception as e:row.update(passed=False,error=str(e))
            row["ms"]=round((time.perf_counter()-t)*1000,2);result["tasks"].append(row)
        def landing():
            expect(p.locator("#q")).to_have_value("")
            expect(p.locator("#go")).to_be_visible()
            expect(p.locator("#mode")).to_have_value("Rhymes only")
            assert not p.locator("#filters").evaluate("e=>e.open")
            expect(p.locator("#themeToggle")).not_to_be_checked()
            expect(p.locator("#meaningMode")).not_to_be_checked()
            p.tap("#go")
            expect(p.locator("#status")).to_contain_text("Please enter a word")
            return {"placeholder":p.locator("#q").get_attribute("placeholder"),
                    "default_mode":"Rhymes only","settings_collapsed":True,"blank_hint":p.locator("#status").inner_text()}
        def typo():
            query("fogret")
            fix=p.get_by_role("button",name="Replace fogret with forget in search",exact=True)
            expect(fix).to_be_visible(timeout=30000)
            expect(p.locator("#q")).to_have_value("fogret")
            fix.tap()
            expect(p.locator("#q")).to_have_value("forget")
            expect(p.locator("#status strong")).to_have_text("forget",timeout=30000)
            expect(p.locator('#results [data-w="regret"]')).to_be_visible()
            return {"manual_correction":True,"visible_tiers":p.locator("#results h2").all_text_contents()}
        def meaning_copy():
            regret=p.locator('#results .w[data-w="regret"]')
            regret.tap()
            expect(p.locator(".senses")).to_contain_text("WordNet unavailable",timeout=30000)
            hint=p.locator(".senses").inner_text()
            p.get_by_role("button",name="Offline data options",exact=True).tap()
            assert p.locator("#devicePanel").evaluate("e=>e.open")
            expect(p.locator("#pack")).to_be_visible()
            ctx.set_offline(False)
            p.get_by_role("button",name="Retry definition",exact=True).tap()
            expect(p.locator(".senses")).to_contain_text("sadness associated",timeout=30000)
            ctx.set_offline(True)
            p.get_by_role("button",name="Copy regret",exact=True).tap()
            p.wait_for_function("async()=>await navigator.clipboard.readText()==='regret'")
            p.locator('#results .star[data-save="regret"]').tap()
            expect(p.locator("#bankCount")).to_have_text("1")
            return {"copied":"regret","initial_missing_offline":hint,"recovered":True,"local_meaning":p.locator(".senses").inner_text()[:250],"saved":True}
        def explore():
            query("wonderful")
            expect(p.locator("#exploreSounds")).to_be_visible(timeout=30000)
            assert p.locator("#range").input_value()=="24"
            p.tap("#exploreSounds")
            expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
            expect(p.locator(".tier[data-tier=perfect]")).to_have_count(0)
            assert p.locator("#range").input_value()=="100"
            top=p.locator("#results .w").first;top.tap()
            return {"control":"Explore looser matches","range":"24→100","detail":p.locator("#results .info").first.inner_text()[:500]}
        def helper():
            p.tap("#t-line");p.tap("#lineGo")
            expect(p.locator("#lineStatus")).to_contain_text("Write the line you want to rhyme with first")
            p.tap("#lineSample")
            expect(p.locator("#lineStatus")).to_contain_text("needs 3 more syllables",timeout=30000)
            expect(p.locator("#lineOut [data-w]").first).to_be_visible()
            return {"blank_recovery":True,"sample_status":p.locator("#lineStatus").inner_text()}
        def draft():
            p.tap("#t-pad");pad=p.locator("#pad")
            expect(pad).to_be_visible()
            expect(pad).to_have_value("")
            p.fill("#pad","I see the light\nI wait at night")
            expect(p.locator("#padSaved")).to_have_text("Saved")
            expect(p.locator("#scheme")).to_contain_text("AA")
            p.tap("#padCopy")
            p.wait_for_function("async()=>await navigator.clipboard.readText()==='I see the light\\nI wait at night'")
            p.reload()
            if p.locator("body").get_attribute("data-tab")!="pad":p.tap("#t-pad")
            expect(pad).to_have_value("I see the light\nI wait at night")
            return {"editor_visible":True,"copy_and_offline_restore":True}
        for name,fn in [("first use and blank recovery",landing),("correct misspelling",typo),("local meaning and copy/save",meaning_copy),
                        ("manual looser search",explore),("empty Line helper and sample",helper),("first draft and local recovery",draft)]:
            task(name,fn)
    return result
def main():
    a=argparse.ArgumentParser();a.add_argument("--site",type=Path,default=ROOT/"site");a.add_argument("--output",type=Path,required=True);a.add_argument("--repeats",type=int,default=3);args=a.parse_args()
    rows=[]
    with ThreadingHTTPServer(("127.0.0.1",0),partial(H,directory=str(args.site))) as srv:
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        with sync_playwright() as pw:
            b=pw.chromium.launch()
            for i in range(1,args.repeats+1):
                for scope in ("","phone/"):
                    r=review(b,f"http://127.0.0.1:{srv.server_port}/",scope,i);rows.append(r)
                    args.output.write_text(json.dumps(rows,indent=2)+"\n")
                    print(r["scope"],i,[(t["task"],t["passed"]) for t in r["tasks"]],flush=True)
                    for t in r["tasks"]:
                        if not t["passed"]:print(t["error"][:500],flush=True)
            b.close()
        srv.shutdown()
if __name__=="__main__":main()
