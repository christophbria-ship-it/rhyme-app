"""Capture real offline first-Tab focus and diagnostic/status geometry in both layouts."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright,expect
import json,hashlib,sys
class H(SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
site=Path(sys.argv[1]).resolve(); out=Path(sys.argv[2]);out.mkdir(exist_ok=True)
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(H,directory=str(site)));Thread(target=srv.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{srv.server_port}/'
records=[]
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch()
  for scope in ('','phone/'):
   for width in (320,360):
    with b.new_context(viewport={'width':width,'height':800},has_touch=True) as c:
     p=c.new_page();p.goto(url+scope+'?w=night');expect(p.locator('#status strong')).to_have_text('night',timeout=60000);p.wait_for_function('!!navigator.serviceWorker.controller');c.set_offline(True)
     p.wait_for_function("!navigator.onLine")
     p.locator("#t-rhymes").focus();p.keyboard.press("Tab")
     initial_focus=p.evaluate("""()=>({id:document.activeElement.id,tag:document.activeElement.tagName,insideRhymes:!!document.activeElement.closest("#tab-rhymes"),parent:document.activeElement.parentElement?.id})""")
     p.evaluate("scrollTo({top:0,behavior:'instant'})")
     # Save ten actual matches with the existing bank operation, avoiding focus/scroll side-effects during setup.
     words=p.locator('#results .star').evaluate_all("a=>a.slice(0,10).map(e=>[e.dataset.save,e.dataset.kind])")
     p.evaluate("async words=>{for(const [w,k] of words)await bankToggle(w,k)}",words)
     expect(p.locator('#bankCount')).to_have_text('10')
     # Select the largest result cohort in normal controls.
     p.locator('#q').fill('a');p.locator('#go').click();expect(p.locator('#status strong')).to_have_text('a',timeout=60000)
     p.evaluate("scrollTo({top:0,behavior:'instant'})")
     p.wait_for_timeout(150)
     geom="""()=>{const r=e=>{const b=e.getBoundingClientRect();return {top:b.top,bottom:b.bottom,height:b.height}};
     const s=document.querySelector('#devicePanel summary'),status=document.querySelector('#status');
     return {summary:r(s),status:r(status),bank:r(document.querySelector('#bankBox')),rows:document.querySelectorAll('#results .rhyme-row').length,
     scrollY,viewport:innerHeight,overflow:document.documentElement.scrollWidth>innerWidth,bankCount:document.querySelector('#bankCount').textContent,diagnosticsOpen:document.querySelector('#devicePanel').open}}"""
     def snap(name):
      data=p.evaluate(geom);f=out/(f'{scope or "primary"}-{width}-{name}.png'.replace('/',''))
      p.screenshot(path=str(f));records.append({'format':scope or 'primary','width':width,'state':name,'file':f.name,'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),**data,'firstTab':initial_focus})
      print(scope,width,name,data,flush=True)
     snap('start')
     p.locator('#devicePanel summary').click(timeout=15000);p.wait_for_timeout(600);snap('opened')
     if p.locator('#devicePanel').evaluate('e=>e.open'):
      p.locator('#devicePanel summary').click(timeout=15000)
     p.evaluate("scrollTo({top:0,behavior:'instant'})")
     p.locator('#bankBox summary').click();p.locator('#q').fill('qzxvbnmlk');p.locator('#go').click()
     expect(p.locator('#status')).to_contain_text('Unknown words',timeout=60000);p.wait_for_timeout(400);snap('unknown-with-bank')
  b.close()
finally:srv.shutdown()
(out/'audit.json').write_text(json.dumps(records,indent=2)+'\n')
