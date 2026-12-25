"""Replay the archived metadata-only ancestor lookup and emit compact exact proof.

Use P291 reference rows + P399 sidecars to reconstruct starting revision
metadata, then replay the saved sequential parent-query responses. No live
network calls; no revision content, author data or private account state.
"""
import argparse,csv,json,hashlib
from collections import Counter
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--reference',type=Path,required=True)
p.add_argument('--chronology',type=Path,required=True)
p.add_argument('--capture',type=Path,required=True)
p.add_argument('--output-dir',type=Path,required=True)
p.add_argument('--report',type=Path,required=True)
args=p.parse_args()
cutoff='2026-10-21T17:16:55Z'
def read_tsv(path):
 with path.open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f,delimiter='\t'))
refs=read_tsv(args.reference)
starts={}
for name in sorted(args.chronology.glob('revision-chronology-*.tsv')):
 for meta in read_tsv(name):
  i=int(meta['reference_row']);ref=refs[i-1];key=meta['revisionid']
  assert key==ref['revisionid']
  if key:
   assert key not in starts
   starts[key]={'pageid':int(ref['pageid']),'title':ref['current_title'],'timestamp':meta['observed_revision_timestamp'],'parentid':int(meta['observed_parent_revisionid'])}
assert len(starts)==13144
later={k:v for k,v in starts.items() if v['timestamp']>cutoff}
assert len(later)==3103
mapping=dict(starts);attempted=set(mapping);missing=set();raw_hashes={}
def trace(origin):
 first=later[origin];cur=origin;chain=[];seen=set()
 while True:
  if cur in seen:return {'status':'cycle','chain':chain}
  seen.add(cur);r=mapping.get(cur)
  if not r:return {'status':'unavailable' if cur in attempted else 'need_parent','chain':chain,'next':cur}
  if r['pageid']!=first['pageid'] or r['title']!=first['title']:
   return {'status':'page_or_title_mismatch','chain':chain,'next':cur}
  if chain and r['timestamp']>mapping[chain[-1]]['timestamp']:
   return {'status':'nonmonotonic_timestamp','chain':chain,'next':cur}
  chain.append(cur)
  if r['timestamp']<=cutoff:return {'status':'candidate_at_or_before_cutoff','chain':chain,'candidate':cur}
  parent=str(r['parentid'])
  if parent=='0':return {'status':'no_parent_before_cutoff','chain':chain}
  cur=parent
round_ledger=[]
for i in range(1,41):
 traces={k:trace(k) for k in later}
 pending=sorted({v['next'] for v in traces.values() if v['status']=='need_parent'},key=int)
 if not pending:break
 round_ledger.append({'round':i,'pending':len(pending),'statuses':dict(sorted(Counter(t['status'] for t in traces.values()).items()))})
 for j,start in enumerate(range(0,len(pending),50)):
  batch=set(pending[start:start+50]);path=args.capture/f'round-{i:02d}-batch-{j:04d}.json'
  b=path.read_bytes();raw_hashes[path.name]=hashlib.sha256(b).hexdigest()
  a=json.loads(b);assert 'error' not in a and a.get('batchcomplete') is True
  found=set()
  for page in a['query'].get('pages',[]):
   for r in page.get('revisions',[]):
    key=str(r['revid']);assert key in batch and key not in found and key not in mapping
    found.add(key);mapping[key]={'pageid':page['pageid'],'title':page['title'],'timestamp':r['timestamp'],'parentid':r['parentid']}
  missing.update(batch-found);attempted.update(batch)
traces={k:trace(k) for k in later}
assert len(raw_hashes)==len(list(args.capture.glob('round-*-batch-*.json')))
args.output_dir.mkdir(parents=True,exist_ok=True)
parts=[]
def write_parts(stem,fields,rows):
 for part,start in enumerate(range(0,len(rows),1500),1):
  path=args.output_dir/f'{stem}-{part:02d}.tsv'
  with path.open('w',encoding='utf-8',newline='') as f:
   writer=csv.DictWriter(f,fieldnames=fields,delimiter='\t',lineterminator='\n');writer.writeheader();writer.writerows(rows[start:start+1500])
  parts.append({'file':path.name,'first_row':start+1,'row_count':min(1500,len(rows)-start),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
origins=[]
for k,t in sorted(traces.items(),key=lambda kv:int(kv[0])):
 selected=t.get('candidate','');origins.append({'current_revisionid':k,'status':t['status'],'candidate_revisionid':selected,
  'candidate_timestamp':mapping[selected]['timestamp'] if selected else '',
  'chain':'|'.join(t['chain']),'unresolved_next':t.get('next','')})
write_parts('ancestor-candidates',list(origins[0]),origins)
used={rid for t in traces.values() for rid in t['chain']}
# Include every attempted return, even if not part of a valid chain.
# Existing P399 start revisions are already available from the base sidecar.
new_ids=set(mapping)-set(starts)
meta=[]
for k in sorted(new_ids,key=int):
 r=mapping[k];meta.append({'revisionid':k,**r})
write_parts('ancestor-metadata',list(meta[0]),meta)
report={'cutoff':cutoff,'first_phrase_commit':'353b8fc622d20f865ef0e0b2a72e3b6b42edc437',
 'reference_sha256':hashlib.sha256(args.reference.read_bytes()).hexdigest(),
 'original_later_ids':len(later),'new_observed_revision_ids':len(new_ids),'used_revision_ids':len(used),
 'missing_ids':sorted(missing,key=int),'statuses':dict(sorted(Counter(t['status'] for t in traces.values()).items())),
 'chain_length_max':max(len(t['chain']) for t in traces.values()),
 'round_ledger':round_ledger,'parts':parts,'capture_sha256':raw_hashes,
 'limitation':'Candidate is the nearest accessible parent-chain revision at or before first repository commit. It may still postdate the real scrape; current page title is not historical title, old category membership is unknown, page contents and authors are not recovered, and legal clearance is not inferred.'}
args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('capture_sha256','parts')},indent=2))
