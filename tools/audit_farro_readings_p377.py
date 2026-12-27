"""Actual offline strict and flexible query probe for both farro readings."""
import json,sys,threading
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
class H(SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
for site in sys.argv[1:]:
 with ThreadingHTTPServer(('127.0.0.1',0),partial(H,directory=str(Path(site).resolve()))) as s:
  threading.Thread(target=s.serve_forever,daemon=True).start()
  with sync_playwright() as pw:
   b=pw.chromium.launch()
   for scope in ('','phone/'):
    with b.new_context(viewport={'width':360,'height':800},has_touch=True) as c:
     p=c.new_page();p.goto(f'http://127.0.0.1:{s.server_port}/{scope}?w=forget')
     expect(p.locator('#status strong')).to_have_text('forget',timeout=60000);p.wait_for_function('!!navigator.serviceWorker.controller');c.set_offline(True)
     result=p.evaluate("""async()=>{const {W}=soundData();let out=[];for(const q of ['borrow','barrow','sorrow','tomorrow','farro'])for(const span of [0,100]){const r=await SoundSearch.run(q,{kind:'Words',focus:'End rhyme',range:span});let words=q==='farro'?['borrow','barrow','sorrow','tomorrow']:['farro'];out.push({q,span,prons:W.info.get(q).prons,variants:r.variants,rows:r.rows.filter(x=>words.includes(x.word)).map(x=>({word:x.word,raw:x.raw,strength:x.strength,type:x.type,original:x.original,score:x.score}))})}return out}""")
     print(json.dumps({'site':site,'scope':scope,'result':result}),flush=True)
   b.close()
  s.shutdown()
