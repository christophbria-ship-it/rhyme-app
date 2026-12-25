from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread
from functools import partial
import argparse,json,hashlib
from playwright.sync_api import sync_playwright,expect
class H(SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
 def do_GET(self):
  if self.path.split('?')[0]=='/phone/sounds.js':
   data=Path(self.translate_path(self.path)).read_text()
   anchor='      for (const [word, record] of o.kind === "My lyric lines" ? personal : pool) {'
   assert data.count(anchor)==1
   data=data.replace(anchor,'      if(window.__p362counts)window.__p362counts.push({pool:pool.size,phrases:[...pool.values()].filter(r=>r.conf==="phrase").length});\n'+anchor).encode()
   self.send_response(200);self.send_header('Content-type','application/javascript');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
  return super().do_GET()
words=['night','forget','love','heart','time','running','rain','motion','light','break','fields','tickets','orange','banjo','better yet']
parser=argparse.ArgumentParser(description='Count actual phrase candidate pool entries in isolated compact builds; instrumentation is not a latency benchmark.')
parser.add_argument('--before',type=Path,required=True);parser.add_argument('--after',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args();out={}
for name,site in [('baseline',args.before),('candidate',args.after)]:
 with ThreadingHTTPServer(('127.0.0.1',0),partial(H,directory=str(Path(site).resolve()))) as srv:
  Thread(target=srv.serve_forever,daemon=True).start()
  try:
   with sync_playwright() as pw:
    b=pw.chromium.launch()
    with b.new_context(viewport={'width':360,'height':800},service_workers='block') as c:
     page=c.new_page();page.goto(f'http://127.0.0.1:{srv.server_port}/phone/?w=forget')
     expect(page.locator('#status strong')).to_have_text('forget',timeout=60000)
     rows=[]
     for q in words:
      r=page.evaluate("""async q=>{window.__p362counts=[];const r=await SoundSearch.run(q,{kind:"All",range:24});return {counts:window.__p362counts,rows:r.rows.map(x=>[x.word,x.score,x.strength,x.type,x.raw])}}""",q)
      rows.append({'q':q,'counts':r['counts'],'rows':len(r['rows']),'digest':hashlib.sha256(json.dumps(r['rows'],separators=(',',':')).encode()).hexdigest()})
     out[name]=rows
    b.close()
  finally:srv.shutdown()
assert [r['digest'] for r in out['baseline']]==[r['digest'] for r in out['candidate']]
args.output.write_text(json.dumps(out,indent=2)+'\n')
for a,b in zip(out['baseline'],out['candidate']):print(a['q'],sum(x['phrases'] for x in a['counts']),sum(x['phrases'] for x in b['counts']),flush=True)
