"""Keep the actual manual review and unresolved product findings distinct."""
import json
from pathlib import Path
DOCS=Path(__file__).resolve().parents[1]/"docs"

def test_manual_browser_review_process_evidence():
    d=json.loads((DOCS/"manual-browser-review-p353.json").read_text())
    assert 'not native A16' in d['scope']
    assert {x['name'] for x in d['main']}=={'primary360','primary1366','phone360','phone320'}
    assert sum(len(x['states']) for x in d['main'])==48
    assert len(d['supplemental_initial'])==len(d['supplemental_confirm'])==8
    for x in d['main']:
        assert not x['errors'] and not x['external'] and x['exact_export'] and x['draft_reloaded']
        assert all(not s['overflow'] and len(s['sha256'])==64 for s in x['states'])
        result=next(s['visible_text'] for s in x['states'] if s['state']=='06-line-results')
        assert all(w in result for w in ('bernadette','juliette','antoinette'))
    assert len(d['findings_open'])==3
    assert any('ellipsized' in x['observation'] for x in d['manual_observations'])
