"""Inspect actual does/row pronunciation controls and ranked sets, offline.

Labels and fixed source readings are not judgments from human writers.
Capture default and each explicit reading without changing rankings.
"""
import argparse
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading

from playwright.sync_api import sync_playwright,expect
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*_):pass

def run(site):
    reports=[]
    with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(site))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        url=f"http://127.0.0.1:{server.server_port}/"
        with sync_playwright() as pw:
            b=pw.chromium.launch()
            for scope in ("","phone/"):
                with b.new_context(viewport={"width":320,"height":780},has_touch=True) as c:
                    p=c.new_page()
                    p.goto(url+scope+"?w=does")
                    expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
                    p.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
                    c.set_offline(True)
                    p.locator("#filters summary").tap()
                    p.select_option("#kind","Words")
                    p.locator("#range").press("Home")
                    cases=[]
                    for query in ("does","row","she does","bucks and does","a noisy row"):
                        p.fill("#q",query);p.press("#q","Enter")
                        expect(p.locator("#status strong")).to_have_text(query,timeout=30000)
                        if not p.locator("#filters").evaluate("e=>e.open"):p.locator("#filters summary").tap()
                        options=p.locator("#pron option").evaluate_all("es=>es.map(e=>[e.value,e.textContent])")
                        results=p.evaluate("""async ([q,opts])=>{
                            const out=[];
                            for(const [pron] of opts){
                                const data=await SoundSearch.run(q,{range:0,kind:"Words",pron});
                                const rows=data.rows.map(r=>[r.word,r.strength,r.score,r.adjustedQuery.join(" ")]);
                                out.push({pron,rows});
                            }
                            return out;
                        }""",[query,options])
                        cases.append({"query":query,"options":options,"selections":[
                            {"pron":r["pron"],"count":len(r["rows"]),"top15":r["rows"][:15],
                             "reading_counts":{v:sum(row[3]==v for row in r["rows"]) for v in sorted({row[3] for row in r["rows"]})},
                             "digest":hashlib.sha256(json.dumps(r["rows"],ensure_ascii=False).encode()).hexdigest()} for r in results]})
                    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
                    reports.append({"scope":scope or "primary","cases":cases})
            b.close()
        server.shutdown()
    return reports

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--site",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    a.output.write_text(json.dumps(run(a.site),ensure_ascii=False,indent=2)+"\n")
