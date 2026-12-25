"""Capture paired actual broad and strict offline name-option queries."""
import argparse,json,threading
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("baseline",type=Path);p.add_argument("candidate",type=Path);p.add_argument("output",type=Path)
a=p.parse_args()
class H(SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
out={}
for mode,site in (("baseline",a.baseline),("candidate",a.candidate)):
 out[mode]={}
 with ThreadingHTTPServer(('127.0.0.1',0),partial(H,directory=str(site.resolve()))) as s:
  threading.Thread(target=s.serve_forever,daemon=True).start()
  with sync_playwright() as pw:
   b=pw.chromium.launch()
   for scope in ('','phone/'):
    with b.new_context(viewport={'width':360,'height':800},has_touch=True) as c:
     page=c.new_page();page.goto(f'http://127.0.0.1:{s.server_port}/{scope}?w=forget')
     expect(page.locator('#status strong')).to_have_text('forget',timeout=60000)
     page.wait_for_function('!!navigator.serviceWorker.controller');c.set_offline(True)
     results=page.evaluate("""async()=>{const out=[]; for(const q of ['survive','alive','forgive','eyes','kids'])for(const range of [0,100])for(const names of [false,true]){
       const r=await SoundSearch.run(q,{kind:'Words',focus:'End rhyme',range,names});
       const rows=r.rows.map(x=>[x.word,x.strength,x.score,x.type,x.raw,x.adjustedQuery,x.adjustedWord,x.record.conf,x.record.pos]);
       const digest=async a=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(a)))),x=>x.toString(16).padStart(2,'0')).join('');
       const targets=rows.map((row,index)=>({index,row})).filter(x=>["mumbai's","dubai's","madrid's"].includes(x.row[0]));
       out.push({q,range,names,count:rows.length,hash:await digest(rows),controls:await digest(rows.filter(r=>!["mumbai's","dubai's","madrid's"].includes(r[0]))),targets});
     }return out}""")
     out[mode][scope or 'primary']=results
   b.close()
  s.shutdown()
 assert out[mode]['primary']==out[mode]['phone/']
for x,y in zip(out['baseline']['primary'],out['candidate']['primary'],strict=True):
 assert (x['q'],x['range'],x['names'])==(y['q'],y['range'],y['names'])
 assert x['controls']==y['controls']
 if not y['names']: assert not y['targets']
assert {e['row'][0] for y in out['candidate']['primary'] if y['names'] for e in y['targets']}=={"mumbai's","dubai's","madrid's"}
a.output.write_text(json.dumps(out,indent=2)+'\n')
print("Verified 20 paired full ordered control digests per format")
