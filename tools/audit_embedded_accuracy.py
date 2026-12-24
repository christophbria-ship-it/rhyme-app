"""Compare embedded phonetic search against an independent adjusted full scan."""
import argparse,json,threading
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
FIXTURES=[("pin","PinPen"),("book","North"),("cot","Merged"),("good","North"),
          ("odd","Nonrhotic"),("bid","Flap"),("win","Sung"),("last","Cluster"),
          ("win","Rap"),("cat",""),("see",""),("hm","Nonrhotic")]
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
JS="""async fixtures=>{
 const {W,verifiedResultWord}=soundData();
 const vowel=p=>/[012]$/.test(p||"");
 const eligible=(w,r)=>(verifiedResultWord(w)||(r.conf==="dict"&&r.freq>=4.5&&!W.lex.caseOnly.has(w)))&&
   (w.length!==1||["a","i"].includes(w))&&!w.startsWith("'");
 const adjust=(raw,accent)=>{
   const result=[];
   for(let i=0;i<raw.length;i++){
     let p=raw[i],before=raw[i-1]||"",after=raw[i+1]||"";
     if(accent==="Nonrhotic"){
       if(p==="R"&&vowel(before)&&!vowel(after))continue;
       if(p==="ER0")p="AH0";
     }
     if(accent==="North"&&/^AH[12]$/.test(p))p="UH"+p.at(-1);
     if(accent==="PinPen"&&/^EH[012]$/.test(p)&&["N","M","NG"].includes(after))p="IH"+p.at(-1);
     if(accent==="Merged"&&/^AO[012]$/.test(p))p="AA"+p.at(-1);
     if(accent==="Flap"&&p==="T"&&/[12]$/.test(before)&&/0$/.test(after))p="D";
     if(["Sung","Rap"].includes(accent)&&i===raw.length-1&&p==="NG"&&before==="IH0")p="N";
     if(["Cluster","Rap"].includes(accent)&&i===raw.length-1&&["T","D"].includes(p)&&["S","Z","N","F","K","L"].includes(before))continue;
     result.push(p);
   }
   return result;
 };
 const bare=ph=>ph.map(p=>p.replace(/[012]$/,"")).join(" ");
 const ending=ph=>{
   for(const stress of ["1","2","0"]){
     const i=ph.findLastIndex(x=>x.endsWith(stress));
     if(i>=0)return bare(ph.slice(i));
   }
   return bare(ph);
 };
 const report=[];
 for(const [q,accent] of fixtures){
   const inputs=W.info.get(q).prons.map(p=>ending(adjust(p,accent))).filter(Boolean);
   const expected=new Set();
   for(const [word,record] of W.info){
     if(word===q||!eligible(word,record))continue;
     if(record.prons.some(raw=>{
       const ph=adjust(raw,accent),phones=" "+bare(ph)+" ",tail=ending(ph);
       return inputs.some(key=>tail!==key&&phones.includes(" "+key+" "));
     }))expected.add(word);
   }
   const data=await SoundSearch.run(q,{accent,focus:"Embedded",kind:"Words"});
   const actual=new Set(data.rows.map(r=>r.word));
   const missing=[...expected].filter(w=>!actual.has(w)),extra=[...actual].filter(w=>!expected.has(w));
   report.push({q,accent,expected:expected.size,actual:actual.size,missing:missing.length,extra:extra.length,
     missing_examples:missing.slice(0,30),extra_examples:extra.slice(0,30)});
 }
 return report;
}"""
if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--site",type=Path,default=Path(__file__).resolve().parents[1]/"site")
 p.add_argument("--output",type=Path,required=True);p.add_argument("--repeats",type=int,default=1)
 a=p.parse_args();out=[]
 with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(a.site))) as server:
  threading.Thread(target=server.serve_forever,daemon=True).start()
  base=f"http://127.0.0.1:{server.server_port}/"
  with sync_playwright() as pw:
   b=pw.chromium.launch()
   for trial in range(1,a.repeats+1):
    for scope in ("","phone/"):
     with b.new_context(viewport={"width":360,"height":780},has_touch=True) as c:
      page=c.new_page();page.goto(base+scope);page.evaluate("RHYME_READY")
      result=page.evaluate(JS,FIXTURES)
      out.append({"scope":scope or "primary","trial":trial,"cases":result})
      print(scope or "primary",trial,[(x["q"],x["missing"],x["extra"]) for x in result],flush=True)
   b.close()
  server.shutdown()
 a.output.write_text(json.dumps(out,indent=2)+"\n")
