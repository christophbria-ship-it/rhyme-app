"""Verified current process scope, not a historical blanket assertion."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"

def test_three_successful_full_hosted_regression_evidence():
    d=json.loads((DOCS/"triple-verification-p351.json").read_text())
    assert 'not a retroactive claim' in d['scope']
    assert len(d['identical_non_test_non_doc_tree'])==64
    assert d['non_test_non_doc_paths']==346
    assert [r['run'] for r in d['hosted']]==[51782642190,51783266227,51784679078]
    assert len({r['commit'] for r in d['hosted']})==3
    assert [sum(r['counts'].values()) for r in d['hosted']]==[1241,1242,1249]
    for r in d['hosted']:
        assert r['job_conclusion']=='success'
        assert any('STRESS PASS' in l for l in r['lines'])
        assert any('# fail 0' in l for l in r['lines'])
    assert d['local_p343']==240
    assert ['7 passed','3 passed','10 passed','10 passed']==[r.split(',')[0] for r in d['local_p349']]
    assert all(r.startswith('11 passed') for r in d['local_p350'])
