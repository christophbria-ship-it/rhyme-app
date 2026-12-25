"""Actual service-worker-controlled serial related searches under a shared paced link."""
import argparse, hashlib, json, threading, time
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

QUERIES=("forget","love","night","time")
PROFILE={"offline":False,"latency":250,"downloadThroughput":65536,
         "uploadThroughput":32768,"connectionType":"cellular3g"}
class Paced(SimpleHTTPRequestHandler):
    def log_message(self,*_): pass
    def end_headers(self):
        self.send_header("Cache-Control","no-store")
        super().end_headers()
    def do_GET(self):
        if self.server.outage:
            with self.server.record_lock:self.server.denied += 1
            self.send_error(503,"Audit link disconnected");return
        super().do_GET()
    def copyfile(self,source,outputfile):
        asset=urlsplit(self.path).path
        if not self.server.measuring or "/data/assoc/" not in asset:
            return super().copyfile(source,outputfile)
        started=time.monotonic();sent=0;problem=None;expected=Path(source.name).stat().st_size
        try:
            while chunk:=source.read(8192):
                if self.server.slow:
                    # One shared physical-link budget, including worker fetches.
                    with self.server.transfer_lock:
                        time.sleep(len(chunk)/65536)
                        outputfile.write(chunk)
                else:
                    outputfile.write(chunk)
                sent+=len(chunk)
        except (BrokenPipeError,ConnectionResetError) as e:
            problem=type(e).__name__
        finally:
            with self.server.record_lock:
                self.server.records.append({"asset":asset.split("/data/assoc/")[-1],"bytes":sent,
                      "expected":expected,"seconds":round(time.monotonic()-started,3),"error":problem})

