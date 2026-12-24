"""Heuristic songwriter-oriented workflow review, not a human user study.

The app uses synthetic text only, no AI generation or external requests.
Every failed outcome is retained. Three fresh contexts per format.
"""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import time
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
DRAFT="[Verse 1]\nI remember the night\nI still see the light"
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

def review(browser,url,scope,i):
    row={"scope":scope or "primary","trial":i,"tasks":[],"external_requests":[],"page_errors":[]}
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True,accept_downloads=True) as ctx:
        page=ctx.new_page()
        page.set_default_timeout(10000)
        page.on("request",lambda req:row["external_requests"].append(req.url) if req.url.startswith(("http:","https:")) and not req.url.startswith(url) else None)
        page.on("pageerror",lambda e:row["page_errors"].append(str(e)))
        page.goto(url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        taps=0; selects=0; fills=0
        def tap(target):
            nonlocal taps
            loc=page.locator(target) if isinstance(target,str) else target
            loc.tap();taps+=1
        def fill(sel,text):
            nonlocal fills
            page.locator(sel).fill(text);fills+=1
        def select(sel,value=None,**kw):
            nonlocal selects
            page.select_option(sel,value,**kw);selects+=1
        def filters():
            if not page.locator("#filters").evaluate("e=>e.open"):tap("#filters summary")
        def search(word):
            fill("#q",word);tap("#go")
            expect(page.locator("#status strong")).to_have_text(word,timeout=30000)
        def record(name,action):
            start=time.perf_counter();a,b,c=taps,selects,fills
            item={"task":name}
            try:
                item["observations"]=action()
                item["passed"]=True
            except Exception as exc:
                item.update(passed=False,error=str(exc))
            item.update(elapsed_ms=round((time.perf_counter()-start)*1000,2),taps=taps-a,selects=selects-b,fills=fills-c)
            row["tasks"].append(item)
        def common():
            tap(page.get_by_role("button",name="30 common rhymes"))
            expect(page.locator("#results .rhyme-row")).to_have_count(30)
            regret=page.locator('#results .w[data-w="regret"]')
            tap(regret)
            expect(page.locator(".senses")).to_contain_text("WordNet",timeout=30000)
            tap('#results .star[data-save="regret"]')
            expect(page.locator("#bankCount")).to_have_text("1")
            return {"first_10":page.locator("#results .w").evaluate_all("els=>els.slice(0,10).map(e=>e.dataset.w)"),
                    "definition":page.locator(".senses").inner_text()[:400]}
        def multi():
            filters()
            select("#match","2")
            search("never met")
            expect(page.locator("#status")).to_have_attribute("data-state","empty")
            select("#match","v3")
            expect(page.locator("#status")).to_contain_text("Last 3 vowels match")
            # The prior common shortlist intentionally restricts to words;
            # follow the visible Full results recovery before evaluating phrases.
            if page.locator('[data-rhyme-view="common"]').get_attribute("aria-pressed")=="true":
                tap(page.get_by_role("button",name="Full results",exact=True))
            target=page.locator('#results .w[data-w="better yet"]')
            tap(target)
            expect(page.locator("#results .info").first).to_contain_text("3 matching ending vowels (EH ER EH)")
            return {"count":page.locator("#results .rhyme-row").count(),
                    "explanation":page.locator("#results .info").first.inner_text()[:500]}
        def related():
            filters()
            select("#match","")
            select("#mode","Related words only")
            search("love")
            expect(page.locator("#results .tier[data-tier='related']")).to_be_visible(timeout=30000)
            top=page.locator("#results .w").evaluate_all("els=>els.slice(0,15).map(e=>e.dataset.w)")
            expect(page.locator('#results .w[data-w="romance"]')).to_be_visible()
            expect(page.locator('#results .w[data-w="affection"]')).to_be_visible()
            expect(page.locator('#results .w[data-w="thus"]')).to_have_count(0)
            select("#mode","Rhymes only")
            expect(page.locator("#results .tier[data-tier='related']")).to_have_count(0)
            return {"first_15_related":top,"separation_verified":True}
        def personal():
            tap("#t-pad");fill("#pad","I need\nI read")
            expect(page.locator("#padSaved")).to_have_text("Saved")
            tap("#t-rhymes");filters();select("#mode","Rhymes only");select("#kind","My lyric lines")
            page.locator("#range").press("Home")
            search("seed")
            expect(page.locator("#results")).to_contain_text("I read")
            tap("#t-pad")
            if not page.locator("#padReadings").evaluate("e=>e.open"):tap("#padReadings summary")
            select("#readingLine","1");select("#readingSound",index=1)
            expect(page.locator("#readingCount")).to_contain_text("1 chosen")
            tap("#t-rhymes")
            expect(page.locator("#results")).not_to_contain_text("I read")
            expect(page.locator("#results")).to_contain_text("I need")
            return {"original_text":"I need\nI read","selected_reading_updates_rhymes":True}
        def line():
            tap("#t-line")
            tap("#lineSample")
            expect(page.locator("#lineStatus")).to_contain_text("needs 3 more syllables",timeout=30000)
            expect(page.locator("#lineOut [data-w]").first).to_be_visible()
            return {"status":page.locator("#lineStatus").inner_text(),
                    "suggestions":page.locator("#lineOut [data-w]").evaluate_all("els=>els.slice(0,10).map(e=>e.dataset.w)"),
                    "previous":page.locator("#prevLine").input_value(),"current":page.locator("#curLine").input_value()}
        def draft_export():
            tap("#t-pad")
            fill("#pad",DRAFT)
            expect(page.locator("#padSaved")).to_have_text("Saved")
            expect(page.locator("#scheme")).to_contain_text("AA")
            with page.expect_download() as download:tap("#padSunoDl")
            assert download.value.path().read_text()==DRAFT
            fill("#pad",DRAFT+"\nChanged")
            tap(page.get_by_role("button",name="Undo edit",exact=True))
            expect(page.locator("#pad")).to_have_value(DRAFT)
            ctx.set_offline(True)
            page.reload()
            if page.locator("body").get_attribute("data-tab")!="pad":tap("#t-pad")
            expect(page.locator("#pad")).to_have_value(DRAFT)
            return {"exact_export":True,"undo_restored":True,"offline_recovery":True}
        for name,action in [("shortlist, word sense and save",common),("strict vs three-vowel phrase",multi),
           ("semantic versus phonetic mode",related),("personal line and selected reading",personal),
           ("line meter and suggestions",line),("sectioned draft, Suno text export and recovery",draft_export)]:
            record(name,action)
    return row

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--site",type=Path,default=ROOT/"site")
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--repeats",type=int,default=3)
    args=p.parse_args()
    rows=[]
    with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(args.site))) as s:
        threading.Thread(target=s.serve_forever,daemon=True).start()
        with sync_playwright() as pw:
            b=pw.chromium.launch()
            for i in range(1,args.repeats+1):
                for scope in ("","phone/"):
                    r=review(b,f"http://127.0.0.1:{s.server_port}/",scope,i)
                    rows.append(r)
                    args.output.write_text(json.dumps(rows,indent=2)+"\n")
                    print(r["scope"],i,[(t["task"],t["passed"]) for t in r["tasks"]],flush=True)
                    for t in r["tasks"]:
                        if not t["passed"]:print(t["error"][:600],flush=True)
            b.close()
        s.shutdown()
if __name__=="__main__":main()
