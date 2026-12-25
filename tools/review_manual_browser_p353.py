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
url=f'http://127.0.0.1:{srv.server_port}/'
results=[]
try:
 with sync_playwright() as p:
  browser=p.chromium.launch()
  for scope,width,height in (('',360,800),('phone/',360,800),('',1366,900),('phone/',320,780)):
   name=('phone' if scope else 'primary')+str(width)
   with browser.new_context(viewport={'width':width,'height':height},has_touch=width<500,accept_downloads=True) as ctx:
    page=ctx.new_page();errors=[];external=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('request',lambda r:external.append(r.url) if not r.url.startswith(url) and not r.url.startswith('data:') else None)
    page.goto(url+scope+'?w=forget')
    expect(page.locator('#status strong')).to_have_text('forget',timeout=60000)
    page.wait_for_function('!!navigator.serviceWorker.controller',timeout=60000)
    ctx.set_offline(True)
    case={'name':name,'scope':scope,'width':width,'height':height,'states':[]}
    def snap(label,selector=None):
     if selector:page.locator(selector).first.scroll_into_view_if_needed()
     else:page.evaluate("scrollTo(0,0)")
     page.wait_for_timeout(180)
     path=out/(name+'-'+label+'.png');page.screenshot(path=str(path))
     visible=page.locator('body').inner_text()
     case['states'].append({'state':label,'file':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'visible_text':visible[:1400],'overflow':page.evaluate('document.documentElement.scrollWidth>innerWidth')})
    snap('01-search')
    page.locator('#filters summary').click();snap('02-filters','#filters summary')
    page.select_option('#kind','Words');page.locator('#range').press('Home')
    expect(page.locator('#status')).to_have_attribute('data-state','done');page.locator('#filters summary').click()
    page.locator('#results .w[data-w="regret"]').click()
    expect(page.locator('#results .w[data-w="regret"]')).to_have_attribute('aria-expanded','true')
    snap('03-detail','#results .w[data-w="regret"]')
    page.locator('#results .rhyme-row').filter(has=page.locator('.w[data-w="regret"]')).locator('.star').click()
    expect(page.locator('#bankCount')).to_have_text('1')
    page.locator('#bankBox summary').click();snap('04-bank','#bankBox summary')
    page.locator('#t-line').click();page.locator('#prevLine').fill('I cannot forget');page.locator('#curLine').fill('I still')
    page.locator('#lineGo').click();expect(page.locator('#lineOut')).not_to_be_empty(timeout=60000)
    snap('05-line')
    snap('06-line-results','#lineOut')
    page.locator('#t-pad').click();draft='[Verse]\nI remember the night\nI live with regret\nI still seek the light\nI cannot forget'
    page.locator('#pad').fill(draft);page.locator('#padPlan').fill('ABAB');expect(page.locator('#padLines')).to_contain_text('night',timeout=60000)
    snap('07-pad');snap('08-analysis','#padLines')
    with page.expect_download() as dl:page.locator('#padSunoDl').click()
    assert dl.value.path().read_bytes()==draft.encode()
    page.reload();expect(page.locator('#pad')).to_have_value(draft,timeout=60000)
    snap('09-offline-reload')
    page.locator('#t-rhymes').click();page.locator('#q').fill('qzxvbnmlk');page.locator('#go').click()
    expect(page.locator('#status strong')).to_have_text('qzxvbnmlk',timeout=60000)
    snap('10-unknown')
    page.locator('#q').fill('night');page.locator('#go').click();expect(page.locator('#status strong')).to_have_text('night',timeout=60000)
    snap('11-recovery')
    if not page.locator('#filters').evaluate('e=>e.open'):page.locator('#filters summary').click()
    page.locator('#night').check();page.locator('#filters summary').click()
    if width==320:page.eval_on_selector("html","e=>e.style.fontSize='130%'")
    snap('12-dark')
    case.update({'errors':errors,'external':external,'exact_export':True,'draft_reloaded':True})
    results.append(case);(out/'review.json').write_text(json.dumps(results,indent=2)+'\n')
    print(name,len(case['states']),errors,external,flush=True)
  browser.close()
finally:srv.shutdown()
