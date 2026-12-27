from pathlib import Path
import sys,json,argparse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.audit_mobile_search_speed import run,select_profiles,summarize
parser=argparse.ArgumentParser(description='Three actual paired warm mobile-proxy search runs; both formats and reversed order.')
parser.add_argument('--before',type=Path,required=True);parser.add_argument('--after',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args();paths={'baseline':args.before.resolve(),'candidate':args.after.resolve()}
orders=[('baseline','candidate'),('candidate','baseline'),('baseline','candidate')]
rows=[]
for i,order in enumerate(orders,1):
 for v in order:
  r=run(paths[v],1,select_profiles('budget-mobile-proxy'))
  rows.append({'pair':i,'variant':v,**r})
  print(i,v,[(x['format'],x['summary']['typical_nonempty']) for x in r['combined']],flush=True)
  args.output.with_suffix('.partial.json').write_text(json.dumps(rows,indent=2)+'\n')
combined={}
for v in paths:
 combined[v]={}
 for scope in ('static','phone/'):
  samples=[q for r in rows if r['variant']==v for t in r['trials'] if t['format']==scope for q in t['samples']]
  combined[v][scope]=summarize(samples)
args.output.write_text(json.dumps({'order':orders,'rows':rows,'combined':combined},indent=2)+'\n')
