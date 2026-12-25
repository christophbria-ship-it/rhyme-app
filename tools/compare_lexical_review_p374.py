"""Strict paired lexical review evidence, preserving raw pronunciation and confidence."""
import hashlib,json,pickle,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
baseline,candidate,oldhist,newhist,oldindex,newindex,oldsite,newsite=map(Path,sys.argv[1:])
def read(p):return json.loads(p.read_text())
def canonical(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def write(n,x):(root/'docs'/n).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
src=read(root/'docs/lexical-quality-sources-p374.json');words=set(src['entries'])
A,B=read(baseline),read(candidate)
assert A['primary']==A['phone/'] and B['primary']==B['phone/']
report={'parent':src['parent'],'terms':sorted(words),'formats':{}}
for scope in A:
 a,b=A[scope],B[scope];line_deltas=[];rhyme_deltas=[]
 for x,y in zip(a['lines'],b['lines'],strict=True):
  assert (x['q'],x['current'],x['names'])==(y['q'],y['current'],y['names'])
  r,s=x['response'],y['response']
  assert {k:v for k,v in r.items() if k!='suggestions'}=={k:v for k,v in s.items() if k!='suggestions'}
  for t,old in r['suggestions'].items():
   new=s['suggestions'][t]
   if old==new:continue
   om={v['word']:(i,v) for i,v in enumerate(old)};nm={v['word']:(i,v) for i,v in enumerate(new)}
   assert set(om)==set(nm)
   assert [v for v in old if v['word'] not in words]==[v for v in new if v['word'] not in words]
   changed=[]
   for name,(i,v) in om.items():
    j,w=nm[name]
    if v==w:continue
    assert name in words and not v['pos'] and w['pos']==sorted(src['entries'][name]['pos'])
    assert {k:x for k,x in v.items() if k!='pos'}=={k:x for k,x in w.items() if k!='pos'}
    changed.append({'before_rank':i+1,'after_rank':j+1,'before':v,'after':w})
   line_deltas.append({'q':x['q'],'current':x['current'],'names':x['names'],'tier':t,'changed':changed})
 for x,y in zip(a['rhymes'],b['rhymes'],strict=True):
  if x==y:continue
  assert x['q']==y['q'] and x['options']==y['options']
  r,s=x['response'],y['response'];assert {k:v for k,v in r.items() if k!='rows'}=={k:v for k,v in s.items() if k!='rows'}
  m={v[0]:v for v in r['rows']}
  added=[{'index':i,'row':v} for i,v in enumerate(s['rows']) if v[0] not in m]
  assert {v['row'][0] for v in added}<=words
  assert [v for v in s['rows'] if v[0] in m]==r['rows']
  rhyme_deltas.append({'q':x['q'],'options':x['options'],'added':added,'before':len(r['rows']),'after':len(s['rows'])})
 report['formats'][scope]={'line_cases':len(a['lines']),'rhyme_cases':len(a['rhymes']),'line_before':digest(a['lines']),'line_after':digest(b['lines']),'rhyme_before':digest(a['rhymes']),'rhyme_after':digest(b['rhymes']),'line_deltas':line_deltas,'rhyme_deltas':rhyme_deltas}
assert report['formats']['primary']==report['formats']['phone/']
old,new=pickle.load(oldindex.open('rb')),pickle.load(newindex.open('rb'))
assert old['words']==new['words'] and all(old[k]==new[k] for k in ['idx','suffix','assonsig'])
assert set(old['info'])==set(new['info'])
changes={w:(v,new['info'][w]) for w,v in old['info'].items() if v!=new['info'][w]}
assert set(changes)==words
assert all({k:v for k,v in a.items() if k!='pos'}=={k:v for k,v in b.items() if k!='pos'} for a,b in changes.values())
def manifest(p):
 return {str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file()}
assets={}
for scope in ['','phone/']:
 a,b=(manifest(p/scope/'data') for p in (oldsite,newsite));assert set(a)==set(b) and len(a)==121
 assets[scope or 'primary']={'unchanged':sum(a[k]==b[k] for k in a),'changed':sorted(k for k in a if a[k]!=b[k])}
report['index']={'words':len(old['info']),'pos_only_changes':len(changes),'exact_all_posting_maps':True,'data_assets':assets}
docs=set(read(root/'data/reviewed-words.json'))|set(read(root/'data/informal-words.json'))|set(read(root/'data/contractions.json')['forms'])
old_docs=docs-words
def leads(data,known,info):
 occurrences={}
 for c in data['lines']:
  if c['names']:continue
  for t,rows in c['response']['suggestions'].items():
   for i,r in enumerate(rows,1):
    w=r['word']
    if not r['pos'] and w not in known:
     occurrences.setdefault(w,[]).append([c['q'],c['current'],t,i])
 return [{'word':w,'freq':info[w]['freq'],'conf':info[w]['conf'],'pronunciations':info[w]['prons'],'occurrences':v} for w,v in occurrences.items()]
prev=leads(A['primary'],old_docs,old['info']);after=leads(B['primary'],docs,new['info'])
assert {r['word'] for r in prev}=={r['word'] for r in read(root/'docs/lexical-quality-unclassified-p370.json')['rows']}
assert {r['word'] for r in prev}-{r['word'] for r in after}=={'overclock','overclocked','uninstalled','sussed','farro'}
assert not {r['word'] for r in after}-{r['word'] for r in prev}
report['leads']={'before':len(prev),'after':len(after),'default_suggestions_before':sum(len(t) for c in A['primary']['lines'] if not c['names'] for t in c['response']['suggestions'].values()),'default_suggestions_after':sum(len(t) for c in B['primary']['lines'] if not c['names'] for t in c['response']['suggestions'].values())}
write('lexical-quality-parity-p374.json',report)
write('lexical-quality-unclassified-p374.json',{'scope':'Actual default line-helper cohort; unclassified is not proof of invalidity.','count':len(after),'rows':after})
accent={'parent':src['parent'],'formats':{}};singing={'parent':src['parent'],'formats':{}}
historical=read(root/'docs/singing-prefilter-cases-p363.json')
for f in ('primary','phone'):
 for kind,ledger in [('accent',accent),('singing',singing)]:
  a,b=(read(p/(f+'-'+kind+'.json')) for p in (oldhist,newhist));assert len(a)==len(b)
  changed=[]
  for i,(x,y) in enumerate(zip(a,b,strict=True)):
   if x==y:continue
   m={r[0]:r for r in x['rows']};added=[{'index':j,'row':r} for j,r in enumerate(y['rows']) if r[0] not in m]
   assert {z['row'][0] for z in added}<=words and [r for r in y['rows'] if r[0] in m]==x['rows']
   u={'index':i,'before':len(x['rows']),'after':len(y['rows']),'added':added}
   if kind=='accent':u.update(old_js=x['digest'],new_js=y['digest'])
   else:
    assert x['metadata']==y['metadata'];case=historical[i]
    u.update(index=case['index'],q=case['q'],options=case['options'],old_digest=digest(x),new_digest=digest(y),removed=[],modified=[])
   changed.append(u)
  ledger['formats'][f if kind=='singing' or f=='primary' else 'phone/']={'cases':len(a),'baseline_rows':sum(len(x['rows']) for x in a),'candidate_rows':sum(len(x['rows']) for x in b),'changed':changed}
assert accent['formats']['primary']==accent['formats']['phone/'] and singing['formats']['primary']==singing['formats']['phone']
write('accent-oracle-delta-p374.json',accent);write('singing-oracle-delta-p374.json',singing)
print('index',report['index'],'leads',report['leads'])
print('line tiers',len(report['formats']['primary']['line_deltas']),'rhyme cases',len(report['formats']['primary']['rhyme_deltas']))
print('accent',accent['formats']['primary']['baseline_rows'],accent['formats']['primary']['candidate_rows'])
print('singing',singing['formats']['primary']['baseline_rows'],singing['formats']['primary']['candidate_rows'])
