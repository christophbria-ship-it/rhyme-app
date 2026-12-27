"""Retrieve public pre-cutoff candidate revision contents for factual lexical evidence.
Only revision metadata, hashes and recognized lexical markers are retained."""
import argparse,csv,urllib.request,urllib.parse,urllib.error,json,re,hashlib,time,collections
from pathlib import Path
from datetime import datetime,timezone
root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output",type=Path,required=True,help="write/resume sanitized batch packets and final evidence")
out=parser.parse_args().output.resolve()
out.mkdir(parents=True,exist_ok=True)
refs={r['revisionid']:r for r in csv.DictReader(open(root/'docs/wiktionary-reference-p291.tsv'),delimiter='\t') if r['revisionid']}
c=[]
for path in sorted((root/'docs/wiktionary-ancestors-p406').glob('ancestor-candidates-*.tsv')):
 for row in csv.DictReader(path.open(),delimiter='\t'):c.append({**row,**refs[row['current_revisionid']]})
assert len(c)==3103 and len({r['candidate_revisionid'] for r in c})==3103
def sha(data):return hashlib.sha256(data).hexdigest()
def retrieve(rows):
 ids=[x['candidate_revisionid'] for x in rows]
 params={'action':'query','format':'json','formatversion':'2','prop':'revisions','rvprop':'ids|timestamp|content','rvslots':'main','maxlag':'5','revids':'|'.join(ids)}
 req=urllib.request.Request('https://en.wiktionary.org/w/api.php?'+urllib.parse.urlencode(params),headers={'User-Agent':'RhymeAppSourceAudit/1.0 (public historical revision provenance)'})
 for attempt in range(3):
  try:
   with urllib.request.urlopen(req,timeout=40) as f:raw=f.read()
   data=json.loads(raw)
   if data.get('error',{}).get('code')=='maxlag':
    if attempt==2:raise RuntimeError('maxlag')
    time.sleep(5*(attempt+1));continue
   if 'error' in data:raise RuntimeError(data['error'].get('code','api error'))
   return data,sha(raw)
  except urllib.error.HTTPError as e:
   if e.code not in (429,500,502,503,504) or attempt==2:raise
   time.sleep(max(2*(attempt+1),int(e.headers.get('Retry-After','0')) if str(e.headers.get('Retry-After','0')).isdigit() else 0))
def marks(s):
 eng=re.search(r'(?m)^==\s*English\s*==\s*$',s)
 section=s[eng.end():] if eng else ''
 boundary=re.search(r'(?m)^==[^=\n]+==\s*$',section)
 if boundary:section=section[:boundary.start()]
 heads=set(re.findall(r'(?m)^={3,}\s*([A-Za-z][A-Za-z -]{0,45})\s*={3,}\s*$',section))
 accepted={'Adjective','Adverb','Conjunction','Determiner','Interjection','Noun','Numeral','Particle','Phrase','Postposition','Preposition','Pronoun','Proverb','Verb','Idiom','Prefix','Suffix','Proper noun'}
 explicit_idiom=bool(re.search(r'\{\{(?:lb|label|context)\|en\|[^{}\n]*\bidiomatic\b|\[\[Category:English idioms\]\]|\{\{(?:cln|categorize|catlangname)\|en\|[^{}\n]*\bidioms?\b',section,re.I))
 explicit_verb_phrase=bool(re.search(r'\{\{head\|en\|(?:verb phrase|phrasal verb)|\[\[Category:English phrasal verbs\]\]|\{\{(?:cln|categorize|catlangname)\|en\|[^{}\n]*\b(?:phrasal verbs|verb phrases)\b',section,re.I))
 explicit_simile=bool(re.search(r'\{\{(?:lb|label|context|cln|categorize|catlangname)\|en\|[^{}\n]*\bsimiles?\b|\[\[Category:English similes\]\]',section,re.I))
 flags={'I':explicit_idiom,'V':explicit_verb_phrase or 'Verb' in heads,'P':'Proverb' in heads,'S':explicit_simile}
 return bool(eng),sorted(heads&accepted),flags,explicit_verb_phrase
