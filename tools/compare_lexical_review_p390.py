"""Validate name-only source classification against actual paired result inventories."""
import collections,hashlib,json,pickle,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
baseline,candidate,oldhist,newhist,oldindex,newindex,oldsite,newsite=map(Path,sys.argv[1:])
def read(p):return json.loads(p.read_text())
def canonical(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def write(n,x):(root/'docs'/n).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
src=read(root/'docs/lexical-quality-sources-p390.json');words=set(src['entries']);proper={w for w,e in src['entries'].items() if e.get('names_only')}
A,B=read(baseline),read(candidate)
assert A['primary']==A['phone/'] and B['primary']==B['phone/']
report={'parent':src['parent'],'terms':sorted(words),'formats':{}}
for scope in A:
 a,b=A[scope],B[scope];line=[];rhyme=[];fallback=[];removed_names=collections.Counter();optin=set()
 for x,y in zip(a['lines'],b['lines'],strict=True):
  assert (x['q'],x['current'],x['names'])==(y['q'],y['current'],y['names'])
  r,s=x['response'],y['response']
  meta={k:[v,s.get(k)] for k,v in r.items() if k!='suggestions' and v!=s.get(k)}
  if meta:fallback.append({'q':x['q'],'line':x['current'],'names':x['names'],'delta':meta})
  for tier,old in r['suggestions'].items():
   new=s['suggestions'][tier]
   if not x['names']:
    assert not any(v['word'] in proper for v in new)
    removed_names.update(v['word'] for v in old if v['word'] in proper)
   else:
    optin.update(v['word'] for v in new if v['word'] in proper)
   if old==new:continue
   om={v['word']:(i,v) for i,v in enumerate(old)};nm={v['word']:(i,v) for i,v in enumerate(new)}
   added=[{'index':i,'row':v} for name,(i,v) in nm.items() if name not in om]
   removed=[{'index':i,'row':v} for name,(i,v) in om.items() if name not in nm]
   modified=[]
   for name,(i,v) in om.items():
    if name not in nm:continue
    j,w=nm[name]
    if v==w:continue
    assert name in words and not v['pos'] and w['pos']==['n']
    if name!='shes':assert {k:x for k,x in v.items() if k!='pos'}=={k:x for k,x in w.items() if k!='pos'}
    else:assert v['conf']==w['conf']=='derived'
    modified.append({'old_index':i,'new_index':j,'before':v,'after':w})
   assert [v for v in old if v['word'] not in words and v['word'] in nm]==[v for v in new if v['word'] not in words and v['word'] in om]
   line.append({'q':x['q'],'line':x['current'],'names':x['names'],'tier':tier,'added':added,'removed':removed,'modified':modified})
 for x,y in zip(a['rhymes'],b['rhymes'],strict=True):
  if x==y:continue
  assert (x['q'],x['options'])==(y['q'],y['options']);r,s=x['response'],y['response']
  assert {k:v for k,v in r.items() if k!='rows'}=={k:v for k,v in s.items() if k!='rows'}
  om={v[0]:(i,v) for i,v in enumerate(r['rows'])};nm={v[0]:(i,v) for i,v in enumerate(s['rows'])}
  added=[{'index':i,'row':v} for name,(i,v) in nm.items() if name not in om]
  removed=[{'index':i,'row':v} for name,(i,v) in om.items() if name not in nm]
  assert all(e['row'][0] in words for e in added+removed)
  modified=[]
  for name,(i,v) in om.items():
   if name not in nm:continue
   j,w=nm[name]
   if v==w:continue
   assert name in words and not v[9] and w[9]==['n']
   if name!='shes':assert v[:9]==w[:9] and v[10:]==w[10:]
   else:assert v[10:12]==w[10:12] and v[11]=='derived'
   modified.append({'old_index':i,'new_index':j,'before':v,'after':w})
  assert [v for v in r['rows'] if v[0] not in words]==[v for v in s['rows'] if v[0] not in words]
  rhyme.append({'q':x['q'],'options':x['options'],'added':added,'removed':removed,'modified':modified})
 assert set(removed_names)<=proper and {"louie's","jolie's","mcgill's","nepal's"}<=set(removed_names)
 report['formats'][scope]={'line_cases':len(a['lines']),'rhyme_cases':len(a['rhymes']),'line_before':digest(a['lines']),'line_after':digest(b['lines']),'rhyme_before':digest(a['rhymes']),'rhyme_after':digest(b['rhymes']),'line_deltas':line,'rhyme_deltas':rhyme,'fallback':fallback,'removed_names':dict(removed_names),'optin_line_names':sorted(optin)}
assert report['formats']['primary']==report['formats']['phone/']
old,new=pickle.load(oldindex.open('rb')),pickle.load(newindex.open('rb'))
assert old['words']==new['words'] and old['suffix']==new['suffix']
index_proof=read(root/'docs/derived-repair-index-p390.json')
assert index_proof['all_non_shes_posting_ids_exact'] and set(index_proof['records'])==words
changes={w:(v,new['info'][w]) for w,v in old['info'].items() if v!=new['info'][w]}
assert set(changes)==words
for w,(a,b) in changes.items():
 assert a==index_proof['records'][w]['before'] and b==index_proof['records'][w]['after']
def manifest(p):return {str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file()}
assets={}
for scope in ['','phone/']:
 a,b=(manifest(p/scope/'data') for p in (oldsite,newsite));assert set(a)==set(b) and len(a)==121
 assets[scope or 'primary']={'unchanged':sum(a[k]==b[k] for k in a),'changed':sorted(k for k in a if a[k]!=b[k])}
report['index']={'words':len(old['info']),'all_non_shes_posting_ids_exact':True,'pos_only_changes':7,'reading_and_pos_changes':1,'data_assets':assets}
known=set(read(root/'data/reviewed-words.json'))|set(read(root/'data/informal-words.json'))|set(read(root/'data/contractions.json')['forms'])
def leads(data,known,info):
 occurrences={}
 for c in data['lines']:
  if c['names']:continue
  for tier,rows in c['response']['suggestions'].items():
   for i,r in enumerate(rows,1):
    w=r['word']
    if not r['pos'] and w not in known:occurrences.setdefault(w,[]).append([c['q'],c['current'],tier,i])
 return [{'word':w,'freq':info[w]['freq'],'conf':info[w]['conf'],'pronunciations':info[w]['prons'],'occurrences':v} for w,v in occurrences.items()]
prev=leads(A['primary'],known-words,old['info']);after=leads(B['primary'],known,new['info'])
assert {r['word'] for r in prev}=={r['word'] for r in read(root/'docs/lexical-quality-unclassified-p388.json')['rows']}
assert ({r['word'] for r in prev}-{r['word'] for r in after})>=({r['word'] for r in prev}&words)
report['leads']={'before':len(prev),'after':len(after),'new_unclassified':sorted({r['word'] for r in after}-{r['word'] for r in prev}),'other_no_longer_in_cohort':sorted({r['word'] for r in prev}-{r['word'] for r in after}-words),'default_suggestions_before':sum(len(t) for c in A['primary']['lines'] if not c['names'] for t in c['response']['suggestions'].values()),'default_suggestions_after':sum(len(t) for c in B['primary']['lines'] if not c['names'] for t in c['response']['suggestions'].values())}
write('lexical-quality-parity-p390.json',report)
write('lexical-quality-unclassified-p390.json',{'scope':'Actual default line-helper cohort; unclassified is not proof of invalidity.','count':len(after),'rows':after})
histcases=read(root/'docs/singing-prefilter-cases-p363.json')
for kind in ['accent','singing']:
 ledger={'parent':src['parent'],'formats':{}}
 for f in ('primary','phone'):
  a,b=(read(p/(f+'-'+kind+'.json')) for p in (oldhist,newhist));assert len(a)==len(b)
  changed=[]
  for i,(x,y) in enumerate(zip(a,b,strict=True)):
   if x==y:continue
   om={r[0]:(j,r) for j,r in enumerate(x['rows'])};nm={r[0]:(j,r) for j,r in enumerate(y['rows'])}
   added=[{'index':j,'row':r} for w,(j,r) in nm.items() if w not in om]
   removed=[{'index':j,'row':r} for w,(j,r) in om.items() if w not in nm]
   modified=[{'old_index':j,'new_index':nm[w][0],'before':r,'after':nm[w][1]} for w,(j,r) in om.items() if w in nm and r!=nm[w][1]]
   assert all(e['row'][0] in words for e in added+removed) and all(e['before'][0] in words for e in modified)
   assert [r for r in x['rows'] if r[0] not in words]==[r for r in y['rows'] if r[0] not in words]
   u={'index':i,'before':len(x['rows']),'after':len(y['rows']),'added':added,'removed':removed,'modified':modified}
   if kind=='accent':u.update(old_js=x['digest'],new_js=y['digest'])
   else:
    assert x['metadata']==y['metadata'];case=histcases[i]
    u.update(index=case['index'],q=case['q'],options=case['options'],old_digest=digest(x),new_digest=digest(y))
   changed.append(u)
  ledger['formats'][f if kind=='singing' or f=='primary' else 'phone/']={'cases':len(a),'baseline_rows':sum(len(x['rows']) for x in a),'candidate_rows':sum(len(x['rows']) for x in b),'changed':changed}
 assert ledger['formats']['primary']==ledger['formats']['phone/' if kind=='accent' else 'phone']
 write(kind+'-oracle-delta-p390.json',ledger)
 print(kind,ledger['formats']['primary']['baseline_rows'],ledger['formats']['primary']['candidate_rows'],[(d['index'],len(d['added']),len(d['removed']),len(d['modified'])) for d in ledger['formats']['primary']['changed']])
print('leads',report['leads'],'line tiers',len(report['formats']['primary']['line_deltas']),'rhyme cases',len(report['formats']['primary']['rhyme_deltas']),'removed names',sum(report['formats']['primary']['removed_names'].values()))
