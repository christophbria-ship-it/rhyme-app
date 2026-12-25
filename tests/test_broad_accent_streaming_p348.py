"""Keep adverse paired streaming experiment evidence auditable."""
import json
from pathlib import Path
import statistics

def test_rejected_streaming_preserved_exact_searches_and_adverse_timings():
    data=json.loads((Path(__file__).resolve().parents[1]/'docs/broad-accent-streaming-p348.json').read_text())
    assert data['decision'].startswith('rejected both')
    comparisons=0
    for label, count in [('broad',7),('narrow',10)]:
        entry=data['variants'][label]
        assert entry['source_sha256']!=data['restored_source_sha256']
        for trial in (1,2,3):
            a,b=(next(x['rows'] for x in entry['runs'] if x['trial']==trial and x['variant']==v) for v in ('baseline','candidate'))
            assert len(a)==len(b)==count*2
            for x,y in zip(a,b):
                assert {k:v for k,v in x.items() if k!='ms'}=={k:v for k,v in y.items() if k!='ms'}
                comparisons+=1
        for i,result in enumerate(entry['median_results']):
            a,b=([r['ms'] for run in entry['runs'] if run['variant']==v for r in run['rows'] if r['i']==i] for v in ('baseline','candidate'))
            assert result['baseline_median_ms']==statistics.median(a)
            assert result['candidate_median_ms']==statistics.median(b)
            assert result['faster_pairs']==sum(y<x for x,y in zip(a,b))
        assert any(r['candidate_median_ms']>r['baseline_median_ms'] for r in entry['median_results'][:count if label=='broad' else 6])
    assert comparisons==102
