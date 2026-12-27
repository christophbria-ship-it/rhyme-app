"""Independent strict sound-tail oracle covering recorded-pronunciation inventory.

Comparison uses raw dictionary records rather than rhyme candidate indexes or
SoundSearch scoring. Product membership rules are recorded separately. It is
not a claim every dictionary pronunciation is correct or that names are complete.
"""
import argparse,json,threading
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
JS="""async ({queries})=>{
 const {W,verifiedResultWord}=soundData();
 const eligible=(w,r)=>(verifiedResultWord(w)||(r.conf==="dict"&&r.freq>=4.5&&!W.lex.caseOnly.has(w)))&&
   (w.length!==1||["a","i"].includes(w))&&!w.startsWith("'");
 const signature=p=>{
   const lastPrimary=p.findLastIndex(x=>x.endsWith("1")), lastSecondary=p.findLastIndex(x=>x.endsWith("2"));
   const i=lastPrimary>=0?lastPrimary:lastSecondary;
   if(i<0)return null;
   const tail=p.slice(i);
   // Exact end phonemes, plus pattern distinguishing unstressed vowels.
   return tail.map(x=>x.replace(/[012]$/,"")).join(" ")+"/"+tail.filter(x=>/[012]$/.test(x)).map(x=>x.endsWith("0")?"0":"1").join("");
 };
 const index=new Map(), candidates=[];
 for(const [word,record] of W.info){
   if(!eligible(word,record))continue;
   if(record.conf==="dict"&&/^[a-z]{2,}$/.test(word))candidates.push(word);
   for(const ph of record.prons){
     const key=signature(ph);if(!key)continue;
     let set=index.get(key);if(!set)index.set(key,set=new Set());set.add(word);
   }
 }
 const chosen=new Set(["forget","cat","day","read","row","does","orange","silver","purple","month","wolf","banjo","record","present","wind","would"]);
 for(let i=0;chosen.size<queries&&i<candidates.length;i++)chosen.add(candidates[(i*5279)%candidates.length]);
 let expectedRows=0,actualRows=0,duplicateRows=0,errors=[],phoneticErrors=[],mismatched=0,queryReadingDifferences=0,empty=0,checked=0;
 const digest=[];
 for(const q of chosen){
   const raw=W.info.get(q)?.prons;if(!raw||!eligible(q,W.info.get(q)))continue;
   const expected=new Set();
   for(const p of raw)for(const w of index.get(signature(p))||[])if(w!==q)expected.add(w);
   const data=await SoundSearch.run(q,{range:0,kind:"Words"});
   const result=data.rows;
   const rawSet=new Set(raw.map(x=>x.join(" "))), resolvedSet=new Set(data.variants.map(x=>x.join(" ")));
   if(rawSet.size!==resolvedSet.size||[...rawSet].some(k=>!resolvedSet.has(k))){queryReadingDifferences++;continue;}
   checked++;
   const actual=new Set(result.filter(r=>r.strength===100).map(r=>r.word));
   expectedRows+=expected.size;actualRows+=actual.size;
   duplicateRows+=result.length-new Set(result.map(r=>r.word)).size;
   if(!actual.size)empty++;
   const missing=[...expected].filter(w=>!actual.has(w)),extra=[...actual].filter(w=>!expected.has(w));
   if(missing.length||extra.length){mismatched++;if(errors.length<50)errors.push({q,missing:missing.slice(0,30),extra:extra.slice(0,30),expected:expected.size,actual:actual.size});}
   for(const row of result)if(row.strength===100&&signature(row.original)!==signature(row.raw)&&phoneticErrors.length<30)
     phoneticErrors.push({q,word:row.word,original:row.original,raw:row.raw});
   digest.push([q,[...actual].sort()]);
 }
 const bytes=new TextEncoder().encode(JSON.stringify(digest));
 const sha=await crypto.subtle.digest("SHA-256",bytes);
 return {checked,candidates:candidates.length,eligibleKeys:index.size,expectedRows,actualRows,empty,
   duplicateRows,queryReadingDifferences,mismatched,errors,phoneticErrors,
   digest:Array.from(new Uint8Array(sha),b=>b.toString(16).padStart(2,"0")).join("")};
}"""
if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--site",type=Path,default=Path(__file__).resolve().parents[1]/"site")
 p.add_argument("--output",type=Path,required=True);p.add_argument("--queries",type=int,default=5000)
 p.add_argument("--repeats",type=int,default=1);a=p.parse_args();results=[]
 with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(a.site))) as server:
  threading.Thread(target=server.serve_forever,daemon=True).start()
  base=f"http://127.0.0.1:{server.server_port}/"
  with sync_playwright() as pw:
   b=pw.chromium.launch()
   for trial in range(1,a.repeats+1):
    for scope in ("","phone/"):
     with b.new_context(viewport={"width":360,"height":780},has_touch=True) as c:
      page=c.new_page();page.goto(base+scope);page.evaluate("RHYME_READY")
      result=page.evaluate(JS,{"queries":a.queries})
      results.append({"scope":scope or "primary","trial":trial,**result})
      print(scope or "primary",trial,result["checked"],result["mismatched"],result["duplicateRows"],flush=True)
   b.close()
  server.shutdown()
 a.output.write_text(json.dumps(results,indent=2)+"\n")
