"""Measure encoded HTTP response-body bytes in an isolated local PWA.
Usage: python tools/audit_mobile_transfer.py BUILT_SITE REPORT_JSON ["public, max-age=300"]
Run against snapshots built with the test AI URL. This measures the server's
actual gzip/plain payload bytes (not headers, radio overhead or user bills).
Every trial uses a fresh copied build and dedicated browser context.
"""
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread,Lock
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit,unquote
from collections import Counter
import json,gzip,mimetypes,sys,shutil,time,re
from playwright.sync_api import sync_playwright,expect

root=Path(sys.argv[1])
policy=sys.argv[3] if len(sys.argv)>3 else 'public, max-age=300'
out=Path(sys.argv[2])
result=[]
class Server:
 def __init__(self,root):
  self.root=root;self.phase='cold';self.logs=[];self.lock=Lock();self.cache={}
  me=self
  class H(BaseHTTPRequestHandler):
   def log_message(self,*a):pass
   def do_GET(self):
    path=unquote(urlsplit(self.path).path).lstrip('/')
    if path.startswith('rhyme-app/'):path=path[len('rhyme-app/'):]
    if path.endswith('/') or not path:path+='index.html'
    p=me.root/path
    if not p.is_file(): self.send_error(404);return
    stamp=p.stat().st_mtime_ns
    key=(path,stamp)
    if key not in me.cache:
     raw=p.read_bytes()
     ct=mimetypes.guess_type(path)[0] or 'application/octet-stream'
     if path.endswith('.webmanifest'):ct='application/manifest+json'
     compressed= gzip.compress(raw,compresslevel=6,mtime=0) if ct.startswith('text/') or path.endswith(('.js','.json','.webmanifest','.svg')) else raw
     me.cache[key]=(raw,compressed,ct)
    raw,comp,ct=me.cache[key]
    payload=comp if 'gzip' in self.headers.get('Accept-Encoding','') and comp!=raw else raw
    self.send_response(200);self.send_header('Content-Type',ct);self.send_header('Content-Length',str(len(payload)))
    self.send_header('Cache-Control',policy if not path.endswith('sw.js') else 'no-cache')
    if payload is comp and comp!=raw:self.send_header('Content-Encoding','gzip')
    self.send_header('Vary','Accept-Encoding');self.end_headers()
    try:self.wfile.write(payload)
    except (BrokenPipeError,ConnectionResetError):return
    with me.lock:me.logs.append({'phase':me.phase,'path':path,'encoded':len(payload),'decoded':len(raw),'cache_control':self.headers.get('Cache-Control','')})
  self.http=ThreadingHTTPServer(('127.0.0.1',0),H)
  Thread(target=self.http.serve_forever,daemon=True).start()
 def summary(self):
  result={}
  for phase in ('cold','repeat','pack','pack_repeat','upgrade'):
   logs=[r for r in self.logs if r['phase']==phase]
   paths=Counter(r['path'] for r in logs)
   result[phase]={'requests':len(logs),'encoded':sum(r['encoded'] for r in logs),'decoded':sum(r['decoded'] for r in logs),
    'word_requests':sum('data/words-' in r['path'] for r in logs),
    'data_requests':sum('/data/' in r['path'] or r['path'].startswith('data/') for r in logs),
    'data_encoded':sum(r['encoded'] for r in logs if '/data/' in r['path'] or r['path'].startswith('data/')),
    'duplicate_paths':{k:v for k,v in paths.items() if v>1},'rows':logs}
  return result
with sync_playwright() as pw:
 browser=pw.chromium.launch()
 for scope in ('','phone/'):
  with TemporaryDirectory() as tmp:
   site=Path(tmp)/'site';shutil.copytree(root,site)
   server=Server(site)
   ctx=browser.new_context(viewport={'width':360,'height':780},has_touch=True)
   page=ctx.new_page()
   url=f'http://127.0.0.1:{server.http.server_port}/rhyme-app/{scope}'
   page.goto(url+'?w=forget')
   expect(page.locator('#status strong')).to_have_text('forget',timeout=30000)
   page.wait_for_function('!!navigator.serviceWorker.controller',timeout=60000)
   page.wait_for_function("!!document.querySelector('script[data-build]')")
   page.evaluate('navigator.serviceWorker.ready')
   # Confirm a usable cached shell and complete mandatory precache before phase change.
   page.wait_for_timeout(300)
   old=(site/scope/'sw.js').read_text()
   ver=re.search(r'const VERSION = "([^"]+)"',old).group(1)
   prefix='phone-rhymer-' if scope else 'rhymer-'
   cache=page.evaluate("""async name => (await (await caches.open(name)).keys()).length""",prefix+ver)
   server.phase='repeat'
   page.fill('#q','night');page.press('#q','Enter')
   expect(page.locator('#status strong')).to_have_text('night',timeout=30000)
   page.reload()
   expect(page.locator('#status strong')).to_have_text('night',timeout=30000)
   page.wait_for_timeout(300)
   server.phase='pack'
   page.locator('#devicePanel summary').tap()
   expect(page.locator('#pack')).to_be_enabled()
   page.locator('#pack').click()
   expect(page.locator('#packState')).to_contain_text('Saved for offline',timeout=60000)
   page.wait_for_timeout(300)
   server.phase='pack_repeat'
   page.locator('#pack').click()
   expect(page.locator('#packState')).to_contain_text('Saved for offline',timeout=60000)
   page.wait_for_timeout(300)
   server.phase='upgrade'
   new='p207-upgrade'
   (site/scope/'sw.js').write_text(old.replace('const VERSION = "'+ver+'"','const VERSION = "'+new+'"'))
   html=site/scope/'index.html';html.write_text(html.read_text().replace('data-build="'+ver+'"','data-build="'+new+'"'))
   page.evaluate('navigator.serviceWorker.getRegistration().then(r=>r.update())')
   page.evaluate("""async ([old,next,ver])=>{
      const deadline=Date.now()+60000;
      while(Date.now()<deadline){
       const keys=await caches.keys();
       if(keys.includes(next)&&!keys.includes(old)){
         const current=await new Promise(resolve=>{
          const msg=navigator.serviceWorker;
          const timer=setTimeout(()=>{msg.removeEventListener("message",done);resolve(null)},500);
          function done(e){if(e.data?.version){clearTimeout(timer);msg.removeEventListener("message",done);resolve(e.data.version)}}
          msg.addEventListener("message",done);msg.controller?.postMessage("version");
         });
         if(current===ver&&(await (await caches.open(next)).keys()).length>=36)return true;
       }
       await new Promise(r=>setTimeout(r,200));
      }
      throw Error("Update did not activate: "+JSON.stringify(await caches.keys()));
   }""",[prefix+ver,prefix+new,new])
   page.wait_for_timeout(300)
   ctx.set_offline(True)
   page.goto(url+'?w=forget')
   expect(page.locator('#status strong')).to_have_text('forget',timeout=30000)
   expect(page.locator('#results [data-w="regret"]')).to_be_visible()
   ctx.close()
   result.append({'scope':scope or 'primary','browser':browser.version,'http_cache_policy':policy,'initial_cache_entries':cache,'phases':server.summary()})
   server.http.shutdown()
 browser.close()
out.write_text(json.dumps(result,indent=2))
for r in result:
 print(r['scope'])
 for k,v in r['phases'].items():print(k,{key:value for key,value in v.items() if key not in ('rows','duplicate_paths')},'duplicates',v['duplicate_paths'])
