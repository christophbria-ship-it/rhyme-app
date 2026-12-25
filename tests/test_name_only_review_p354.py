"""Keep the explicit source-backed proper-name fixes and unaffected rows."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/'docs'

def test_name_only_review_evidence_p354():
    d=json.loads((DOCS/'name-only-review-p354.json').read_text())
    names={'bernadette','juliette','antoinette','pinochet','deseret','henriette','nicolette','violette','mariette','nicolet','hilton-head'}
    assert set(d['reviewed_records'])==names
    assert d['total_records']==251515 and d['unchanged_records']==251504
    for w,r in d['reviewed_records'].items():
        assert r['review']['names_only'] and r['before']['pos']==[] and r['after']['pos']==['n']
        assert all(r['before'][k]==r['after'][k] for k in r['before'] if k!='pos')
    for scope,counts in d['counts'].items():
        assert counts=={'oracle_total':52,'oracle_unchanged':51,'line_total':10,'line_unchanged':8}
        c=d['cases'][scope]['five|named:forget']
        assert {r['row'][0] for r in c['added']}==names-{'hilton-head'}
        assert sorted(c['order']+[r['index'] for r in c['added']])==list(range(c['after']))
        a,b=(d['line'][scope]['line|I cannot forget|false'][v] for v in ('before','after'))
        removed=set()
        for tier,rows in a['suggestions'].items():
            removed|={r['word'] for r in rows if r['word'] in names}
            assert [r for r in rows if r['word'] not in names]==b['suggestions'][tier]
        assert removed==names
        a,b=(d['line'][scope]['line|I cannot forget|true'][v] for v in ('before','after'))
        for tier,rows in a['suggestions'].items():
            old={r['word']:r for r in rows};new={r['word']:r for r in b['suggestions'][tier]}
            assert old.keys()==new.keys()
            for w,r in old.items():
                assert all(r[k]==new[w][k] for k in r if k!='pos')
                assert new[w]['pos']==(['n'] if w in names else r['pos'])
