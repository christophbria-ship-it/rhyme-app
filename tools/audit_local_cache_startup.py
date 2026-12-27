"""Experimental local derived-cache timing, not a physical Android measurement."""
import argparse,json,hashlib,base64,threading,tempfile,functools,sys
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from audit_startup_phases import instrument,INIT
from audit_compact_phone_startup import CASES
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
def patch_sw(dest):
 p=dest/'sw.js';s=p.read_text();p.unlink()
 marker='const WORD_INTEGRITY = ';i=s.index(marker)+len(marker);j=s.index(';',i);d=json.loads(s[i:j]);d['api-shim.js']='sha256-'+base64.b64encode(hashlib.sha256((dest/'api-shim.js').read_bytes()).digest()).decode()
 p.write_text(s[:i]+json.dumps(d)+s[j:])
def frame(page):
 return page.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(performance.now()))))')
def case_results(page):
 return page.evaluate("""async cases=>{
 const out=[];
 for(const [q,opt] of cases){
   const r=await SoundSearch.run(q,opt);out.push({query:q,count:r.rows.length,rows:r.rows.map(x=>[x.word,x.strength,x.type,x.score,x.raw,x.adjustedQuery])});
 }
 for(const q of ["forget","orange","does","row","zzqxnight","love"]){
   for(const mode of ["","&verified_words=1"]){
     const r=await(await fetch("api/rhymes?limit=5000&word="+q+mode)).json();delete r.elapsed_ms;out.push({query:q+mode,rows:r});
   }
 }return out;
 }""",CASES)
def test(b,url,variant,width):
 result={'variant':variant,'width':width,'errors':[]}
 with b.new_context(viewport={'width':width,'height':780},has_touch=True,is_mobile=True,device_scale_factor=2) as c:
  page=c.new_page();page.add_init_script(INIT)
  cdp=c.new_cdp_session(page);cdp.send('Emulation.setCPUThrottlingRate',{'rate':4});cdp.send('Performance.enable')
  page.on('pageerror',lambda e:result['errors'].append(str(e)))
  req=[];page.on('request',lambda r:req.append(r.url))
  page.goto(url+'?w=forget')
  expect(page.locator('#status strong')).to_have_text('forget',timeout=120000)
  page.wait_for_function('!!navigator.serviceWorker.controller',timeout=120000)
  result['first_frame_ms']=frame(page)
  if variant=='candidate':
   assert page.evaluate('p272CacheStatus')=='miss'
   prepared_at=len(req)
   result['preparation']=page.evaluate('p272PrepareIndex()')
   result['preparation_requests']=req[prepared_at:]
  c.set_offline(True);req.clear()
  page.reload(wait_until='commit')
  page.wait_for_function('!!window.songSheet',timeout=120000)
  page.locator('#q').fill('forget',timeout=120000)
  result['input_ms']=page.evaluate('performance.now()')
  page.locator('#q').press('Enter')
  expect(page.locator('#status strong')).to_have_text('forget',timeout=120000)
  expect(page.locator('#results .w').first).to_be_visible()
  result['frame_ms']=frame(page)
  result['startup']=page.evaluate("""()=>({marks:Object.fromEntries(performance.getEntriesByType("mark").map(m=>[m.name,m.startTime])),
    tasks:window.phaseTasks,cacheStatus:window.p272CacheStatus||null})""")
  result['offline_resource_requests']=req[:]
  if variant=='candidate':assert result['startup']['cacheStatus']=='hit'
  cdp.send('HeapProfiler.collectGarbage')
  result['retained_heap']=cdp.send('Runtime.getHeapUsage')['usedSize']
  result['checks']=[{'query':r['query'],'count':r.get('count'),'hash':hashlib.sha256(json.dumps(r['rows'],ensure_ascii=False).encode()).hexdigest()} for r in case_results(page)]
  assert not result['errors'],result['errors']
  return result
def run(args):
 rows=[]
 with tempfile.TemporaryDirectory() as t:
  root=Path(t)
  for fmt in args.formats:
   for variant,path in [('baseline',args.baseline),('candidate',args.candidate)]:
    dest=root/f'{fmt}-{variant}';instrument(path/('phone' if fmt=='phone' else ''),dest,fmt=='phone')
    patch_sw(dest)
  srv=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=t));threading.Thread(target=srv.serve_forever,daemon=True).start()
  with sync_playwright() as p:
   b=p.chromium.launch()
   for fmt in args.formats:
    for i,width in enumerate((320,360,412)):
     order=['baseline','candidate'] if i%2==0 else ['candidate','baseline']
     pair=[]
     for variant in order:
      row=test(b,f'http://127.0.0.1:{srv.server_port}/{fmt}-{variant}/',variant,width);row['format']=fmt;rows.append(row);pair.append(row)
      print(fmt,width,variant,'frame',row['frame_ms'],'input',row['input_ms'],'heap',row['retained_heap'],'prep',row.get('preparation'),flush=True)
      args.output.write_text(json.dumps(rows,indent=2))
     assert pair[0]['checks']==pair[1]['checks'],(fmt,width)
   b.close()
  srv.shutdown()
if __name__=="__main__":
 parser=argparse.ArgumentParser(description="Compare fresh and prepared repeat/offline Chromium startup.")
 parser.add_argument("--baseline",type=Path,required=True)
 parser.add_argument("--candidate",type=Path,required=True)
 parser.add_argument("--formats",nargs="+",choices=["primary","phone"],default=["primary","phone"])
 parser.add_argument("--output",type=Path,required=True)
 run(parser.parse_args())
