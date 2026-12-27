"""Audit best-match score tradeoffs and ending variety in both built formats.
Usage: python tools/audit_best_match.py site > report.jsonl
Fixed query cohort at default and full flexibility. Each row is a JSON observation.
"""
from playwright.sync_api import sync_playwright,expect
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
import json,sys
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
h=ThreadingHTTPServer(('127.0.0.1',0),partial(H,directory=sys.argv[1]))
Thread(target=h.serve_forever,daemon=True).start()
queries=['forget','night','light','fire','heart','glow','love','me','you','time','day','life','away','go','home','alone','free','sky','cold','fall','down','back','over','broken','feeling','sorrow','believe','again','begin','stay','through','soul','truth','rough','hell','well','walk','water','never','another','high','slow','snow','low','mind','kind','sun','run','set','debt','ice cream','right now','never mind','think of you','I remember the night','unspoken love']
with sync_playwright() as pw:
 b=pw.chromium.launch()
 for scope in ('','phone/'):
  ctx=b.new_context(viewport={'width':360,'height':780},has_touch=True)
  p=ctx.new_page();p.goto(f'http://127.0.0.1:{h.server_port}/{scope}?w=night')
  expect(p.locator('#status strong')).to_have_text('night',timeout=60000)
  for q in queries:
   rows=p.evaluate("""async q=>{
     const result=[];
     for(const range of [24,100]){
       const opt={range,sort:'score'},data=await SoundSearch.run(q,opt),rows=data.rows;
       const pure=[...rows].sort((a,b)=>Number(!a.strength)-Number(!b.strength)||Number(b.strength===100)-Number(a.strength===100)||b.score-a.score||a.word.localeCompare(b.word));
       const strict=await SoundSearch.run(q,{...opt,sort:'strength'});
       const group=x=>x.strength===100?0:x.strength?1:2;
       const tierBad=rows.some((r,i)=>i&&group(rows[i-1])>group(r));
       const explicitBad=strict.rows.some((r,i)=>i&&strict.rows[i-1].strength<r.strength);
       const pureMap=new Map(pure.map((r,i)=>[r.word,i]));
       let scoreLoss=0,lossExample=null,first10Loss=0,first10Example=null;
       for(let i=0;i<rows.length;i++)if(rows[i].word!==pure[i].word){
         const loss=pure[i].score-rows[i].score;
         if(loss>scoreLoss){scoreLoss=loss;lossExample=[i+1,pure[i].word,pure[i].score,rows[i].word,rows[i].score,pure[i].strength,rows[i].strength,pureMap.get(rows[i].word)+1]}
         if(i<10&&loss>first10Loss){first10Loss=loss;first10Example=lossExample}
       }
       const end=x=>x.word.split(' ').at(-1);
       const distinct10=new Set(rows.slice(0,10).map(end)).size;
       const pureDistinct10=new Set(pure.slice(0,10).map(end)).size;
       let detailBad=0;
       if(SoundSearch.ranking)for(const r of rows.slice(0,20)){
         const sum=SoundSearch.ranking(r).reduce((a,b)=>a+b[1],0);
         if(Math.abs(sum-r.score)>1e-6)detailBad++;
       }
       result.push({q,range,count:rows.length,exact:rows.filter(r=>r.strength===100).length,tierBad,explicitBad,detailBad,
         moved:rows.filter((r,i)=>r.word!==pure[i].word).length,scoreLoss,lossExample,first10Loss,first10Example,distinct10,pureDistinct10,
         top:rows.slice(0,10).map(r=>[r.word,r.strength,r.score,r.m,r.record.conf]),pureTop:pure.slice(0,10).map(r=>[r.word,r.strength,r.score,r.m,r.record.conf])});
     }
     return result
   }""",q)
   for r in rows:print(json.dumps({'scope':scope or 'primary',**r}),flush=True)
 ctx.close()
 b.close()
h.shutdown()
