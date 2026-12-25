"""Source-reviewed omissions restore exact rows without relaxing old guards."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"

def test_reviewed_omission_delta_scope_p350():
    d=json.loads((DOCS/"vocabulary-oracle-deltas-p350.json").read_text())
    exact={'sett','dinette','croquette','lunette','planchette','roquette','quartette','curette'}
    assert set(d['reviewed_records'])==exact|{'terete','rachet'}
    assert d['total_records']==251515 and d['unchanged_records']==251505
    for word,r in d['reviewed_records'].items():
        assert r['before']['conf']=='g2p' and r['after']['conf']=='dict'
        assert r['before']['freq']==r['after']['freq']
        assert r['review']['url'].startswith('https://') and r['review']['meaning']
        assert any(p.endswith('EH1 T') for p in r['after']['prons'])==(word in exact)
    for scope,cases in d['cases'].items():
        assert set(cases)=={'accent|6','accent|12','accent|13','five|strict:forget','five|named:forget'}
        assert d['counts'][scope]=={'total':52,'before_rows':19898,'after_rows':19939,'unchanged':47}
        for key,c in cases.items():
            assert {r['row'][0] for r in c['added']}==exact|({'terete'} if key=='accent|6' else set())
            assert len(c['order'])==c['before'] and len(c['added'])==c['after']-c['before']
            assert sorted(c['order']+[r['index'] for r in c['added']])==list(range(c['after']))
            assert c['old_js']!=c['new_js']
    assert d['data']['unchanged']==d['phone/data']['unchanged']==116
