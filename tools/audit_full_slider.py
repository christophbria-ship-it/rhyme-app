"""Audit integer slider positions against the wide result set, not human perception."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
CASES=[
    ("orange",{"focus":"End rhyme","kind":"Words"}),
    ("river",{"focus":"End rhyme","kind":"Words"}),
    ("forget",{"focus":"Vowel echoes","kind":"Words"}),
    ("read",{"focus":"End rhyme","kind":"Words","accent":"Flap"}),
    ("cat",{"focus":"Assonance","kind":"Words","accent":"PinPen"}),
    ("night",{"focus":"End rhyme","kind":"My lyric lines","lyrics":"I felt all right\nNothing left to hide\nWe lost the fight\nIt is a distant light\nI hear your voice\nNo place is safe\nIt hurt inside\nWe will not wait","emphasize":True})
]
JS='''async cases=>{
  const result=[];
  for(const [word,options] of cases){
    const all=(await SoundSearch.run(word,{...options,range:100,mode:"Rhymes only"})).rows;
    const rows=[], anomalies=[];
    for(let range=0;range<=100;range++){
      const got=(await SoundSearch.run(word,{...options,range,mode:"Rhymes only"})).rows;
      const expected=options.focus==="End rhyme"?all.filter(x=>x.strength>=100-range):all;
      const before=new Map(expected.map(x=>[x.word,x.strength]));
      const after=new Map(got.map(x=>[x.word,x.strength]));
      const missing=[...before].filter(([w])=>!after.has(w));
      const extra=[...after].filter(([w])=>!before.has(w));
      const changed=[...after].filter(([w,s])=>before.has(w)&&before.get(w)!==s).map(([w,s])=>[w,before.get(w),s]);
      if(missing.length||extra.length||changed.length||after.size!==got.length)
        anomalies.push({range,missing,extra,changed,duplicates:got.length-after.size});
      rows.push({range,count:got.length,expected:expected.length});
    }
    result.push({word,options,all_count:all.length,rows,anomalies});
  }
  return result
}'''
def run(site):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*a):pass
    srv=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(site)))
    Thread(target=srv.serve_forever,daemon=True).start()
    result={}
    try:
        with sync_playwright() as p:
            b=p.chromium.launch()
            for scope in ("","phone/"):
                with b.new_context(viewport={"width":360,"height":800},has_touch=True) as c:
                    page=c.new_page();page.goto(f"http://127.0.0.1:{srv.server_port}/{scope}?w=forget")
                    expect(page.locator("#status strong")).to_have_text("forget",timeout=120000)
                    page.wait_for_function("!!navigator.serviceWorker.controller",timeout=120000)
                    c.set_offline(True)
                    result[scope or "primary"]=[]
                    for case in CASES:
                        r=page.evaluate(JS,[case])[0]
                        result[scope or "primary"].append(r)
                        print(scope or "primary",case[0],r["all_count"],len(r["anomalies"]),file=__import__("sys").stderr,flush=True)
            b.close()
    finally:srv.shutdown()
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--site",type=Path,default=ROOT/"site")
    a=p.parse_args();print(json.dumps(run(a.site.resolve()),indent=2))