def trial(site,scope,slow):
    with ThreadingHTTPServer(("127.0.0.1",0),partial(Paced,directory=str(site))) as server:
        server.measuring=False;server.slow=slow;server.records=[];server.outage=False;server.denied=0
        server.transfer_lock=threading.Lock();server.record_lock=threading.Lock()
        threading.Thread(target=server.serve_forever,daemon=True).start()
        base=f"http://127.0.0.1:{server.server_port}/"
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch()
                with browser.new_context(viewport={"width":360,"height":800},has_touch=True,service_workers="allow") as ctx:
                    page=ctx.new_page();external=[];errors=[]
                    ctx.on("request",lambda r:external.append(r.url) if not r.url.startswith(base) else None)
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.goto(base+scope+"?w=forget")
                    expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
                    page.wait_for_function("!!navigator.serviceWorker.controller && !window.SW_REG?.installing",timeout=60000)
                    # Ensure the current page is explicitly controlled, rather than relying on install readiness alone.
                    page.reload();expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
                    page.wait_for_function("!!navigator.serviceWorker.controller")
                    page.locator("#t-pad").tap();draft="Synthetic draft stays local\nA second private line"
                    page.locator("#pad").fill(draft);page.locator("#t-rhymes").tap()
                    session=ctx.new_cdp_session(page)
                    session.send("Network.enable")
                    if slow:session.send("Network.emulateNetworkConditions",PROFILE)
                    report={"scope":scope or "primary","slow":slow,"browser":browser.version,
                            "controller":page.evaluate("navigator.serviceWorker.controller.scriptURL").split("/")[-1],
                            "hint":page.evaluate("({downlink:navigator.connection.downlink,rtt:navigator.connection.rtt,type:navigator.connection.effectiveType})"),
                            "queries":[],"offline_queries":[]}
                    server.measuring=True
                    def search(q,first):
                        t=time.monotonic()
                        if first:page.select_option("#mode","Related words only")
                        else:page.fill("#q",q);page.press("#q","Enter")
                        expect(page.locator("#status strong")).to_have_text(q,timeout=310000)
                        expect(page.locator("#results h2").first).to_have_text("Related words",timeout=310000)
                        expect(page.locator("#status")).not_to_contain_text("unavailable")
                        rows=page.evaluate("""()=>{while(document.querySelector('#results .next'))
                          document.querySelector('#results .next').click();
                          return [...document.querySelectorAll('#results .rhyme-row')].map(r=>[r.value,r.querySelector('.w').dataset.w,r.textContent])}""")
                        assert rows and len({r[1] for r in rows})==len(rows)
                        return {"query":q,"seconds":round(time.monotonic()-t,3),"row_count":len(rows),
                          "digest":hashlib.sha256(json.dumps(rows,ensure_ascii=False).encode()).hexdigest()}
                    for i,q in enumerate(QUERIES):
                        start=len(server.records);r=search(q,i==0)
                        r["transfers"]=server.records[start:]
                        report["queries"].append(r)
                        print(scope or "primary",slow,q,r["seconds"],r["row_count"],len(r["transfers"]),flush=True)
                    # A worker-backed cache must contain the exact integrity-pinned optional bytes.
                    files=sorted({r["asset"] for r in server.records})
                    cache=page.evaluate(r"""async files=>{
                      const scope=navigator.serviceWorker.controller.scriptURL.replace(/sw\.js.*$/,'');
                      const manifest=await (await fetch('offline-files.json')).json();
                      const out={};
                      for(const f of files){
                        const path='data/assoc/'+f,row=manifest.find(x=>x[0]===path);
                        const hit=await caches.match(new URL(path,scope));
                        if(!row||!hit){out[f]=null;continue}
                        const bytes=await hit.arrayBuffer(),hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('');
                        out[f]={expected:row[1],bytes:bytes.byteLength,verified:hash===row[2]};
                      }return out;
                    }""",files)
                    assert files and all(v and v["verified"] and v["expected"]==v["bytes"] for v in cache.values()),cache
                    assert all(not r["error"] and r["bytes"]==r["expected"] for r in server.records)
                    report["cache"]=cache
                    before=len(server.records)
                    server.outage=True
                    ctx.set_offline(True)
                    session.send("Network.emulateNetworkConditions",{**PROFILE,"offline":True})
                    page.reload();expect(page.locator("#status strong")).to_have_text("time",timeout=60000)
                    expect(page.locator("#results h2").first).to_have_text("Related words",timeout=60000)
                    page.wait_for_function("!!navigator.serviceWorker.controller",timeout=30000)
                    report["offline_hint"]=page.evaluate("({online:navigator.onLine,controlled:!!navigator.serviceWorker.controller})")
                    report["uncached_unavailable"]=page.evaluate("""async()=>{try{const r=await fetch('audit-uncached-probe',{cache:'no-store'});return !r.ok}catch(e){return true}}""")
                    report["offline_confirmed"]=report["offline_hint"]["controlled"] and report["uncached_unavailable"]
                    assert report["offline_confirmed"],report["offline_hint"]
                    for q in QUERIES:
                        report["offline_queries"].append(search(q,False))
                    assert len(server.records)==before
                    assert [r["digest"] for r in report["queries"]]==[r["digest"] for r in report["offline_queries"]]
                    page.locator("#t-pad").tap();expect(page.locator("#pad")).to_have_value(draft)
                    report.update(external=external,errors=errors,offline_transfers=len(server.records)-before,server_denied=server.denied)
                    assert not external and not errors,report
                browser.close()
            return report
        finally: server.shutdown()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--site",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--trials",type=int,default=1)
    args=p.parse_args();rows=[]
    for repeat in range(args.trials):
        pair=[]
        for slow in (False,True):
            with ThreadPoolExecutor(max_workers=2) as pool:
                pair.extend(pool.map(lambda scope:trial(args.site,scope,slow),("", "phone/")))
        for a,b in zip(pair[:2],pair[2:]):
            assert [r["digest"] for r in a["queries"]]==[r["digest"] for r in b["queries"]]
            assert a["cache"]==b["cache"]
        rows.extend(pair);args.output.write_text(json.dumps(rows,indent=2)+"\n")
