import argparse,json,threading,hashlib
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
p=argparse.ArgumentParser();p.add_argument('before',type=Path);p.add_argument('after',type=Path);p.add_argument('output',type=Path);args=p.parse_args()
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
def launch(path):
 s=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(path.resolve())))
 threading.Thread(target=s.serve_forever,daemon=True).start();return s
def state(page):
 return page.evaluate("""()=>JSON.parse(deviceStore.getItem('phone-sound-sheet-1'))""")
def result(page):
 return page.evaluate("""()=>({word:document.querySelector('#status strong')?.textContent,status:document.querySelector('#status').innerText,rows:[...document.querySelectorAll('#results .rhyme-row')].map(li=>[li.value,li.querySelector('.w').dataset.w,li.querySelector('.w').innerText]),y:scrollY})""")
def inspect(page,word):
 return page.evaluate("""word=>positionCaptures.filter(x=>x.word===word&&x.state==="done")""",word)
def go(page,word):
 page.fill('#q',word);page.press('#q','Enter')
 expect(page.locator('#status strong')).to_have_text(word,timeout=60000)
 page.wait_for_function("""word=>JSON.parse(deviceStore.getItem('phone-sound-sheet-1')).query===word""",arg=word)
 page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
def scroll_to(page):
 y=page.evaluate("""()=>{
   const y=Math.min(600,document.scrollingElement.scrollHeight-innerHeight);
   scrollTo({top:y,behavior:"instant"});return y;
 }""");assert y>100
 return y
results=[]
with sync_playwright() as pw:
 b=pw.chromium.launch()
 for variant,path in (('baseline',args.before),('candidate',args.after)):
  s=launch(path)
  try:
   with b.new_context(viewport={'width':360,'height':740},has_touch=True) as ctx:
    page=ctx.new_page();base=f'http://127.0.0.1:{s.server_port}/phone/';page.goto(base+'?w=forget')
    expect(page.locator('#status strong')).to_have_text('forget',timeout=60000)
    page.wait_for_function('!!navigator.serviceWorker.controller')
    ctx.set_offline(True)
    page.evaluate("""()=>{
     window.scrollTo({top:0,behavior:"instant"});
     const desc=Object.getOwnPropertyDescriptor(window,"scrollY");
     if(!desc?.get||!desc.configurable)throw Error("scroll fixture unavailable");
     window.positionCaptures=[];
     Object.defineProperty(window,"scrollY",{configurable:true,get(){
       const value=desc.get.call(window);
       if(String(new Error().stack).includes("capturePosition"))positionCaptures.push({
        word:document.querySelector("#status strong")?.textContent,state:document.querySelector("#status").dataset.state,
        rows:document.querySelectorAll("#results .rhyme-row").length,value});
       return value;
     }});
    }""")
    go(page,'nation');first=result(page);a=inspect(page,'nation')
    assert a and first['rows']
    if variant=='baseline':assert any(x['rows']>0 for x in a)
    else:assert all(x['rows']==0 for x in a)
    if variant=='candidate':assert abs(state(page)['y']-first['y'])<=1
    y=scroll_to(page); print(variant,'first scroll',y,flush=True)
    if variant=='candidate':
      page.wait_for_function("""y=>Math.abs(JSON.parse(deviceStore.getItem('phone-sound-sheet-1')).y-y)<2""",arg=y)
    # Existing tab/navigation callbacks still capture actual position, not stale pre-render offset.
    page.evaluate("document.querySelector('#t-pad').click()")
    expect(page.locator('#t-pad')).to_have_attribute('aria-selected','true')
    page.evaluate("document.querySelector('#t-rhymes').click()")
    expect(page.locator('#t-rhymes')).to_have_attribute('aria-selected','true')
    page.wait_for_function("y=>Math.abs(scrollY-y)<2",arg=y)
    page.evaluate("()=>{positionCaptures.length=0}")
    if not page.locator('#filters').evaluate('e=>e.open'):page.locator('#filters summary').tap()
    page.select_option('#sort','alpha')
    page.wait_for_function("""()=>JSON.parse(deviceStore.getItem('phone-sound-sheet-1')).filters.sort==="alpha" """)
    expect(page.locator('#status strong')).to_have_text('nation')
    page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
    second=result(page);aa=inspect(page,'nation')
    if variant=='baseline':assert any(x['rows']>0 for x in aa)
    else:assert any(x['rows']==0 for x in aa)
    assert abs(state(page)['y']-second['y'])<=1
    # Actual tab switch and ordinary offline reload restore the final observed position.
    if page.locator('#filters').evaluate('e=>e.open'):page.locator('#filters summary').tap()
    y2=scroll_to(page)
    page.evaluate("document.querySelector('#t-pad').click()")
    expect(page.locator('#t-pad')).to_have_attribute('aria-selected','true')
    page.evaluate("document.querySelector('#t-rhymes').click()")
    expect(page.locator('#t-rhymes')).to_have_attribute('aria-selected','true')
    page.wait_for_function("y=>Math.abs(scrollY-y)<2",arg=y2)
    page.reload()
    expect(page.locator('#status strong')).to_have_text('nation')
    page.wait_for_function("y=>Math.abs(scrollY-y)<2",arg=y2,timeout=60000)
    restored=result(page);assert restored['rows']
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    results.append({'variant':variant,'new_query_captures':a,'filter_captures':aa,'first':first,'second':second,'restored':restored,'first_movement':y,'second_movement':y2})
    print(variant,'new query captures',a,'same query captures',aa,flush=True)
    args.output.write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
  finally:s.shutdown()
 b.close()
a,b=results
for k in ('first','second','restored'):
 assert {x:y for x,y in a[k].items() if x!='y'}=={x:y for x,y in b[k].items() if x!='y'},k
print('exact rendered ordered lists/status, successful real position recovery',flush=True)
