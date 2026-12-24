"""Exercise same-origin, same-path upgrades between local builds.

Pass a build of the exact old revision and a candidate build. Uses synthetic
drafts and mocked browser clipboard; does not access or publish a live site.
"""
import argparse
import hashlib
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright, expect

DRAFT="[Verse]\nI wonder why\nBefore the night\nI still try\nTo find the light"


def version(directory):
    return (directory/"sw.js").read_text().split('const VERSION = "')[1].split('"')[0]


WORKER_VERSION="""async expected=>{
    const deadline=Date.now()+60000;
    while(Date.now()<deadline){
        const current=await new Promise(resolve=>{
            const m=navigator.serviceWorker;
            const timer=setTimeout(()=>{m.removeEventListener('message',done);resolve(null)},500);
            function done(e){if(e.data?.version){clearTimeout(timer);m.removeEventListener('message',done);resolve(e.data.version)}}
            m.addEventListener('message',done);m.controller?.postMessage('version');
        });
        if(current===expected)return current;
        await new Promise(r=>setTimeout(r,200));
    }
    throw Error('Worker version not active: '+expected);
}"""
CACHE_HASH="""async path=>{
    const result=await caches.match(path);
    if(!result?.ok)return null;
    const bytes=await result.arrayBuffer();
    const sha=await crypto.subtle.digest('SHA-256',bytes);
    return Array.from(new Uint8Array(sha),x=>x.toString(16).padStart(2,'0')).join('');
}"""


