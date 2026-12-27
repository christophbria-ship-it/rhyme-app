"""Compare existing analysis and local long-draft timing before/after coverage metrics."""
import argparse
import functools
import json
import os
import statistics
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]


def audit(before, after, compare_metrics=False):
    cases=json.loads((ROOT/"docs/rhyme-metrics-p293-legacy.json").read_text())
    inputs=[{k:v for k,v in case.items() if k not in ("density","legacy_sha256")} for case in cases]
    long="\n".join(("cat dog hat log","the night is bright","I see the day and find a way","walking talking")*(86))[:]
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_):
            pass
    captures=[]
    with tempfile.TemporaryDirectory() as t:
        os.symlink(before.resolve(),Path(t)/"before")
        os.symlink(after.resolve(),Path(t)/"after")
        server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=t))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for scope in ("","phone/"):
                    for trial in range(3):
                        pair={}
                        for version in (("before","after") if trial%2==0 else ("after","before")):
                            with browser.new_context(viewport={"width":320,"height":740},service_workers="block") as context:
                                page=context.new_page()
                                page.goto(f"http://127.0.0.1:{server.server_address[1]}/{version}/{scope}?w=forget")
                                page.wait_for_function("document.querySelector('#status')?.dataset.state==='done'")
                                data=page.evaluate("""async ({cases,long})=>{
                                  async function analyze(payload){
                                    const res=await fetch('api/analyze',{method:'POST',body:JSON.stringify(payload)});
                                    if(!res.ok)throw Error('analysis '+res.status);return await res.json();
                                  }
                                  const outputs=[];for(const c of cases)outputs.push(await analyze(c));
                                  const warm=await analyze({text:long}),times=[];
                                  for(let i=0;i<5;i++){const start=performance.now();const r=await analyze({text:long});
                                    times.push(performance.now()-start);if(JSON.stringify(r)!==JSON.stringify(warm))throw Error('nondeterministic analysis')}
                                  return {outputs,long: warm,times};
                                }""",{"cases":inputs,"long":long})
                                pair[version]=data
                        for old,new in zip(pair["before"]["outputs"],pair["after"]["outputs"]):
                            if (new if compare_metrics else {k:v for k,v in new.items() if k not in ("rhyme_coverage","rhyme_length_distribution")})!=old:
                                raise AssertionError("Legacy short-pad analysis changed")
                        a=pair["after"]["long"];b=pair["before"]["long"]
                        if (a if compare_metrics else {k:v for k,v in a.items() if k not in ("rhyme_coverage","rhyme_length_distribution")})!=b:
                            raise AssertionError("Legacy long-pad analysis changed")
                        cov=a["rhyme_coverage"]
                        if not 0<=cov["matched_syllables"]<=cov["verified_syllables"]:
                            raise AssertionError("Invalid coverage range")
                        captures.append({"format":scope or "primary","trial":trial+1,
                            "exact_short":len(inputs),"exact_long":True,"lines":a["total_lines"],
                            "before_ms":pair["before"]["times"],"after_ms":pair["after"]["times"],
                            "coverage":cov,"length_distribution":a["rhyme_length_distribution"]})
                        print(scope or "primary",trial+1,statistics.median(pair["before"]["times"]),statistics.median(pair["after"]["times"]),flush=True)
                browser.close()
        finally:
            server.shutdown();thread.join()
    return {"paired":captures,"compare_metrics":compare_metrics,"protocol":"Three alternating before/after fresh contexts per format, 32 exact legacy short results and 344-line long result per pair; five warmed local API analysis calls; no physical hardware/audio claim."}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--before",type=Path,required=True)
    p.add_argument("--after",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--compare-metrics",action="store_true")
    a=p.parse_args()
    a.output.write_text(json.dumps(audit(a.before,a.after,a.compare_metrics),indent=2)+"\n")
