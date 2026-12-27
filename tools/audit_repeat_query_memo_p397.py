"""Paired actual word-only repeated-search UI at 360px/4x, no user data."""
import sys,json,threading,hashlib,statistics,functools
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright,expect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.audit_mobile_search_speed import SEARCH_JS,p95
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
import argparse
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--before",type=Path,required=True)
parser.add_argument("--after",type=Path,required=True)
parser.add_argument("--output",type=Path,required=True)
args=parser.parse_args()
paths={"baseline":args.before.resolve(),"candidate":args.after.resolve()}
def summary(rows):
 return {'n':len(rows),'median':round(statistics.median(r['ms'] for r in rows),2),'p95':p95([r['ms'] for r in rows]),'frame_p95':p95([r['frame_ms'] for r in rows if r['frame_ms'] is not None]),'over100':sum(r['ms']>=100 for r in rows)}
rows=[]
with sync_playwright() as p:
 browser=p.chromium.launch()
 for trial,order in enumerate([('baseline','candidate'),('candidate','baseline'),('baseline','candidate')],1):
  for variant in order:
   with ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(paths[variant]))) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    for scope in ('','phone/'):
     with browser.new_context(viewport={'width':360,'height':800},device_scale_factor=2,has_touch=True,is_mobile=True) as context:
      page=context.new_page()
      cdp=context.new_cdp_session(page);cdp.send('Emulation.setCPUThrottlingRate',{'rate':4})
      page.goto(f'http://127.0.0.1:{server.server_port}/{scope}?w=hello',timeout=120000)
      expect(page.locator('#status strong')).to_have_text('hello',timeout=120000)
      page.wait_for_function('!!navigator.serviceWorker.controller',timeout=120000);context.set_offline(True)
      page.evaluate("""()=>{document.querySelector('#kind').value='Words';document.querySelector('#range').value='24';
        window.engineCalls=[];const original=SoundSearch.run;
        SoundSearch.run=async (...args)=>{const start=performance.now();const r=await original(...args);engineCalls.push({word:args[0],rows:r.rows.length,ms:performance.now()-start});return r}
      }""")
      samples=[]
      # Four typical queries then three equivalently ordered repeats.
      sequence=[('prime',q) for q in ['tickets','banjo','motion','fields']]+[('repeat',q) for i in range(3) for q in ['tickets','banjo','motion','fields']]+[('unique',q) for q in ['night','forget','love','heart','time','running','rain','light','break']]
      for phase,word in sequence:
       before=page.evaluate('engineCalls.length')
       sample=page.evaluate(SEARCH_JS,{'word':word,'kind':'typical'})
       assert sample['state']=='done',(trial,variant,scope,word,sample)
       after=page.evaluate('engineCalls.length')
       observed=page.evaluate("""()=>({meta:document.querySelector('#status').innerText,rows:[...document.querySelectorAll('#results .w')].map(x=>[x.dataset.w,x.innerText,x.closest('li')?.value])})""")
       sample.update(phase=phase,engine_calls=after-before,engine_rows=page.evaluate('engineCalls.at(-1)?.rows') if after>before else None,render_digest=hashlib.sha256(json.dumps(observed,ensure_ascii=False,sort_keys=True).encode()).hexdigest())
       samples.append(sample)
      entry={'trial':trial,'variant':variant,'scope':scope or 'primary','samples':samples,'summaries':{phase:summary([x for x in samples if x['phase']==phase]) for phase in ['prime','repeat','unique']}}
      rows.append(entry);print(trial,variant,scope or 'primary',entry['summaries'],flush=True)
      args.output.with_suffix('.partial.json').write_text(json.dumps(rows,indent=2)+'\n')
    server.shutdown()
 browser.close()
for trial in range(1,4):
 for scope in ('primary','phone/'):
  a,b=[next(x for x in rows if x['trial']==trial and x['scope']==scope and x['variant']==v) for v in ('baseline','candidate')]
  for x,y in zip(a['samples'],b['samples'],strict=True):
   assert (x['word'],x['phase'],x['state'],x['visible_rows'],x['render_digest'])==(y['word'],y['phase'],y['state'],y['visible_rows'],y['render_digest']),(trial,scope,x,y)
args.output.write_text(json.dumps(rows,indent=2)+'\n')
print('All paired UI digests identical',flush=True)
