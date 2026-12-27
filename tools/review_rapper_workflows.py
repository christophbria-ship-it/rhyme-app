"""Rapper-focused interactive review; synthetic text, no performed audio or human panel."""
import argparse,json,threading,time
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
CALL="[Verse]\n[Voice A]\nI wait for light\n[Voice B]\nI hear the rain\n[Voice A]\nI search at night\n[Voice B]\nI feel the strain"
INTERNAL="Cold ice cream melts while I scream in the gloom\nThat vibration sounds like vie bray shun in the room\nI read while an eye red with dust looks on"
BROKEN="I saw the king-\ndom on the rise\nI heard a wing\n\nWe watch the cat\nnip growing wild\nI wear a hat"
class H(SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
def run(browser,url,scope,trial):
    result={"scope":scope or"primary","trial":trial,"tasks":[],"external":[],"errors":[]}
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True,accept_downloads=True) as ctx:
        p=ctx.new_page();p.set_default_timeout(10000)
        p.on("request",lambda r:result["external"].append(r.url) if r.url.startswith(("http:","https:")) and not r.url.startswith(url) else None)
        p.on("pageerror",lambda e:result["errors"].append(str(e)))
        p.goto(url+scope+"?w=cold");expect(p.locator("#status strong")).to_have_text("cold",timeout=30000)
        p.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        def filters():
            if not p.locator("#filters").evaluate("e=>e.open"):p.tap("#filters summary")
        def search(word):
            p.fill("#q",word);p.tap("#go");expect(p.locator("#status strong")).to_have_text(word,timeout=30000)
        def task(name,fn):
            entry={"task":name};start=time.perf_counter()
            try:entry.update(passed=True,observations=fn())
            except Exception as e:entry.update(passed=False,error=str(e))
            entry["ms"]=round((time.perf_counter()-start)*1000,2);result["tasks"].append(entry)
        def rap():
            filters();p.select_option("#kind","Words");p.locator("#range").fill("0")
            expect(p.locator('#results .w[data-w="goal"]')).to_have_count(0)
            p.select_option("#accent","Rap")
            p.locator('#results .w[data-w="goal"]').tap()
            box=p.locator("#results .info").first
            expect(box).to_contain_text("Adjusted search")
            detail=box.inner_text()[:600]
            p.select_option("#accent","")
            expect(p.locator('#results .w[data-w="goal"]')).to_have_count(0)
            return {"opt_in_and_default":True,"detail":detail}
        def compound():
            filters();p.select_option("#classification","Cross-word");search("a loan")
            p.locator('#results .w[data-w="alone"]').tap()
            expect(p.locator("#results .info").first).to_contain_text("2 syllables match across words in your search")
            detail=p.locator("#results .info").first.inner_text()[:500]
            p.select_option("#classification","");p.select_option("#kind","My lyric lines")
            return {"detail":detail}
        def internal():
            p.tap("#t-pad");p.fill("#pad",INTERNAL)
            if not p.locator("#internalBox").evaluate("e=>e.open"):p.tap("#internalBox summary")
            expect(p.locator("#internalList")).to_contain_text("ice cream / i scream")
            expect(p.locator("#internalList")).to_contain_text("3 matching syllables")
            expect(p.locator("#internalList")).to_contain_text("i read / eye red")
            details=p.locator("#internalList").inner_text()[:600]
            if not p.locator("#padReadings").evaluate("e=>e.open"):p.tap("#padReadings summary")
            p.select_option("#readingLine","2");p.select_option("#readingWord","1")
            p.select_option("#readingSound",value='{"norm":"read","phones":"R IY1 D"}')
            expect(p.locator("#internalList")).not_to_contain_text("i read / eye red")
            expect(p.locator("#pad")).to_have_value(INTERNAL)
            return {"details":details,"chosen_reading_changes_internal_match_only":True}
        def broken():
            p.fill("#pad",BROKEN)
            if not p.locator("#beats").evaluate("e=>e.open"):p.tap("#beats summary")
            expect(p.locator("#beats .links")).to_contain_text("Broken rhyme on lines 1–2")
            expect(p.locator("#beats .links")).to_contain_text("Possible broken rhyme on lines 5–6")
            expect(p.locator("#pad")).to_have_value(BROKEN)
            return {"details":p.locator("#beats .links").inner_text()[:700]}
        def unknown():
            p.fill("#pad","zzqxnight\nlight")
            expect(p.locator("#scheme")).to_have_text("Scheme AB")
            expect(p.locator("#beats")).to_contain_text("? Unknown stress")
            expect(p.locator("#density")).to_contain_text("0.00")
            return {"scheme":p.locator("#scheme").inner_text(),"density":p.locator("#density").inner_text()}
        def voices():
            p.fill("#pad",CALL);p.fill("#padPlan","ABAB")
            expect(p.locator("#scheme")).to_contain_text("ABAB")
            expect(p.locator("#padSaved")).to_have_text("Saved")
            with p.expect_download() as d:p.tap("#padSunoDl")
            assert d.value.path().read_text()==CALL
            p.reload()
            if p.locator("body").get_attribute("data-tab")!="pad":p.tap("#t-pad")
            expect(p.locator("#pad")).to_have_value(CALL)
            return {"scheme":"ABAB","exact_voice_tags_export":True,"offline_recovery":True}
        for name,fn in [("optional rapped reductions",rap),("cross-word compound",compound),("internal multisyllabic and selected reading",internal),("marked and possible broken rhymes",broken),("unknown sound and cadence",unknown),("call-response sections and export",voices)]:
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
                    r=run(b,f"http://127.0.0.1:{srv.server_port}/",scope,i);rows.append(r)
                    args.output.write_text(json.dumps(rows,indent=2)+"\n")
                    print(r["scope"],i,[(t["task"],t["passed"]) for t in r["tasks"]],flush=True)
                    for t in r["tasks"]:
                        if not t["passed"]:print(t["error"][:600],flush=True)
            b.close()
        srv.shutdown()
if __name__=="__main__":main()
