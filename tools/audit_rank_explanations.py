"""Verify that displayed point contributions sum to actual ranking points."""
import argparse
import hashlib
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

FIXTURES=[
 ("forget",{"range":0,"kind":"Words"}),
 ("forget",{"range":100}),
 ("forget",{"range":100,"emphasize":True}),
 ("cat",{"range":100}),
 ("cat",{"focus":"Assonance","kind":"Words"}),
 ("cat",{"focus":"Consonance","kind":"Words"}),
 ("cat",{"focus":"Beginning","kind":"Words"}),
 ("cat",{"focus":"First syllable","kind":"Words"}),
 ("warmongering",{"focus":"Vowel echoes","kind":"Words"}),
 ("running",{"focus":"Vowel echoes","accent":"North","kind":"Words"}),
 ("near",{"focus":"Singing","kind":"Words"}),
 ("forget",{"kind":"My lyric lines","lyrics":"I still regret\nLook at the sunset\nBefore the night","range":100}),
 ("love",{"mode":"Rhymes and related words","theme":"related","range":100}),
 ("light",{"genre":"Rap","range":100}),
]
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--site",type=Path,default=Path(__file__).resolve().parents[1]/"site")
 p.add_argument("--output",type=Path,required=True);p.add_argument("--repeats",type=int,default=1);a=p.parse_args()
 report=[]
 with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(a.site))) as srv:
  threading.Thread(target=srv.serve_forever,daemon=True).start()
  base=f"http://127.0.0.1:{srv.server_port}/"
  with sync_playwright() as pw:
   b=pw.chromium.launch()
   for repeat in range(1,a.repeats+1):
    for scope in ("","phone/"):
     with b.new_context(viewport={"width":360,"height":780},has_touch=True) as ctx:
      page=ctx.new_page();page.goto(base+scope);page.evaluate("window.RHYME_READY")
      for term,options in FIXTURES:
       actual=page.evaluate("""async ([term,options])=>{
         const {rows}=await SoundSearch.run(term,options);
         const ranking=typeof SoundSearch.ranking==='function';
         let checked=0,errors=[];
         if(ranking)for(const row of rows){
           if(!row.strength)continue;
           const factors=SoundSearch.ranking(row),total=factors.reduce((a,b)=>a+b[1],0);
           checked++;
           if(Math.abs(total-row.score)>1e-7||!factors.some(([label,points])=>label==='Sound strength'&&points===row.strength))
             errors.push({word:row.word,score:row.score,total});
         }
         return {ranking,checked,errors,rows:rows.map(r=>[r.word,r.strength,r.score,r.type,r.raw,r.shared])};
       }""",[term,options])
       rows=actual.pop("rows")
       report.append({"scope":scope or "primary","trial":repeat,"q":term,"options":options,
                        "count":len(rows),"hash":hashlib.sha256(json.dumps(rows,ensure_ascii=False,separators=(",",":")).encode()).hexdigest(),**actual})
   b.close()
  srv.shutdown()
 a.output.write_text(json.dumps(report,indent=2)+"\n")
 print("cases",len(report),"missing breakdown",sum(not c["ranking"] for c in report),
       "rows reconciled",sum(c["checked"] for c in report),"errors",sum(len(c["errors"]) for c in report))
if __name__=="__main__":main()
