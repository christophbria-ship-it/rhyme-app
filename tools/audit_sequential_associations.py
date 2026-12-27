"""Measure actual sequential related-mode searches after core startup on slow links.

Chromium CDP throttles page transfers with service workers disabled, avoiding
uncontrolled concurrent precache. Compare complete rendered rows with a fresh
unthrottled context. No remote services or physical-device claim.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
from pathlib import Path
import threading
import time

from playwright.sync_api import sync_playwright, expect

QUERIES=("forget","love","night","time")
PROFILE={"offline":False,"latency":250,"downloadThroughput":65536,
         "uploadThroughput":32768,"connectionType":"cellular3g"}
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*_):pass
    def end_headers(self):
        self.send_header("Cache-Control","no-store")
        super().end_headers()

def trial(site, scope, slow):
    with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(site))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        base=f"http://127.0.0.1:{server.server_port}/"
        with sync_playwright() as p:
            b=p.chromium.launch()
            with b.new_context(viewport={"width":360,"height":800},has_touch=True,
                               service_workers="block") as ctx:
                page=ctx.new_page()
                page.goto(base+scope+"?w=forget")
                expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
                session=ctx.new_cdp_session(page)
                session.send("Network.enable")
                session.send("Network.setCacheDisabled",{"cacheDisabled":True})
                wire={};failed=[];requested={}
                session.on("Network.requestWillBeSent",lambda e:requested.update({e["requestId"]:e["request"]["url"]}))
                session.on("Network.loadingFinished",lambda e:wire.update({e["requestId"]:e["encodedDataLength"]}))
                session.on("Network.loadingFailed",lambda e:failed.append({"url":requested.get(e["requestId"]),"error":e["errorText"]}))
                if slow:session.send("Network.emulateNetworkConditions",PROFILE)
                report={"scope":scope or "primary","slow":slow,"browser":b.version,
                        "connection_hint":page.evaluate("({downlink:navigator.connection.downlink,rtt:navigator.connection.rtt})"),
                        "queries":[]}
                page.locator("#filters summary").tap()
                for i,q in enumerate(QUERIES):
                    initial=set(requested);start=time.monotonic()
                    if i==0:page.select_option("#mode","Related words only")
                    else:
                        page.fill("#q",q);page.press("#q","Enter")
                    expect(page.locator("#status strong")).to_have_text(q,timeout=310000)
                    page.wait_for_function("""()=>document.querySelector('#results .tier[data-tier="related"]')
                         ||document.querySelector('#status').textContent.includes("unavailable")""",timeout=310000)
                    expect(page.locator("#status")).not_to_contain_text("unavailable")
                    expect(page.locator("#results .w").first).to_be_visible()
                    sec=round(time.monotonic()-start,3)
                    rows=page.evaluate("""()=>{while(document.querySelector('#results .next'))
                        document.querySelector('#results .next').click();
                      return [...document.querySelectorAll('#results .rhyme-row')].map(r=>[r.value,r.querySelector('.w').dataset.w,r.textContent])}""")
                    assert rows and len({r[1] for r in rows})==len(rows)
                    transfers=[{"asset":requested[id].split("/data/assoc/")[-1],"bytes":wire.get(id)} for id in requested if id not in initial and "/data/assoc/" in requested[id]]
                    result={"query":q,"seconds":sec,"row_count":len(rows),
                            "digest":hashlib.sha256(json.dumps(rows,ensure_ascii=False).encode()).hexdigest(),
                            "transfers":transfers}
                    report["queries"].append(result)
                    print(scope or "primary",slow,q,sec,len(rows),len(transfers),flush=True)
                report["failures"]=failed
                assert not [x for x in failed if x["url"] and "/data/assoc/" in x["url"]],report
            b.close()
        server.shutdown()
    return report

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    rows=[]
    for slow in (False,True):
        with ThreadPoolExecutor(max_workers=2) as pool:
            rows.extend(pool.map(lambda scope:trial(args.site,scope,slow),("", "phone/")))
        args.output.write_text(json.dumps(rows,indent=2)+"\n")
    for expected,measured in zip(rows[:2],rows[2:]):
        assert [q["digest"] for q in expected["queries"]]==[q["digest"] for q in measured["queries"]]
