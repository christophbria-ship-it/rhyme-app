"""Isolated phone embedded-source posting cache experiment; run on pre-P280 build."""
from pathlib import Path
import tempfile, threading, json, argparse
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from functools import partial
from playwright.sync_api import sync_playwright,expect
BEFORE='''        } else if (
          focus === "Embedded" ||
          o.accent
        ) {'''
AFTER='''        } else if (focus === "Embedded") {
          collectEmbeddedPostings(W,embeddedFirst,pool);
        } else if (
          o.accent
        ) {'''
CACHE='''  const embeddedPostingCaches=new WeakMap();
  function collectEmbeddedPostings(W,sourcePhones,pool){
    let cache=embeddedPostingCaches.get(W);
    if(!cache){cache=new Map();embeddedPostingCaches.set(W,cache)}
    const key=JSON.stringify([...sourcePhones].sort());
    if(cache.has(key)){
      const ids=cache.get(key);cache.delete(key);cache.set(key,ids);
      for(const id of ids){const w=W.words[id];pool.set(w,W.info.get(w))}
      return;
    }
    const ids=[];
    for(let id=0;id<W.words.length;id++){
      const w=W.words[id],r=W.info.get(w);
      if(r.conf!=="g2p"&&r.prons.some(p=>p.some(x=>sourcePhones.has(x)))){pool.set(w,r);ids.push(id)}
    }
    const packed=Uint32Array.from(ids);
    cache.set(key,packed);
    let bytes=0;
    for(const value of cache.values())bytes+=value.byteLength;
    while(cache.size>8||bytes>1572864){
      const oldest=cache.keys().next().value;
      bytes-=cache.get(oldest).byteLength;cache.delete(oldest);
    }

  }
'''
CASES=[("pin","PinPen"),("book","North"),("cot","Merged"),("good","North"),("cat",""),("read","Flap"),("boat",""),("night",""),("rain",""),("love",""),("pin","PinPen"),("book","North"),("cot","Merged"),("good","North")]
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
def run(source):
 rows=[]
 with tempfile.TemporaryDirectory() as t:
  root=Path(t)
  (root/'baseline').symlink_to(source/'phone',target_is_directory=True)
  cand=root/'candidate';cand.mkdir()
  for f in (source/'phone').iterdir():
   if f.name!='sounds.js':(cand/f.name).symlink_to(f,target_is_directory=f.is_dir())
  src=(source/'phone'/'sounds.js').read_text()
  assert src.count(BEFORE)==1 and src.count('  function embeddedSourcePhones(')==1
  src=src.replace(BEFORE,AFTER).replace('  function embeddedSourcePhones(',CACHE+'  function embeddedSourcePhones(')
  (cand/'sounds.js').write_text(src)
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
        for(const [q,accent] of cases){
          for(const range of [100,24,0]){
            const opts={focus:"Embedded",kind:"Words",range,accent};
            const t=performance.now(),r=await SoundSearch.run(q,opts),ms=performance.now()-t;
            const bytes=new TextEncoder().encode(JSON.stringify(r.rows.map(x=>[x.word,x.strength,x.score,x.raw,x.adjustedQuery,x.type])));
            const h=await crypto.subtle.digest("SHA-256",bytes);
            out.push({q,accent,range,ms,count:r.rows.length,hash:Array.from(new Uint8Array(h),x=>x.toString(16).padStart(2,"0")).join("")});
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
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--site',type=Path,required=True)
 parser.add_argument('--output',type=Path,required=True)
 args=parser.parse_args()
 args.output.write_text(json.dumps(run(args.site.resolve()),indent=2)+'\n')
