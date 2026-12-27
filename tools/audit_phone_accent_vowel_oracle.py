import json,threading,tempfile,argparse
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser(description="Exhaustive actual phone accent-vowel prefilter oracle")
parser.add_argument("--site",type=Path,required=True);parser.add_argument("--output",type=Path,required=True);args=parser.parse_args()
source=(args.site/"phone").resolve()
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
with tempfile.TemporaryDirectory() as t:
 dest=Path(t)
 for p in source.iterdir():
  if p.name!='sounds.js':(dest/p.name).symlink_to(p,target_is_directory=p.is_dir())
 src=(source/'sounds.js').read_text()
 anchor='  return { run, stress, resolve, ranking, hasProfanity,'
 assert src.count(anchor)==1;src=src.replace(anchor,'  return { accentVowelMatcher,accents,sourceVowelCodes, run, stress, resolve, ranking, hasProfanity,')
 (dest/'sounds.js').write_text(src)
 with ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=t)) as server:
  threading.Thread(target=server.serve_forever,daemon=True).start()
  with sync_playwright() as pw:
   b=pw.chromium.launch();p=b.new_page();p.goto(f'http://127.0.0.1:{server.server_port}/?w=forget')
   expect(p.locator('#status strong')).to_have_text('forget',timeout=60000)
   result=p.evaluate("""()=>{
     const {W,strip,isV}=soundData(),{accents,accentVowelMatcher,sourceVowelCodes}=SoundSearch;
     const bases=[...new Set(sourceVowelCodes.map(strip))],phones=new Set(),out=[];
     for(const r of W.info.values())for(const ph of r.prons)for(const x of ph)phones.add(x);
     if([...phones].filter(isV).some(x=>!sourceVowelCodes.includes(x)))throw Error("Unexpected vowel inventory");
     for(const [accent,adapt] of Object.entries(accents)){
       const checks=bases.map(v=>[v,accentVowelMatcher(v,"",adapt,strip)]);
       let readings=0,comparisons=0;
       for(const r of W.info.values())for(const ph of r.prons){
         const expected=new Set(adapt(ph).filter(isV).map(strip));readings++;
         for(const [v,match] of checks){
           if(match(ph)!==expected.has(v))throw Error("Mismatch "+accent+" "+ph+" "+v);
           comparisons++;
         }
       }
       // Verify union and adjacent nasal handling on every raw vowel,
       // every immediate following phone, and every target pair.
       let pairs=0;
       for(const first of bases)for(const last of bases){
         const match=accentVowelMatcher(first,last,adapt,strip);
         for(const raw of sourceVowelCodes)for(const next of ["M","N","NG","T",undefined]){
           const p=next?[raw,next]:[raw];
           const actual=adapt(p).some(x=>strip(x)===first||strip(x)===last);
           if(match(p)!==actual)throw Error("Pair mismatch "+accent+" "+p+" "+first+" "+last);
           pairs++;
         }
       }
       if(accentVowelMatcher("R","",adapt,strip)!==null)throw Error("Consonant should use full matcher");
       out.push({accent,readings,comparisons,pairs});
     }
     return out;
   }""")
   b.close()
  server.shutdown()
print(result)
args.output.write_text(json.dumps(result,indent=2)+'\n')
