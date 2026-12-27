"""Verify and write exact reversible evidence for P371 from two captured sites."""
import gzip,hashlib,json,sys
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parents[1]
base,candidate,rank_path=map(Path,sys.argv[1:4])
parent='c08b42e969d53248a78ce0300507294eada31393'
words={"'cause","'cos","'tis","'course"}
def load(p):return json.loads(p.read_text())
def dump(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True)
def digest(x):return hashlib.sha256(dump(x).encode()).hexdigest()
def rows(p):return [json.loads(s) for s in gzip.open(p,'rt',encoding='utf-8')]
def write(name,x):(root/'docs'/name).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
rank=load(rank_path)
audit={'parent':parent,'scope':'Exact 55 paired offline complete result comparisons, reviewed leading elisions only.','sources':{},'formats':{}}
for file in ('informal-words','reviewed-words'):
 for w,v in load(root/'data'/f'{file}.json').items():
  if w in words:audit['sources'][w]=v
assert set(audit['sources'])==words
accent={'parent':parent,'formats':{}}
singing={'parent':parent,'scope':'Exact historical P363 Singing additions only; reversible ordered row evidence.','formats':{}}
cases=load(root/'docs/singing-prefilter-cases-p363.json')
prior_a=load(root/'docs/accent-oracle-delta-p370.json')['formats']
prior_s=load(root/'docs/singing-oracle-delta-p370.json')['formats']
cross={}
for fmt in ('primary','phone'):
 a,b=(rows(p/(fmt+'.jsonl.gz')) for p in (base,candidate))
 ma,mb=(load(p/(fmt+'-manifest.json')) for p in (base,candidate))
 assert len(a)==len(b)==len(ma)==len(mb)==55
 changed=[];counter=Counter();cross[fmt]=[]
 for i,(old,new,x,y) in enumerate(zip(a,b,ma,mb)):
  assert x['case']==y['case'] and old['meta']==new['meta']
  assert digest(old)==x['digest'] and digest(new)==y['digest']
  oldby={v['word']:v for v in old['rows']};newby={v['word']:v for v in new['rows']}
  assert len(oldby)==len(old['rows']) and len(newby)==len(new['rows'])
  assert all(newby[w]==v for w,v in oldby.items())
  additions=[{'index':j,'row':v} for j,v in enumerate(new['rows']) if v['word'] not in oldby]
  assert all(v['row']['word'] in words for v in additions)
  if x['case']['options'].get('names'):assert old==new
  if additions:
   counter.update(v['row']['word'] for v in additions);changed.append({'index':i,'case':x['case'],'before':x['rows'],'after':y['rows'],'old_digest':x['digest'],'new_digest':y['digest'],'added':additions})
  else:assert old==new
  # Ignore one existing internal primary-only field, not any user-visible value.
  cross[fmt].append([{k:v for k,v in r.items() if k!='favored'} for r in new['rows']])
 assert rank[fmt]['cases']==len(changed)
 audit['formats'][fmt]={'cases':55,'before':sum(x['rows'] for x in ma),'after':sum(x['rows'] for x in mb),'unchanged':55-len(changed),'name_enabled_cases':sum(bool(x['case']['options'].get('names')) for x in ma),'additions':dict(counter),'changing_cases':changed,'ranking':rank[fmt]}
 aa,bb=(load(p/(fmt+'-accent.json')) for p in (base,candidate))
 assert len(aa)==len(bb)==24
 delta=[]
 for i,(old,new) in enumerate(zip(aa,bb)):
  arows,brows=old['rows'],new['rows'];prior=next((v for v in prior_a['phone/' if fmt=='phone' else 'primary']['changed'] if v['index']==i),None)
  if prior:assert old['digest']==prior['new_js'] and len(arows)==prior['after']
  before={v[0]:v for v in arows};added=[{'index':j,'row':v} for j,v in enumerate(brows) if v[0] not in before]
  assert all(x['row'][0] in words for x in added)
  assert [v for v in brows if v[0] in before]==arows
  if added:delta.append({'index':i,'before':len(arows),'after':len(brows),'old_js':old['digest'],'new_js':new['digest'],'added':added})
  else:assert old==new
 accent['formats']['phone/' if fmt=='phone' else 'primary']={'cases':24,'baseline_rows':sum(len(x['rows']) for x in aa),'candidate_rows':sum(len(x['rows']) for x in bb),'changed':delta}
 aa,bb=(load(p/(fmt+'-singing.json')) for p in (base,candidate))
 assert len(aa)==len(bb)==len(cases)==12
 delta=[]
 for case,old,new in zip(cases,aa,bb):
  i=case['index'];arows,brows=old['rows'],new['rows'];assert old['metadata']==new['metadata']
  prior=next((v for v in prior_s[fmt]['changed'] if v['index']==i),None)
  if prior:assert digest(old)==prior['new_digest'] and len(arows)==prior['after']
  before={v[0]:v for v in arows};added=[{'index':j,'row':v} for j,v in enumerate(brows) if v[0] not in before]
  assert all(x['row'][0] in words for x in added)
  assert [v for v in brows if v[0] in before]==arows
  if added:delta.append({'index':i,'q':case['q'],'options':case['options'],'before':len(arows),'after':len(brows),'old_digest':digest(old),'new_digest':digest(new),'added':added,'removed':[],'modified':[]})
  else:assert old==new
 singing['formats'][fmt]={'cases':12,'baseline_rows':sum(len(x['rows']) for x in aa),'candidate_rows':sum(len(x['rows']) for x in bb),'changed':delta}
 print(fmt,{k:v for k,v in audit['formats'][fmt].items() if k!='changing_cases'},'accent',[(d['index'],[e['row'][0] for e in d['added']]) for d in accent['formats']['phone/' if fmt=='phone' else 'primary']['changed']],'singing',[(d['index'],[e['row'][0] for e in d['added']]) for d in delta])
assert cross['primary']==cross['phone']
write('documented-leading-elisions-p371.json',audit)
write('accent-oracle-delta-p371.json',accent)
write('singing-oracle-delta-p371.json',singing)
