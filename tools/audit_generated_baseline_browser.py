"""Audit frozen P201 generated cohort in both unmodified pre-review builds."""
import argparse
import functools
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*_):
        pass

def run(site,cohort):
    rows=json.loads(cohort.read_text())["cohort"]
    results=[]
    with ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=str(site))) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as playwright, playwright.chromium.launch() as browser:
                for scope in ("","phone/"):
                    with browser.new_context(service_workers="block",viewport={"width":320,"height":740},has_touch=True) as context:
                        page=context.new_page()
                        page.goto(f"http://127.0.0.1:{server.server_port}/{scope}?w=forget")
                        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
                        context.set_offline(True)
                        metrics=page.evaluate("""async rows=>{
                            const data=soundData(),out=[];
                            for(const row of rows){
                                const info=data.W.info.get(row.word);
                                if(info.conf!=="g2p"||data.verifiedResultWord(row.word)||
                                    JSON.stringify(info.prons.map(p=>p.join(" ")))!==JSON.stringify(row.raw_phones))
                                    throw Error("Baseline changed: "+row.word);
                                const result=await(await fetch("api/rhymes?"+new URLSearchParams({
                                    word:row.word,verified_words:"1",limit:"1"}))).json();
                                if(result.perfect_total!==row.before_verified_perfect_count||
                                    result.confidence!==row.before_query_confidence)
                                    throw Error("Baseline query differs: "+row.word);
                                out.push([row.word,result.perfect_total,result.confidence]);
                            }
                            return out;
                        }""",rows)
                        results.append({"format":scope or "primary","rows":len(metrics),
                            "raw_generated_verified_result_candidates":0,
                            "alias_verified_exact_query_counts":sum(x[1] for x in metrics),
                            "query_results":metrics})
        finally:
            server.shutdown()
    return {"protocol":"Actual unchanged pre-review static site in fresh Chromium contexts, offline after initial dictionary load; fixed cohort raw eligibility and exact verified API query counts.","formats":results}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site",type=Path,required=True)
    parser.add_argument("--cohort",type=Path,default=ROOT/"docs/generated-reading-cohort-p202.json")
    args=parser.parse_args()
    print(json.dumps(run(args.site,args.cohort),indent=2))
