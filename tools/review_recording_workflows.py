"""Recording-artist text/reading workflow review; browser voices are simulated, no audio."""
import argparse,json,threading,time
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
DRAFT="[Verse]\nI will faaaall\nDown the wall\n[Chorus]\nSay goooodbyeee\nTouch the sky\nLet it goooo\nFalling snow"
class H(SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
def review(browser,url,scope,trial):
    result={"scope":scope or "primary","trial":trial,"tasks":[],"external":[],"errors":[]}
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True,accept_downloads=True) as ctx:
        p=ctx.new_page();p.set_default_timeout(10000)
        p.add_init_script("""window.spoken=[];window.voices=[{lang:'en-US',localService:false},{lang:'fr-FR',localService:true}];
          Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>voices,cancel:()=>{},speak:u=>spoken.push([u.text,u.voice?.lang])}});
          window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};""")
        p.on("request",lambda r:result["external"].append(r.url) if r.url.startswith(("http:","https:")) and not r.url.startswith(url) else None)
        p.on("pageerror",lambda e:result["errors"].append(str(e)))
        p.goto(url+scope+"?w=night");expect(p.locator("#status strong")).to_have_text("night",timeout=30000)
        p.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        def filters():
            if not p.locator("#filters").evaluate("e=>e.open"):p.tap("#filters summary")
        def search(word):
            p.fill("#q",word);p.tap("#go");expect(p.locator("#status strong")).to_have_text(word,timeout=30000)
        def task(name,fn):
            a=time.perf_counter();r={"task":name}
            try:r.update(passed=True,observations=fn())
            except Exception as e:r.update(passed=False,error=str(e))
            r["ms"]=round((time.perf_counter()-a)*1000,2);result["tasks"].append(r)
        def singing():
            filters();p.select_option("#kind","Words");p.locator("#range").fill("0")
            expect(p.locator('#results .w[data-w="time"]')).to_have_count(0)
            p.select_option("#focusSound","Singing")
            expect(p.locator("#status")).to_contain_text("Move toward Creative to show them")
            p.locator("#range").fill("24")
            expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
            # The list is lazily rendered; assess the first visible suggestion
            # and verify the fixed pair separately in the complete result set.
            actual=p.evaluate("async()=>{const r=(await SoundSearch.run('night',{kind:'Words',focus:'Singing',range:24})).rows.find(x=>x.word==='time');return r?.strength}")
            assert actual==86
            p.locator('#results .w').first.tap()
            expect(p.locator("#results .info").first).to_contain_text("not exact rhyme")
            detail=p.locator("#results .info").first.inner_text()[:500]
            p.select_option("#focusSound","End rhyme");p.locator("#range").fill("0")
            expect(p.locator('#results .w[data-w="time"]')).to_have_count(0)
            return {"detail":detail,"default_restored":True}
        def stress():
            search("remix")
            noun=p.locator("#pron option").filter(has_text="Noun · first-syllable stress")
            verb=p.locator("#pron option").filter(has_text="Verb · final-syllable stress")
            expect(noun).to_have_count(1);expect(verb).to_have_count(1)
            p.select_option("#pron",noun.get_attribute("value"))
            expect(p.locator("#pron")).to_have_value(noun.get_attribute("value"))
            return {"noun":noun.inner_text(),"verb":verb.inner_text(),"explicit_selection":True}
        def held():
            search("goooo")
            expect(p.locator("#status")).to_contain_text("Read as go")
            p.get_by_role("button",name="Read as goo",exact=True).tap()
            expect(p.locator("#readAs")).to_have_value("goo")
            expect(p.locator("#q")).to_have_value("goooo")
            p.get_by_role("button",name="Read as go",exact=True).tap()
            expect(p.locator("#readAs")).to_have_value("go")
            return {"original_query":"goooo","selected_readings":["goo","go"]}
        def draft():
            p.tap("#t-pad");p.fill("#pad",DRAFT)
            expect(p.locator("#scheme")).to_contain_text("AABBCC")
            expect(p.locator("#padLines .endw")).to_have_text(["fall","wall","goodbye","sky","go","snow"])
            expect(p.locator("#pad")).to_have_value(DRAFT)
            with p.expect_download() as d:p.tap("#padSunoDl")
            assert d.value.path().read_text()==DRAFT
            return {"exact_original":True,"performed_endings":["fall","wall","goodbye","sky","go","snow"],"exact_export":True}
        def local_voice():
            p.fill("#pad","my light")
            p.tap("#t-rhymes");filters();p.select_option("#kind","My lyric lines");p.select_option("#accent","")
            p.fill("#readAs","");p.locator("#range").fill("0")
            search("night")
            p.locator('[data-w="my light"]').tap()
            hear=p.get_by_role("button",name="Hear line")
            hear.tap();assert p.evaluate("spoken")==[]
            expect(p.locator(".info [role=status]")).to_contain_text("local English voice")
            status=p.locator(".info [role=status]").inner_text()
            p.evaluate("voices.push({lang:'en-GB',localService:true})")
            hear.tap();assert p.evaluate("spoken")==[["my light","en-GB"]]
            expect(p.locator(".info [role=status]")).to_be_empty()
            return {"simulated_only":True,"no_voice_warning":status,"local_mock_dispatch":True}
        def recovery():
            p.tap("#t-pad");p.fill("#pad",DRAFT)
            expect(p.locator("#padSaved")).to_have_text("Saved")
            p.reload()
            if p.locator("body").get_attribute("data-tab")!="pad":p.tap("#t-pad")
            expect(p.locator("#pad")).to_have_value(DRAFT)
            return {"exact_offline_recovery":True}
        for name,fn in [("sustained vowel vs exact",singing),("explicit stress choice",stress),("held spelling alternative",held),("performed text vs original export",draft),("simulated local voice privacy",local_voice),("recording draft recovery",recovery)]:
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
                        if not t["passed"]:print(t["error"][:600],flush=True)
            b.close()
        srv.shutdown()
if __name__=="__main__":main()
