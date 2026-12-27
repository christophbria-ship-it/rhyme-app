from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright,expect
import json,hashlib,argparse
args=argparse.ArgumentParser(description="Capture actual browser screens for manual review")
args.add_argument("--site",type=Path,default=Path(__file__).resolve().parents[1]/"site")
args.add_argument("--output",type=Path,required=True)
opts=args.parse_args()
class H(SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
site=opts.site.resolve();out=opts.output;out.mkdir(parents=True,exist_ok=True)
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(H,directory=str(site)));Thread(target=srv.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{srv.server_port}/'; records=[]
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch()
  for scope in ('','phone/'):
   name='phone' if scope else 'primary'
   with b.new_context(viewport={'width':360,'height':800},has_touch=True) as c:
    p=c.new_page();p.goto(url+scope+'?w=forget')
    expect(p.locator('#status strong')).to_have_text('forget',timeout=60000);p.wait_for_function('!!navigator.serviceWorker.controller');c.set_offline(True)
    def snap(label,selector):
     p.locator(selector).scroll_into_view_if_needed();p.wait_for_timeout(150)
     f=out/(name+'-supp-'+label+'.png');p.screenshot(path=str(f))
     records.append({'name':name,'state':label,'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'file':f.name,'text':p.locator(selector).inner_text()[:900],'overflow':p.evaluate('document.documentElement.scrollWidth>innerWidth')})
    p.locator('#q').fill('qzxvbnmlk');p.locator('#go').click();expect(p.locator('#status')).to_contain_text('Unknown words',timeout=60000);snap('empty','#status')
    p.locator('#devicePanel summary').click();snap('offline-diagnostics-corrected','#devicePanel summary')
    p.locator('#q').fill('night');p.locator('#go').click();expect(p.locator('#status strong')).to_have_text('night');snap('recover-confirm','#status')
    p.locator('#t-pad').click();p.locator('#pad').fill('I remember the night\nI still seek the light');expect(p.locator('#padLines')).to_contain_text('night')
    p.reload();expect(p.locator('#padLines')).to_contain_text('night',timeout=60000);snap('settled-analysis','#padLines')
  b.close()
finally:srv.shutdown()
(out/'supplement-confirm.json').write_text(json.dumps(records,indent=2)+'\n')
