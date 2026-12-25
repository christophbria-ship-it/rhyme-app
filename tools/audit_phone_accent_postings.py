from pathlib import Path
import json, threading, tempfile, argparse
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from playwright.sync_api import sync_playwright,expect
def modify(src):
 old='  function collectEmbeddedPostings(W,sourcePhones,pool){'
 assert src.count(old)==1
 src=src.replace(old,'  function collectPhonePostings(W,key,accept,pool){').replace('    const key=JSON.stringify([...sourcePhones].sort());\n','')
 src=src.replace('r.conf!=="g2p"&&r.prons.some(p=>p.some(x=>sourcePhones.has(x)))','r.conf!=="g2p"&&accept(r)')
 marker='  function embeddedSourcePhones(phone, accent, strip, isV) {'
 helper='''  function collectEmbeddedPostings(W,sourcePhones,pool){
    const key=JSON.stringify(["embedded",...([...sourcePhones].sort())]);
    collectPhonePostings(W,key,r=>r.prons.some(p=>p.some(x=>sourcePhones.has(x))),pool);
  }
  function collectAccentPostings(W,pool,accent,broad,first,last,adapt,strip){
    const key=broad?"accent-wide":JSON.stringify(["accent",accent,first,last]);
    collectPhonePostings(W,key,r=>r.prons.some(p=>broad||adapt(p).some(x=>{
      const sound=strip(x);
      return sound===first||(last&&sound===last);
    })),pool);
  }
'''
 assert src.count(marker)==1;src=src.replace(marker,helper+marker)
 start='''        } else if (o.accent) {
          for (const w of W.words) {'''
 a=src.index(start);b=src.index('        } else {\n          collect(W.idx.perfect.get(k.perfect));',a)
 src=src[:a]+'''        } else if (o.accent) {
          collectAccentPostings(W,pool,o.accent,wide>=60||focus==="Consonance",
            strip(end[0]),landing&&strip(end[secondary]),adapt,strip);
'''+src[b:]
 return src
CASES=[("pin","PinPen","End rhyme"),("book","North","End rhyme"),("cot","Merged","End rhyme"),
       ("read","Flap","End rhyme"),("night","Rap","End rhyme"),("love","Sung","End rhyme"),
       ("forget","Nonrhotic","End rhyme"),("cat","Merged","Assonance"),("cat","Merged","Consonance"),
       ("pin","PinPen","Embedded"),("pin","PinPen","End rhyme"),("book","North","End rhyme")]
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
          for(const range of [24,0,100]){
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
