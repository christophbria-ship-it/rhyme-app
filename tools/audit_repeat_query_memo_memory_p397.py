"""Independent compact-only miss controls and retained heap (forced GC outside timing)."""
import sys,json,threading,hashlib,statistics,functools,math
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
rows=[]
with sync_playwright() as p:
 browser=p.chromium.launch()
 for trial,order in enumerate([('candidate','baseline'),('baseline','candidate'),('candidate','baseline')],1):
  for variant in order:
   with ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(paths[variant]))) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    with browser.new_context(viewport={'width':360,'height':800},device_scale_factor=2,has_touch=True,is_mobile=True) as context:
     page=context.new_page();cdp=context.new_cdp_session(page);cdp.send('Emulation.setCPUThrottlingRate',{'rate':4})
     page.goto(f'http://127.0.0.1:{server.server_port}/phone/?w=hello',timeout=120000)
     expect(page.locator('#status strong')).to_have_text('hello',timeout=120000)
     page.wait_for_function('!!navigator.serviceWorker.controller',timeout=120000);context.set_offline(True)
     page.evaluate("""()=>{document.querySelector('#kind').value='Words';document.querySelector('#range').value='24';window.engineCalls=[];
       const original=SoundSearch.run;SoundSearch.run=async (...args)=>{const start=performance.now(),r=await original(...args);
       engineCalls.push({word:args[0],ms:performance.now()-start,rows:r.rows.length});return r};}""")
     for word in ['tickets','banjo','motion','fields']:assert page.evaluate(SEARCH_JS,{'word':word,'kind':'typical'})['state']=='done'
     cdp.send('HeapProfiler.collectGarbage');heap=cdp.send('Runtime.getHeapUsage')
     samples=[]
     for word in ['night','forget','love','heart','time','running','rain','light','break']:
      before=page.evaluate('engineCalls.length')
      r=page.evaluate(SEARCH_JS,{'word':word,'kind':'typical'});assert r['state']=='done' and page.evaluate('engineCalls.length')==before+1
      r['engine']=page.evaluate('engineCalls.at(-1)')
      samples.append(r)
     rows.append({'pair':trial,'variant':variant,'heap':heap,'samples':samples,'ui_median':statistics.median(x['ms'] for x in samples),'engine_median':statistics.median(x['engine']['ms'] for x in samples)})
     print(trial,variant,'heap',heap['usedSize'],'UI',rows[-1]['ui_median'],'engine',rows[-1]['engine_median'],flush=True)
    server.shutdown()
 browser.close()
args.output.write_text(json.dumps(rows,indent=2)+'\n')
