"""Profile retained Chromium renderer memory after GC, not Android process RSS.

The fixed cohort exercises actual rendered searches, local API search caches
and related/ranking features. Record exact output hashes as a parity gate.
Run sequentially with no other CPU-heavy local activity.
"""
import argparse
from contextlib import ExitStack
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
WORDS = """forget night light fire heart glow love me you time day life away go home alone free sky cold fall down back over broken feeling sorrow believe again beginning end friend rain fear stay make take dream sound ground round world word name same pain run sun fun one done soul mind kind find blind lost cost frost clear near dear tear air care fair chair stare""".split()
RELATED = "forget night love heart time day life away home alone free sky cold fall down back over broken feeling sorrow".split()
class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args): pass

def exercise(browser, url, scope, iteration):
    result={"scope":scope or "primary","iteration":iteration,"samples":[],"api":[],"errors":[]}
    with browser.new_context(viewport={"width":360,"height":780},has_touch=True) as ctx:
        page=ctx.new_page()
        page.on("pageerror",lambda e:result["errors"].append(str(e)))
        cdp=ctx.new_cdp_session(page)
        def heap(label):
            cdp.send("HeapProfiler.collectGarbage")
            info=cdp.send("Runtime.getHeapUsage")
            dom=cdp.send("Memory.getDOMCounters")
            result["samples"].append({"phase":label,**info,**dom})
        page.goto(url+scope+"?w=night")
        expect(page.locator("#status strong")).to_have_text("night",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        heap("initial")
        def api(kind, word):
            data=page.evaluate("""async ({kind,w})=>{
              const before=performance.now();
              let res;
              if(kind==='rank'){
                res=await fetch('api/rank_lines',{method:'POST',body:JSON.stringify({line:'I remember '+w,lines:['I remember '+w,'I remember the night','Let it go','I feel the light','I will forget']})});
              }else res=await fetch('api/'+kind+'?word='+encodeURIComponent(w)+'&limit=50&phrases=50');
              const json=await res.json(), elapsed=performance.now()-before;
              const canonical=JSON.stringify(json,(k,v)=>['ms','time_ms','elapsed_ms','took_ms'].includes(k)?undefined:v);
              const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical));
              return {status:res.status,hash:[...new Uint8Array(bytes)].map(x=>x.toString(16).padStart(2,'0')).join(''),ms:elapsed};
            }""",{"kind":kind,"w":word})
            result["api"].append({"kind":kind,"word":word,**data})
            if data["status"]!=200: raise RuntimeError(f"{kind} {word}: {data}")
        for i,w in enumerate(WORDS,1):
            api("rhymes",w)
            if i in (16,32,48,len(WORDS)): heap(f"rhymes-{i}")
        for i,w in enumerate(RELATED,1):
            api("related",w)
            api("rank",w)
            if i in (5,10,20):heap(f"related-rank-{i}")
        for w in WORDS[:16]: api("rhymes",w)
        heap("repeat-first-16")
        # Actual long draft edit and recovery, no external AI call.
        page.tap("#t-pad")
        draft="\n".join("I remember the night" if i%2 else "I see the light" for i in range(100))
        page.fill("#pad",draft)
        expect(page.locator("#padLines li")).to_have_count(100,timeout=30000)
        heap("long-draft")
        page.fill("#pad","I see the light")
        expect(page.locator("#padLines li")).to_have_count(1,timeout=30000)
        heap("short-draft")
        ctx.set_offline(True)
        page.reload()
        if page.locator("body").get_attribute("data-tab")!="pad": page.tap("#t-pad")
        expect(page.locator("#pad")).to_be_visible()
        expect(page.locator("#pad")).to_have_value("I see the light")
        expect(page.locator("#padLines li")).to_have_count(1,timeout=30000)
        heap("offline-reload")
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--site",type=Path,default=ROOT/"site")
    p.add_argument("--baseline",type=Path)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--repeats",type=int,default=3)
    args=p.parse_args()
    rows=[]
    with ExitStack() as stack:
        paths={"candidate":args.site}
        if args.baseline:paths["baseline"]=args.baseline
        servers={}
        for version,path in paths.items():
            srv=stack.enter_context(ThreadingHTTPServer(("127.0.0.1",0),partial(QuietHandler,directory=str(path))))
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            servers[version]=srv
        with sync_playwright() as pw:
            b=pw.chromium.launch()
            for i in range(1,args.repeats+1):
                for scope in ("","phone/"):
                    order=list(servers)
                    if (i+(scope=="phone/"))%2==1:order.reverse()
                    for version in order:
                        srv=servers[version]
                        row=exercise(b,f"http://127.0.0.1:{srv.server_port}/",scope,i)
                        row["version"]=version
                        rows.append(row)
                        args.output.write_text(json.dumps({"words":WORDS,"related":RELATED,"cases":rows},indent=2)+"\n")
                        print(row["version"],row["scope"],i,[(x["phase"],round(x["usedSize"]/1048576,2)) for x in row["samples"]],flush=True)
            b.close()
        for srv in servers.values():srv.shutdown()

if __name__=="__main__":main()
