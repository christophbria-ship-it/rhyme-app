"""Actual offline, cross-format ordered-row audit for reviewed expression spelling equivalents.

Run separately on the exact before/after sites. The full record payload
excludes internal lazy segment caches; every public score, reading,
classification and row order remains in the raw compressed evidence.
"""
import argparse,json,threading,hashlib,gzip
from functools import partial
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright,expect
class H(SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('site',type=Path);parser.add_argument('output',type=Path);args=parser.parse_args()
site=args.site.resolve();out=args.output;out.mkdir(exist_ok=True)
cases=[]
for q in ('question mark','question-mark','gift horse','gift-horse'):
 for kind in ('All','Words','Phrases'):
  for span in (0,100):
   cases.append({'q':q,'options':{'focus':'End rhyme','kind':kind,'range':span}})
 for focus in ('Vowel echoes','Singing','Opening vowel'):
  cases.append({'q':q,'options':{'focus':focus,'kind':'All','range':46}})
 for mode in ('Rhymes and related words','Related words only'):
  cases.append({'q':q,'options':{'focus':'End rhyme','kind':'All','range':46,'mode':mode}})
for q in ('mark','horse','heart','remorse','there','their','night-light','night light','well-being','well being','breakdown','break down','mother-in-law'):
 cases.append({'q':q,'options':{'focus':'End rhyme','kind':'All','range':100}})
cases.extend([{'q':'QUESTION MARK','options':{'focus':'End rhyme','kind':'All','range':100}},
 {'q':'gift‐horse','options':{'focus':'End rhyme','kind':'All','range':100}},
 {'q':'qxzqzq','options':{'focus':'End rhyme','kind':'All','range':100,'readAs':'gift-horse'}},
 {'q':'gift horse','options':{'focus':'End rhyme','kind':'My lyric lines','range':100,'lyrics':'gift-horse\nI carry a gift-horse\nI know remorse\nI run my course'}},
 {'q':'question-mark','options':{'focus':'End rhyme','kind':'My lyric lines','range':100,'lyrics':'question mark\nI leave a question mark\nI know the dark'}}])
with ThreadingHTTPServer(('127.0.0.1',0),partial(H,directory=str(site))) as s:
 threading.Thread(target=s.serve_forever,daemon=True).start()
 with sync_playwright() as pw:
  b=pw.chromium.launch()
  for scope in ('','phone/'):
   name=scope.strip('/') or 'primary';manifest=[]
   with b.new_context(viewport={'width':360,'height':800},has_touch=True) as c, gzip.open(out/(name+'.jsonl.gz'),'wt',encoding='utf-8') as g:
    p=c.new_page();p.goto(f'http://127.0.0.1:{s.server_port}/{scope}?w=forget')
    expect(p.locator('#status strong')).to_have_text('forget',timeout=60000)
    p.wait_for_function('!!navigator.serviceWorker.controller');c.set_offline(True)
    for i,case in enumerate(cases):
     r=p.evaluate("""async c=>{ const r=await SoundSearch.run(c.q,c.options);return {meta:Object.fromEntries(Object.entries(r).filter(([k])=>k!=='rows')),rows:r.rows.map(x=>({...Object.fromEntries(Object.entries(x).filter(([k])=>k!=='record')),record:{conf:x.record.conf,pos:x.record.pos,freq:x.record.freq,syl:x.record.syl,len:x.record.len,tokens:x.record.tokens,lineNumber:x.record.lineNumber,prons:x.record.prons}}))}}""",case)
     data=json.dumps(r,ensure_ascii=False,separators=(',',':'),sort_keys=True)
     g.write(data+'\n');manifest.append({'case':case,'rows':len(r['rows']),'digest':hashlib.sha256(data.encode()).hexdigest()})
     if i%10==0:print(name,i,case,len(r['rows']),flush=True)
   (out/(name+'-manifest.json')).write_text(json.dumps(manifest,indent=2)+'\n')
  b.close()
 s.shutdown()