all_rows=[];ledger=[]
for i,start in enumerate(range(0,len(c),40),1):
 group=c[start:start+40];expected={int(x['candidate_revisionid']):x for x in group}
 cache=out/f'batch-{i:03d}.json'
 if cache.exists():
  packet=json.loads(cache.read_text());found=packet['rows'];digest=packet['response_sha256']
 else:
  data,digest=retrieve(group);found=[]
  for page in data.get('query',{}).get('pages',[]):
   for rev in page.get('revisions',[]):
    row=expected[rev['revid']]
    assert page['pageid']==int(row['pageid']) and rev['timestamp']==row['candidate_timestamp']
    s=rev.get('slots',{}).get('main',{}).get('content')
    if s is None:
     found.append({'current_revisionid':row['current_revisionid'],'candidate_revisionid':row['candidate_revisionid'],'pageid':row['pageid'],'candidate_timestamp':row['candidate_timestamp'],'current_category_codes':row['current_category_codes'],'status':'content unavailable','english_section':False,'lexical_headings':'','markers':'','explicit_verb_phrase':False,'content_sha256':''});continue
    eng,heads,flags,explicit=marks(s)
    found.append({'current_revisionid':row['current_revisionid'],'candidate_revisionid':row['candidate_revisionid'],'pageid':row['pageid'],'candidate_timestamp':row['candidate_timestamp'],'current_category_codes':row['current_category_codes'],'status':'content retrieved','english_section':eng,'lexical_headings':'|'.join(heads),'markers':''.join(k for k,v in flags.items() if v),'explicit_verb_phrase':explicit,'content_sha256':sha(s.encode())})
  known={int(r['candidate_revisionid']) for r in found};assert known<=set(expected)
  for rid in set(expected)-known:
   r=expected[rid];found.append({'current_revisionid':r['current_revisionid'],'candidate_revisionid':r['candidate_revisionid'],'pageid':r['pageid'],'candidate_timestamp':r['candidate_timestamp'],'current_category_codes':r['current_category_codes'],'status':'revision not returned','english_section':False,'lexical_headings':'','markers':'','explicit_verb_phrase':False,'content_sha256':''})
  found.sort(key=lambda r:int(r['current_revisionid']))
  cache.write_text(json.dumps({'response_sha256':digest,'rows':found},ensure_ascii=False,separators=(',',':'))+'\n')
  time.sleep(.3)
 assert set(int(r['candidate_revisionid']) for r in found)==set(expected)
 all_rows+=found
 ledger.append({'batch':i,'requested':len(group),'rows':len(found),'response_sha256':digest,'retained_packet_sha256':sha(cache.read_bytes())})
 if i%10==0 or i*40>=len(c):print(i,'batches',len(all_rows),'candidates',flush=True)
assert len(all_rows)==len(c)
all_rows.sort(key=lambda x:int(x['current_revisionid']))
counts=collections.Counter(x['status'] for x in all_rows)
markers_by_cohort={}
for code in sorted(set(r['current_category_codes'] for r in all_rows)):
 rows=[r for r in all_rows if r['current_category_codes']==code]
 markers_by_cohort[code]={'rows':len(rows),'english_section':sum(r['english_section'] for r in rows),'any_lexical_heading':sum(bool(r['lexical_headings']) for r in rows),'all_current_codes_supported_by_markers':sum(bool(code) and set(code)<=set(r['markers']) for r in rows),'explicit_idiom':sum('I' in r['markers'] for r in rows),'verb_or_phrase_heading':sum('V' in r['markers'] for r in rows),'explicit_verb_phrase':sum(r['explicit_verb_phrase'] for r in rows),'proverb_heading':sum('P' in r['markers'] for r in rows),'explicit_simile':sum('S' in r['markers'] for r in rows)}
parts=[]
for i,start in enumerate(range(0,len(all_rows),1000),1):
 path=out/f'historical-content-evidence-{i:02d}.tsv'
 with path.open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(all_rows[0]),delimiter='\t',lineterminator='\n');w.writeheader();w.writerows(all_rows[start:start+1000])
 parts.append({'file':path.name,'count':min(1000,len(all_rows)-start),'sha256':sha(path.read_bytes())})
report={'at':datetime.now(timezone.utc).isoformat(),'candidates':len(c),'statuses':dict(counts),'english_section':sum(r['english_section'] for r in all_rows),'lexical_heading':sum(bool(r['lexical_headings']) for r in all_rows),'markers_by_current_cohort':markers_by_cohort,'batch_ledger':ledger,'parts':parts,'limitation':'These are independently retrieved candidate revision contents at or before the first observed phrase-bank commit, not proof of the original scrape inputs. English verb headings are not proof of phrasal-verb category membership; explicit lexical markers are not a reconstructed category dump. Raw revision content, authors, and license file were not stored. No clearance, completeness, or checklist pass is inferred.'}
(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('batch_ledger','parts')},indent=2))
