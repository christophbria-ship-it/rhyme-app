"""Exact ordered results for a new cross-format matrix of phonetic search modes."""
import argparse,gzip,hashlib,json,threading
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

WORDS=("forget","orange","banjo","didgeridoo","night","rhythm","read","world")
FOCUSES=("Beginning","Opening vowel","First syllable","Alliteration","Assonance","Vowel echoes","Consonance","Embedded","Pararhyme","Singing","End rhyme")
CASES=[{"q":q,"options":{"focus":focus,"kind":"Words","range":46 if i%2==0 else 24}}
       for i,q in enumerate(WORDS) for focus in FOCUSES]
CASES += [{"q":q,"options":{"focus":focus,"kind":"All","range":46,**opts}}
          for q,opts in (("never met",{}),("hold the light",{}),("going to leave",{"connected":True}),
                         ("goooo",{"readAs":"goo"}))
          for focus in ("Beginning","First syllable","Vowel echoes","End rhyme","Singing")]
CASES += [{"q":q,"options":{"focus":focus,"kind":"Words","range":range_,"accent":accent}}
          for q,accent in (("pin","PinPen"),("book","North"),("cold","Cluster"),("reader","Flap"),("singing","Sung"),("car","Nonrhotic"))
          for focus,range_ in (("End rhyme",0),("Vowel echoes",46),("Opening vowel",46),("Singing",46))]
CASES += [{"q":q,"options":{"focus":"End rhyme","kind":"All","range":46,"classification":kind}}
          for q in ("forget","night","read","world") for kind in ("Compound","Mosaic","Cross-word","Additive","Subtractive")]
class H(SimpleHTTPRequestHandler):
 def log_message(self,*_):pass

def trial(site,scope,out):
 with ThreadingHTTPServer(("127.0.0.1",0),partial(H,directory=str(site))) as srv:
  threading.Thread(target=srv.serve_forever,daemon=True).start()
  try:
   with sync_playwright() as pw:
    browser=pw.chromium.launch()
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as c:
     p=c.new_page();p.goto(f"http://127.0.0.1:{srv.server_port}/{scope}?w=forget")
     expect(p.locator("#status strong")).to_have_text("forget",timeout=60000);p.wait_for_function("!!navigator.serviceWorker.controller");c.set_offline(True)
     p.wait_for_function("!navigator.onLine")
     name=scope.strip("/") or "primary"
     records=[]
     with gzip.open(out/(name+".jsonl.gz"),"wt",encoding="utf-8") as f:
      for i,case in enumerate(CASES):
       r=p.evaluate("""async c=>{
         const r=await SoundSearch.run(c.q,c.options);
         const rows=r.rows.map(x=>[x.word,x.strength,x.score,x.type,x.raw,x.adjustedQuery,x.adjustedWord,x.syl,x.m,x.shared,x.on,x.opening||"",!!x.regional,!!x.variant,!!x.fragment,!!x.abbreviation,!!x.vocalExpression,x.genreWord||"",x.dropped||"",x.original]);
         return {metadata:{variants:r.variants,last:r.last,performedLast:r.performedLast,missing:r.missing,estimated:r.estimated,informal:r.informal,openingMissing:r.openingMissing,phraseError:r.phraseError},rows};
       }""",case)
       data=json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True)
       f.write(data+"\n")
       records.append({"index":i,**case,"count":len(r["rows"]),"digest":hashlib.sha256(data.encode()).hexdigest()})
       if i%10==0:print(name,i,case["q"],case["options"]["focus"],len(r["rows"]),flush=True)
     (out/(name+"-manifest.json")).write_text(json.dumps(records,indent=2)+"\n")
    browser.close()
  finally:srv.shutdown()

def compare(out):
 a,b=(json.loads((out/(n+"-manifest.json")).read_text()) for n in ("primary","phone"))
 assert len(a)==len(b)==len(CASES)
 fields=("word","strength","score","type","raw","adjustedQuery","adjustedWord","syl","m","shared","on","opening","regional","variant","fragment","abbreviation","vocalExpression","genreWord","dropped","original")
 changes=[]
 with gzip.open(out/"primary.jsonl.gz","rt",encoding="utf-8") as f,gzip.open(out/"phone.jsonl.gz","rt",encoding="utf-8") as g:
  for x,y,aa,bb in zip(a,b,f,g,strict=True):
   if x["digest"]==y["digest"]:continue
   ar,br=json.loads(aa),json.loads(bb);am,bm=({r[0]:r for r in d["rows"]} for d in (ar,br))
   assert len(am)==len(ar["rows"]) and len(bm)==len(br["rows"])
   common=set(am)&set(bm)
   changed=sorted(w for w in common if am[w]!=bm[w])
   counts={fields[i]:sum(am[w][i]!=bm[w][i] for w in changed) for i in range(1,len(fields))}
   changes.append({"case":x,"phone":y,"only_primary":sorted(set(am)-set(bm)),"only_phone":sorted(set(bm)-set(am)),
     "changed_count":len(changed),"changed_fields":{k:v for k,v in counts.items() if v},
     "examples":[{"word":w,"primary":am[w],"phone":bm[w]} for w in changed[:8]],
     "metadata_equal":ar["metadata"]==br["metadata"],"common_order_equal":[r[0] for r in ar["rows"] if r[0] in common]==[r[0] for r in br["rows"] if r[0] in common]})
 report={"total_cases":len(a),"exact_cases":len(a)-len(changes),"primary_rows":sum(x["count"] for x in a),"phone_rows":sum(x["count"] for x in b),"fields":fields,"primary":a,"phone":b,"differences":changes}
 (out/"comparison.json").write_text(json.dumps(report,indent=2)+"\n")
 print("TOTAL",report["total_cases"],"EXACT",report["exact_cases"],"ROWS",report["primary_rows"],report["phone_rows"],flush=True)

if __name__=="__main__":
 arg=argparse.ArgumentParser(description=__doc__);arg.add_argument("--site",type=Path,required=True);arg.add_argument("--output",type=Path,required=True);arg.add_argument("--cases",type=Path,help="Optional JSON array of explicit query/options cases")
 args=arg.parse_args();args.output.mkdir(parents=True,exist_ok=True)
 if args.cases:CASES=json.loads(args.cases.read_text())
 with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(lambda scope:trial(args.site,scope,args.output),("","phone/")))
 compare(args.output)
