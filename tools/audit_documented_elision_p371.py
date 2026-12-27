"""Capture full ordered results and historical oracles on a built site."""
import argparse,gzip,hashlib,json,threading
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright,expect

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('site',type=Path);parser.add_argument('output',type=Path)
args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
out=args.output;out.mkdir(exist_ok=True)
accent=next(x['rows'] for x in json.loads((root/'docs/accent-vowel-prefilter-p283.json').read_text())['paired'] if x['trial']==1 and x['variant']=='baseline')
singing=json.loads((root/'docs/singing-prefilter-cases-p363.json').read_text())
cases=[]
for q in ['fizz','buzz','because','cause','horse']:
 for kind in ['Words','All']:
  for names in [False,True]:
   for span in [0,100]:
    cases.append({'q':q,'options':{'focus':'End rhyme','kind':kind,'range':span,'names':names}})
for q in ['fizz','buzz','cause','horse','because']:
 for names in [False,True]:
  cases.append({'q':q,'options':{'focus':'End rhyme','kind':'Words','range':100,'names':names,'clean':True}})
for q in ["'tis","'cause","'cos","'course","forget"]:
 cases.append({'q':q,'options':{'focus':'End rhyme','kind':'All','range':100}})
class H(SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
def canonical(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
with ThreadingHTTPServer(('127.0.0.1',0),partial(H,directory=str(args.site.resolve()))) as s:
 threading.Thread(target=s.serve_forever,daemon=True).start()
 with sync_playwright() as pw:
  b=pw.chromium.launch()
  for scope in ('','phone/'):
   name=scope.strip('/') or 'primary';manifest=[]
   with b.new_context(viewport={'width':360,'height':800},has_touch=True) as c,gzip.open(out/(name+'.jsonl.gz'),'wt',encoding='utf-8') as g:
    p=c.new_page();p.goto(f'http://127.0.0.1:{s.server_port}/{scope}?w=forget')
    expect(p.locator('#status strong')).to_have_text('forget',timeout=60000)
    p.wait_for_function('!!navigator.serviceWorker.controller');c.set_offline(True)
    for i,case in enumerate(cases):
     r=p.evaluate("""async c=>{const r=await SoundSearch.run(c.q,c.options);return {meta:Object.fromEntries(Object.entries(r).filter(([k])=>k!=='rows')),rows:r.rows.map(x=>({...Object.fromEntries(Object.entries(x).filter(([k])=>k!=='record')),record:{conf:x.record.conf,pos:x.record.pos,freq:x.record.freq,syl:x.record.syl,len:x.record.len,tokens:x.record.tokens,lineNumber:x.record.lineNumber,prons:x.record.prons}}))}}""",case)
     g.write(canonical(r)+'\n');manifest.append({'case':case,'rows':len(r['rows']),'digest':digest(r)})
     if i%10==0:print(name,'full',i,len(r['rows']),flush=True)
    accent_rows=[]
    for i,case in enumerate(accent):
     r=p.evaluate("""async c=>{ const r=await SoundSearch.run(c.q,{focus:c.focus,kind:"Words",range:c.range,accent:c.accent});const rows=r.rows.map(x=>[x.word,x.strength,x.score,x.raw,x.adjustedQuery,x.type]);const h=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(rows)));return {rows,digest:Array.from(new Uint8Array(h),x=>x.toString(16).padStart(2,'0')).join('')}}""",case)
     accent_rows.append(r)
    (out/(name+'-accent.json')).write_text(canonical(accent_rows))
    print(name,'accent',sum(len(x['rows']) for x in accent_rows),flush=True)
    srows=[]
    for case in singing:
     r=p.evaluate("""async c=>{const r=await SoundSearch.run(c.q,c.options);return {metadata:{variants:r.variants,last:r.last,performedLast:r.performedLast,missing:r.missing,estimated:r.estimated,informal:r.informal,openingMissing:r.openingMissing,phraseError:r.phraseError},rows:r.rows.map(x=>[x.word,x.strength,x.score,x.type,x.raw,x.adjustedQuery,x.adjustedWord,x.syl,x.m,x.shared,x.on,x.opening||"",!!x.regional,!!x.variant,!!x.fragment,!!x.abbreviation,!!x.vocalExpression,x.genreWord||"",x.dropped||"",x.original])}}""",case)
     srows.append(r)
    (out/(name+'-singing.json')).write_text(canonical(srows))
    print(name,'singing',sum(len(x['rows']) for x in srows),flush=True)
   (out/(name+'-manifest.json')).write_text(json.dumps(manifest,indent=2)+'\n')
  b.close()
 s.shutdown()
