import json,sys,hashlib,threading,functools,time
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright,expect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.audit_echo_prefilter import QUERIES
queries=QUERIES+[
 ("river",{"kind":"Words","range":100}),
 ("ever",{"kind":"Words","accent":"Nonrhotic"}),
 ("family",{"kind":"Words","pron":"0","endingSize":"2"}),
 ("watching",{"kind":"Words","accent":"PinPen","cadence":True}),
 ("a little",{"kind":"Phrases","accent":"Flap","range":100}),
 ("running",{"kind":"Words","mode":"Rhymes and related words"}),
 ("banana",{"kind":"Words","syl":"3"}),
 ("forget",{"focus":"End rhyme","kind":"Words","range":24}),
 ("forget",{"focus":"End rhyme","kind":"Words","range":100}),
 ("night",{"focus":"End rhyme","kind":"Words","range":0}),
 ("love",{"focus":"End rhyme","kind":"Words","range":24}),
 ("time",{"focus":"End rhyme","kind":"Words","range":24}),
 ("light",{"focus":"End rhyme","kind":"All","range":100}),
 ("cat",{"focus":"End rhyme","kind":"Words","range":100,"accent":"Merged"}),
 ("row",{"focus":"End rhyme","kind":"Words","pron":"1","range":0}),
 ("palling",{"focus":"End rhyme","kind":"Words","pron":"2","range":100}),
 ("going to",{"focus":"End rhyme","kind":"Phrases","connected":True,"range":100}),
 ("running",{"focus":"Singing","kind":"Words","range":100}),
 ("love",{"focus":"Embedded","kind":"Words","range":100}),
 ("cat",{"focus":"Pararhyme","kind":"Words","range":100}),
 ("cat",{"focus":"Beginning","kind":"Words","range":24}),
 ("light",{"focus":"End rhyme","kind":"My lyric lines","lyrics":"I can see the night\nBefore I lose my sight","range":100}),
 ("pale",{"focus":"End rhyme","kind":"Words","genre":"Rock","range":100,"clean":True}),
]
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
import argparse
parser=argparse.ArgumentParser(description="P398 direct engine paired comparison (both initially tested formats)")
parser.add_argument("--before",type=Path,required=True)
parser.add_argument("--after",type=Path,required=True)
parser.add_argument("--output",type=Path,required=True)
args=parser.parse_args()
src={"baseline":args.before.resolve(),"candidate":args.after.resolve()}
servers={k:ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(v))) for k,v in src.items()}
for s in servers.values(): threading.Thread(target=s.serve_forever,daemon=True).start()
rows=[]
try:
 with sync_playwright() as pw:
  browser=pw.chromium.launch()
  for i,width in enumerate((360,360,360),1):
   for scope in ('','phone/'):
    for variant in (('candidate','baseline') if i==2 else ('baseline','candidate')):
     with browser.new_context(viewport={'width':width,'height':800},has_touch=True) as ctx:
      page=ctx.new_page()
      errs=[];page.on('pageerror',lambda e:errs.append(str(e)))
      cdp=ctx.new_cdp_session(page);cdp.send('Emulation.setCPUThrottlingRate',{'rate':4})
      page.goto(f'http://127.0.0.1:{servers[variant].server_port}/{scope}?w=forget')
      expect(page.locator('#status strong')).to_have_text('forget',timeout=120000)
      page.wait_for_function('!!navigator.serviceWorker.controller',timeout=120000)
      # Word and phrase comparison must use real offline data; preload the
      # optional association of the related-only case in both builds.
      await_cache=page.evaluate("""async()=>{await SoundSearch.run('love',{focus:'End rhyme',mode:'Related words only'});return true}""")
      ctx.set_offline(True)
      result=page.evaluate("""async queries=>{
        const d=async obj=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(obj)))),v=>v.toString(16).padStart(2,'0')).join('');
        const out=[];
        for(const [q,o] of queries){
          const start=performance.now(),r=await SoundSearch.run(q,{focus:'Vowel echoes',...o}),ms=performance.now()-start;
          out.push({q,o,ms,count:r.rows.length,sha256:await d(r),phraseError:r.phraseError});
        }
        return out;
      }""",queries)
      assert not errs,errs
      rows.append({'pair':i,'width':width,'format':scope or 'primary','variant':variant,'data':result})
      print(i,width,scope or 'primary',variant,round(result[0]['ms'],1),round(result[1]['ms'],1),flush=True)
      args.output.with_suffix('.partial.json').write_text(json.dumps(rows,indent=2)+'\n')
  browser.close()
finally:
 for s in servers.values():s.shutdown()
for i in (1,2,3):
 for scope in ('primary','phone/'):
  a,b=[next(x for x in rows if x['pair']==i and x['format']==scope and x['variant']==v)['data'] for v in ('baseline','candidate')]
  assert [(x['q'],x['o'],x['count'],x['sha256'],x['phraseError']) for x in a]==[(x['q'],x['o'],x['count'],x['sha256'],x['phraseError']) for x in b],(i,scope,[(x['q'],x['o'],x['count'],y['count']) for x,y in zip(a,b) if x['sha256']!=y['sha256']])
args.output.write_text(json.dumps(rows,indent=2)+'\n')
print('exact ordered response parity',len(queries)*6,flush=True)
