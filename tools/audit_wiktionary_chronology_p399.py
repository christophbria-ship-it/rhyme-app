"""Reconcile recorded current Wiktionary revision IDs against public timestamp metadata.

Consumes saved public API responses only (no page text). Exact title, page ID and
revision ID are validated independently of chronology. A timestamp preceding
the repository's first phrase-bank commit is not proof of historical membership
or that this was the exact original fetched revision.
"""
import argparse,csv,hashlib,json
from collections import Counter,defaultdict
from datetime import datetime
from pathlib import Path

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--reference',type=Path,required=True)
parser.add_argument('--capture',type=Path,required=True)
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--report',type=Path,required=True)
parser.add_argument('--split-dir',type=Path,required=True)
args=parser.parse_args()
cutoff=datetime.fromisoformat('2026-10-21T17:16:55+00:00')
with args.reference.open(encoding='utf-8',newline='') as f:
 rows=list(csv.DictReader(f,delimiter='\t'))
ids=list(dict.fromkeys(r['revisionid'] for r in rows if r['revisionid']))
mapping={};raw_hashes={};missing=[]
for i,start in enumerate(range(0,len(ids),50)):
 path=args.capture/f'batch-{i:04d}.json'
 data=path.read_bytes();raw_hashes[path.name]=hashlib.sha256(data).hexdigest()
 a=json.loads(data);assert a.get('batchcomplete') is True and 'error' not in a
 expected=set(ids[start:start+50]);got=set()
 for page in a['query'].get('pages',[]):
  for r in page.get('revisions',[]):
   key=str(r['revid'])
   assert key in expected and key not in mapping
   got.add(key)
   mapping[key]={'pageid':str(page['pageid']),'title':page['title'],'timestamp':r['timestamp'],'parentid':str(r['parentid'])}
 missing.extend(sorted(expected-got))
assert set(ids)==set(mapping)|set(missing)
counts=Counter();by_phrase=defaultdict(set);mismatches=[];timestamps=[]
out=[]
for row in rows:
 rid=row['revisionid'];r=mapping.get(rid)
 if not rid:status='no_recorded_revision'
 elif not r:status='metadata_unavailable'
 elif row['pageid']!=r['pageid'] or row['current_title']!=r['title']:
  status='page_or_title_mismatch';mismatches.append({'reference':row,'observed':r})
 else:
  t=datetime.fromisoformat(r['timestamp'].replace('Z','+00:00'));timestamps.append(t)
  status='not_later_than_first_commit' if t<=cutoff else 'later_than_first_commit'
 counts[status]+=1;by_phrase[row['historical_normalized_phrase']].add(status)
 out.append({**row,'observed_revision_timestamp':r['timestamp'] if r else '',
             'observed_parent_revisionid':r['parentid'] if r else '',
             'observed_pageid':r['pageid'] if r else '',
             'observed_title':r['title'] if r else '',
             'chronology_status':status})
with args.output.open('w',encoding='utf-8',newline='') as f:
 writer=csv.DictWriter(f,fieldnames=list(out[0]),delimiter='\t',lineterminator='\n')
 writer.writeheader();writer.writerows(out)
report={'first_phrase_commit':'353b8fc622d20f865ef0e0b2a72e3b6b42edc437',
        'commit_timestamp':cutoff.isoformat(),
        'reference_sha256':hashlib.sha256(args.reference.read_bytes()).hexdigest(),
        'output_sha256':hashlib.sha256(args.output.read_bytes()).hexdigest(),
        'source_api':'https://en.wiktionary.org/w/api.php?action=query&prop=revisions&rvprop=ids%7Ctimestamp&format=json&formatversion=2',
        'api_docs':'https://www.mediawiki.org/wiki/API:Revisions/en',
        'reference_rows':len(rows),'distinct_normalized_phrases':len(by_phrase),
        'requested_distinct_revision_ids':len(ids),'observed_revision_ids':len(mapping),
        'missing_revision_ids':missing,'mismatches':mismatches,'row_classifications':dict(sorted(counts.items())),
        'phrase_classification_sets':dict(sorted(Counter('|'.join(sorted(v)) for v in by_phrase.values()).items())),
        'timestamp_min':min(timestamps).isoformat(),'timestamp_max':max(timestamps).isoformat(),
        'capture_hash_sha256':raw_hashes,
        'limitation':'Source metadata chronology only. Earlier revision is a plausible candidate, not proof of original scrape identity, old category membership or original page contents. A newer revision cannot be the exact version already present at the first repository commit. No page content, historical author identity or generated phrase provenance is recovered.'}
# The independently published reference already contains original title,
# source-category and page IDs. Keep an auditable compact metadata sidecar
# keyed by the exact row ordinal and revision ID, rather than duplicate it.
# Full original and observed titles remain in the detailed scratch output or
# in the mismatch report; exact matches are asserted via classification.
args.split_dir.mkdir(parents=True,exist_ok=True)
compact_fields=['reference_row','revisionid','observed_revision_timestamp',
                'observed_parent_revisionid','chronology_status']
parts=[]
for part,start in enumerate(range(0,len(out),2500),1):
 path=args.split_dir/f'revision-chronology-{part:02d}.tsv'
 with path.open('w',encoding='utf-8',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=compact_fields,delimiter='\t',lineterminator='\n')
  writer.writeheader()
  for i,row in enumerate(out[start:start+2500],start+1):
   writer.writerow({'reference_row':i,**{k:row[k] for k in compact_fields[1:]}})
 parts.append({'file':path.name,'first_reference_row':start+1,'row_count':min(2500,len(out)-start),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
report['sidecar_parts']=parts
args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ('capture_hash_sha256','mismatches','missing_revision_ids')},indent=2))
