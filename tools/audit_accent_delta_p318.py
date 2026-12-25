"""Capture exact ordered accent reference changes from two real compact builds."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
from threading import Thread
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
def run(before,after):
    evidence=json.loads((ROOT/"docs/accent-vowel-prefilter-p283.json").read_text())
    cases=next(r["rows"] for r in evidence["paired"] if r["trial"]==1 and r["variant"]=="baseline")
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*a):pass
    results={}
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        (root/"before").symlink_to(before.resolve(),target_is_directory=True)
        (root/"after").symlink_to(after.resolve(),target_is_directory=True)
        srv=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=temp))
        Thread(target=srv.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                b=p.chromium.launch()
                for name in ("before","after"):
                    with b.new_context(viewport={"width":360,"height":800},has_touch=True) as c:
                        page=c.new_page()
                        page.goto(f"http://127.0.0.1:{srv.server_port}/{name}/phone/?w=forget")
                        expect(page.locator("#status strong")).to_have_text("forget",timeout=120000)
                        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=120000)
                        c.set_offline(True)
                        results[name]=page.evaluate('''async cases=>{
                          const out=[];
                          for(const row of cases){
                            const r=await SoundSearch.run(row.q,{focus:row.focus,kind:"Words",range:row.range,accent:row.accent});
                            const rows=r.rows.map(x=>[x.word,x.strength,x.score,x.raw,x.adjustedQuery,x.type]);
                            const bytes=new TextEncoder().encode(JSON.stringify(rows));
                            const h=await crypto.subtle.digest("SHA-256",bytes);
                            out.push({rows,digest:[...new Uint8Array(h)].map(x=>x.toString(16).padStart(2,"0")).join("")});
                          }return out;
                        }''',cases)
                b.close()
        finally:srv.shutdown()
    deltas=[]
    for i,(a,b) in enumerate(zip(results["before"],results["after"])):
        if a==b:continue
        aa,bb=a["rows"],b["rows"]
        # Exact row identity, including scoring and actual pronunciation.
        am,bm={r[0]:r for r in aa},{r[0]:r for r in bb}
        words={w for w in am.keys()|bm.keys() if am.get(w)!=bm.get(w)}
        prior=[{"index":i,"row":r} for i,r in enumerate(aa) if r[0] in words]
        current=[{"index":i,"row":r} for i,r in enumerate(bb) if r[0] in words]
        assert [r for r in aa if r[0] not in words]==[r for r in bb if r[0] not in words],(i,"unexplained reorder")
        deltas.append({"index":i,**{k:cases[i][k] for k in ("q","focus","range","accent")},
            "before":len(aa),"after":len(bb),"original_digest":a["digest"],"current_digest":b["digest"],
            "prior_rows":prior,"current_rows":current})
    return deltas
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--before",type=Path,required=True);p.add_argument("--after",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.before,a.after),indent=2))
