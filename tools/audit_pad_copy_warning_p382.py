"""Reproduce an unsaved cross-tab draft warning being masked by successful copy."""
import argparse,json,threading
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
p=argparse.ArgumentParser(description=__doc__);p.add_argument("site",type=Path);p.add_argument("output",type=Path);a=p.parse_args()
class H(SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
out=[]
with ThreadingHTTPServer(('127.0.0.1',0),partial(H,directory=str(a.site.resolve()))) as s:
 threading.Thread(target=s.serve_forever,daemon=True).start()
 with sync_playwright() as pw:
  b=pw.chromium.launch()
  for scope in ('','phone/'):
   with b.new_context(viewport={'width':360,'height':800},has_touch=True) as c:
    c.add_init_script("""Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async text=>{window.__copied=text}}})""")
    w=c.new_page();w.goto(f'http://127.0.0.1:{s.server_port}/{scope}#pad');w.wait_for_function('!!navigator.serviceWorker.controller',timeout=60000)
    w.locator('#pad').fill('Original synthetic draft');expect(w.locator('#padSaved')).to_have_text('Saved')
    c.set_offline(True);stale=c.new_page();stale.goto(f'http://127.0.0.1:{s.server_port}/{scope}#pad');expect(stale.locator('#pad')).to_have_value('Original synthetic draft')
    w.locator('#pad').fill('Newer synthetic draft');expect(w.locator('#padSaved')).to_have_text('Saved')
    stale.locator('#pad').fill('Unsaved synthetic conflicting edit');expect(stale.locator('#padSaved')).to_contain_text('different draft is saved')
    before=stale.locator('#padSaved').inner_text()
    stale.locator('#padSuno').tap();stale.wait_for_function("window.__copied==='Unsaved synthetic conflicting edit'")
    after=stale.locator('#padSaved').inner_text()
    transfer=stale.locator('#padTransferStatus')
    key=('phone-' if scope else '')+'rhymer-pad'
    record={'scope':scope or 'primary','before':before,'after':after,'transfer':transfer.inner_text() if transfer.count() else None,'copied':stale.evaluate('window.__copied'),'persisted':stale.evaluate('key=>localStorage.getItem(key)',key),'visible_value':stale.locator('#pad').input_value(),'warning_remains':'different draft is saved' in after}
    out.append(record);print(json.dumps(record),flush=True)
  b.close()
 s.shutdown()
a.output.write_text(json.dumps(out,indent=2)+'\n')