def experiment(browser, old, new, scope, trial):
    class Handler(SimpleHTTPRequestHandler):
        active=old
        def __init__(self,*a,**kw):
            super().__init__(*a,directory=str(type(self).active),**kw)
        def do_GET(self):
            # Reconstructed old source is built after the candidate, so its
            # local mtime is newer. Prevent an artificial HTTP 304 caused by
            # that reversed timestamp; the deployment itself is new content.
            for header in ("If-Modified-Since","If-None-Match"):
                if header in self.headers:
                    del self.headers[header]
            super().do_GET()
        def end_headers(self):
            self.send_header("Cache-Control","no-store")
            super().end_headers()
        def log_message(self,*a):
            pass
    result={"scope":scope or "root","trial":trial,"old_version":version(old/scope),
            "new_version":version(new/scope),"steps":[],"page_errors":[]}
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        origin=f"http://127.0.0.1:{server.server_port}/"
        base=origin+scope
        with browser.new_context(viewport={"width":360,"height":780},has_touch=True) as context:
            p=context.new_page()
            p.on("pageerror",lambda e:result["page_errors"].append(str(e)))
            p.add_init_script("""Object.defineProperty(navigator,'clipboard',{configurable:true,value:{
                writeText:async text=>{window.copiedText=text}
            }});""")
            def check(name,fn):
                print(scope or "root",trial,name,flush=True)
                try:
                    fn()
                    result["steps"].append({"step":name,"ok":True})
                    print("PASS",flush=True)
                except Exception as e:
                    data={"step":name,"ok":False,"error":str(e)}
                    if not p.is_closed():
                        try:
                            data["workers"]=p.evaluate("""async()=>{
                                const r=await navigator.serviceWorker.getRegistration();
                                return {caches:await caches.keys(),active:r?.active?.state,waiting:r?.waiting?.state,installing:r?.installing?.state};
                            }""")
                        except Exception:
                            pass
                    result["steps"].append(data)
                    print("FAIL",str(e),flush=True)
                    raise
            def seed():
                p.goto(base+"?w=forget")
                expect(p.locator("#status strong")).to_have_text("forget",timeout=30000)
                p.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
                p.evaluate(WORKER_VERSION,result["old_version"])
                word=p.locator('#results .w[data-w="regret"]')
                word.tap()
                expect(word.locator("..").get_by_role("link",name="WordNet 3.0 · Princeton University")).to_be_visible(timeout=30000)
                p.locator('#results .star[data-save="regret"]').tap()
                expect(p.locator("#bankCount")).to_have_text("1")
                p.wait_for_function("""async path=>!!await caches.match(path)""",arg=base+"data/definitions/r.json")
                result["definition_before"]=p.evaluate(CACHE_HASH,base+"data/definitions/r.json")
                assert result["definition_before"]==hashlib.sha256((old/scope/"data/definitions/r.json").read_bytes()).hexdigest()
                p.locator("#t-pad").tap()
                p.locator("#pad").fill(DRAFT)
                expect(p.locator("#padSaved")).to_have_text("Saved")
                p.locator("#versions summary").tap()
                p.locator("#snapshot").tap()
                expect(p.locator("#versions [role=status]")).to_have_text("Version saved.")
            def check_copy_and_draft():
                p.locator("#t-pad").tap()
                expect(p.locator("#pad")).to_have_value(DRAFT)
                p.locator("#padSuno").tap()
                expect(p.locator("#padSaved")).to_have_text("Suno copy")
                assert p.evaluate("window.copiedText")==DRAFT
                expect(p.locator("#padBankCount")).to_have_text("1")
            def offline_old():
                context.set_offline(True)
                p.reload()
                check_copy_and_draft()
                p.locator("#t-rhymes").tap()
                expect(p.locator("#status strong")).to_have_text("forget",timeout=30000)
                p.locator("#t-pad").tap()
                expect(p.locator("#pad")).to_have_value(DRAFT)
            def upgrade():
                context.set_offline(False)
                Handler.active=new
                p.evaluate("navigator.serviceWorker.getRegistration().then(r=>r.update())")
                p.evaluate(WORKER_VERSION,result["new_version"])
                old_cache=("phone-rhymer-" if scope else "rhymer-")+result["old_version"]
                p.wait_for_function("async n=>!(await caches.keys()).includes(n)",arg=old_cache,timeout=60000)
                result["definition_after"]=p.evaluate(CACHE_HASH,base+"data/definitions/r.json")
                result["expected_definition"]=hashlib.sha256((new/scope/"data/definitions/r.json").read_bytes()).hexdigest()
                assert result["definition_after"]==result["expected_definition"],"Verified cached definition was not retained"
            def offline_new():
                context.set_offline(True)
                p.reload()
                p.evaluate(WORKER_VERSION,result["new_version"])
                check_copy_and_draft()
                expect(p.locator("#versions details summary").first).to_contain_text("Saved")
                p.locator("#t-rhymes").tap()
                expect(p.locator("#status strong")).to_have_text("forget",timeout=30000)
                word=p.locator('#results .w[data-w="regret"]')
                expect(word).to_be_visible(timeout=30000)
                if word.get_attribute("aria-expanded")!="true":word.tap()
                expect(word.locator("..").get_by_role("link",name="WordNet 3.0 · Princeton University")).to_be_visible(timeout=30000)
                expect(p.locator('#results .star[data-save="regret"]')).to_have_attribute("aria-pressed","true")
                assert not result["page_errors"],result["page_errors"]
            try:
                check("seed old browser state",seed)
                check("old offline reload and Suno copy",offline_old)
                check("activate same-origin candidate",upgrade)
                check("candidate offline draft, bank, history, definition and Suno copy",offline_new)
            except Exception:
                pass
        server.shutdown()
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--old",type=Path,required=True)
    p.add_argument("--new",type=Path,default=Path(__file__).resolve().parents[1]/"site")
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--repeats",type=int,default=1)
    a=p.parse_args()
    with sync_playwright() as pw:
        b=pw.chromium.launch()
        results=[experiment(b,a.old.resolve(),a.new.resolve(),scope,i)
                 for i in range(1,a.repeats+1) for scope in ("","phone/")]
        b.close()
    a.output.write_text(json.dumps(results,indent=2)+"\n")
    for r in results:
        print(r["scope"],r["trial"],[(s["step"],s["ok"]) for s in r["steps"]],flush=True)
    if any(len(r["steps"])!=4 or not all(s["ok"] for s in r["steps"]) for r in results):
        raise SystemExit(1)
