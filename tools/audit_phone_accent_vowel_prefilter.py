from pathlib import Path
import json, threading, tempfile, argparse
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from playwright.sync_api import sync_playwright,expect
def modify(src):
 old="""    collectPhonePostings(W,key,r=>r.prons.some(p=>broad||adapt(p).some(x=>{
      const sound=strip(x);
      return sound===first||(last&&sound===last);
    })),pool);"""
 new="""    const match=broad?null:accentVowelMatcher(first,last,adapt,strip);
    collectPhonePostings(W,key,r=>r.prons.some(p=>broad||
      (match?match(p):adapt(p).some(x=>{
        const sound=strip(x);
        return sound===first||(last&&sound===last);
      }))),pool);"""
 assert src.count(old)==1
 src=src.replace(old,new)
 marker='  function collectAccentPostings(W,pool,accent,broad,first,last,adapt,strip){'
 helper="""  const sourceVowelCodes="AA AE AH AO AW AY EH ER EY IH IY OW OY UH UW".split(" ").flatMap(v=>["0","1","2"].map(s=>v+s));
  const sourceVowelBases=new Set(sourceVowelCodes.map(v=>v.slice(0,2)));
  function accentVowelMatcher(first,last,adapt,strip){
    if(!sourceVowelBases.has(first)||(last&&!sourceVowelBases.has(last)))return null;
    const plain=new Set(),nasal=new Set();
    for(const raw of sourceVowelCodes){
      const ordinary=strip(adapt([raw])[0]),followed=strip(adapt([raw,"N"])[0]);
      if(ordinary===first||ordinary===last)plain.add(raw);
      if(followed===first||followed===last)nasal.add(raw);
    }
    return p=>{
      for(let i=0;i<p.length;i++){
        const next=p[i+1],set=next==="M"||next==="N"||next==="NG"?nasal:plain;
        if(set.has(p[i]))return true;
      }
      return false;
    };
  }
"""
 assert src.count(marker)==1;return src.replace(marker,helper+marker)
CASES=[("pin","PinPen","Assonance"),("book","North","Assonance"),("cot","Merged","Assonance"),("read","Flap","End rhyme"),("night","Rap","End rhyme"),("love","Sung","End rhyme"),("forget","Nonrhotic","End rhyme"),("cat","Cluster","Assonance"),("hmm","Merged","Consonance"),("combat","North","End rhyme"),("pin","PinPen","End rhyme"),("book","North","End rhyme")]
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
def run(source):
 rows=[]
 with tempfile.TemporaryDirectory() as t:
  root=Path(t)
  for variant in ('baseline','candidate'):
   dest=root/variant
   if variant=='baseline':dest.symlink_to(source/'phone',target_is_directory=True);continue
   dest.mkdir()
   for f in (source/'phone').iterdir():
    if f.name!='sounds.js':(dest/f.name).symlink_to(f,target_is_directory=f.is_dir())
   (dest/'sounds.js').write_text(modify((source/'phone'/'sounds.js').read_text()))
  server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=t))
  threading.Thread(target=server.serve_forever,daemon=True).start()
  with sync_playwright() as pw:
   b=pw.chromium.launch()
   for trial in range(3):
    pair=[]
    for variant in ('baseline','candidate') if trial%2==0 else ('candidate','baseline'):
     with b.new_context(viewport={'width':412,'height':892},has_touch=True,is_mobile=True,device_scale_factor=2,service_workers='block') as c:
      page=c.new_page();cdp=c.new_cdp_session(page);cdp.send('Emulation.setCPUThrottlingRate',{'rate':2})
      page.goto(f'http://127.0.0.1:{server.server_port}/{variant}/?w=forget');expect(page.locator('#status strong')).to_have_text('forget',timeout=60000)
      cdp.send('HeapProfiler.collectGarbage');before=cdp.send('Runtime.getHeapUsage')
      res=page.evaluate("""async cases=>{
        const out=[];
        for(const [q,accent,focus] of cases){
          for(const range of [24,0]){
            const opts={focus,kind:"Words",range,accent};
            const t=performance.now(),r=await SoundSearch.run(q,opts),ms=performance.now()-t;
            const bytes=new TextEncoder().encode(JSON.stringify(r.rows.map(x=>[x.word,x.strength,x.score,x.raw,x.adjustedQuery,x.type])));
            const h=await crypto.subtle.digest("SHA-256",bytes);
            out.push({q,accent,focus,range,ms,count:r.rows.length,hash:Array.from(new Uint8Array(h),x=>x.toString(16).padStart(2,"0")).join("")});
          }
        }
        return out;
      }""",CASES)
      cdp.send('HeapProfiler.collectGarbage');after=cdp.send('Runtime.getHeapUsage')
      r=dict(trial=trial+1,variant=variant,before=before,after=after,rows=res)
      pair.append(r);rows.append(r);print(trial+1,variant,'done',flush=True)
    assert [{k:v for k,v in r.items() if k!='ms'} for r in pair[0]['rows']]==[{k:v for k,v in r.items() if k!='ms'} for r in pair[1]['rows']]
   b.close()
  server.shutdown()
 return rows
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--site',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 a.output.write_text(json.dumps(run(a.site.resolve()),indent=2)+'\n')
