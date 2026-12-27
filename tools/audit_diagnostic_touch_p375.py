"""Reproduce the actual pack status update between a real touch-down/up."""
import argparse,json,threading
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright,expect
p=argparse.ArgumentParser(description=__doc__);p.add_argument('site',type=Path);p.add_argument('out',type=Path);p.add_argument('--assert-report',action='store_true');a=p.parse_args()
class H(SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
results=[]
with ThreadingHTTPServer(('127.0.0.1',0),partial(H,directory=str(a.site.resolve()))) as server:
 threading.Thread(target=server.serve_forever,daemon=True).start()
 with sync_playwright() as pw:
  b=pw.chromium.launch()
  for scope in ('','phone/'):
   for width in (320,360):
    with b.new_context(viewport={'width':width,'height':800},has_touch=True) as c:
     page=c.new_page()
     page.add_init_script("""(()=>{
       window.__p375Events=[];const native=Cache.prototype.keys;
       Cache.prototype.keys=async function(...args){
         if(window.__p375Delay){
          await new Promise(resolve=>window.__p375Release=resolve);
          window.__p375Delay=false;
         }
         return native.apply(this,args);
       };
       for(const name of ['pointerdown','pointerup','click','touchstart','touchend'])
         document.addEventListener(name,e=>{const t=e.target;window.__p375Events.push({type:name,id:t?.id||'',tag:t?.tagName||'',at:performance.now()})},true);
     })()""")
     url=f'http://127.0.0.1:{server.server_port}/{scope}'
     page.goto(url+'?w=forget')
     expect(page.locator('#status strong')).to_have_text('forget',timeout=60000)
     page.wait_for_function('!!navigator.serviceWorker.controller',timeout=60000)
     page.locator('#devicePanel summary').tap()
     page.locator('#pack').tap()
     expect(page.locator('#packState')).to_contain_text('Saved for offline',timeout=60000)
     page.locator('#t-pad').tap();page.locator('#pad').fill('Love in the night\nLight shines bright')
     expect(page.locator('#scheme')).to_contain_text('AA',timeout=30000)
     c.set_offline(True);page.reload()
     expect(page.locator('#pad')).to_have_value('Love in the night\nLight shines bright',timeout=30000)
     expect(page.locator('#scheme')).to_contain_text('AA',timeout=30000)
     # Hold only actual cache enumeration so the real status update happens
     # after a genuine touch-down, without synthesizing any page state.
     # Normalize disclosure state without conflating it with the touch
     # under test. The real toggle handler must invoke pack(false).
     page.evaluate("document.querySelector('#devicePanel').open=false")
     page.wait_for_function("!document.querySelector('#pack').disabled")
     page.evaluate("""async()=>{await new Promise(requestAnimationFrame);
       window.__p375Delay=true;document.querySelector('#devicePanel').open=true}""")
     page.wait_for_function('typeof window.__p375Release==="function"',timeout=15000)
     button=page.locator('#diagnose');button.scroll_into_view_if_needed()
     before=button.bounding_box();assert before is not None
     x=before['x']+before['width']/2;y=before['y']+before['height']/2
     assert page.evaluate('([x,y])=>document.elementFromPoint(x,y)?.id',[x,y])=='diagnose'
     page.evaluate('window.__p375Events=[]')
     session=c.new_cdp_session(page)
     session.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y}]})
     page.evaluate('window.__p375Release()')
     expect(page.locator('#packState')).to_contain_text('All files present',timeout=15000)
     page.evaluate('async()=>{await new Promise(requestAnimationFrame);await new Promise(requestAnimationFrame)}')
     after=button.bounding_box()
     target_after=page.evaluate('([x,y])=>document.elementFromPoint(x,y)?.id',[x,y])
     session.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
     page.evaluate('async()=>{await new Promise(requestAnimationFrame);await new Promise(requestAnimationFrame)}')
     view=page.locator('#devicePanel pre')
     text=view.text_content() or ''
     row={'scope':scope or 'primary','width':width,'before':before,'after':after,'target_after':target_after,'report_visible':view.is_visible(),'report_text':text,'events':page.evaluate('window.__p375Events')}
     results.append(row);print(row,flush=True)
   a.out.write_text(json.dumps(results,indent=2)+'\n')
  b.close()
 server.shutdown()
if a.assert_report:
 assert len(results)==4 and all(r['report_visible'] and json.loads(r['report_text'])['online'] is False for r in results)
