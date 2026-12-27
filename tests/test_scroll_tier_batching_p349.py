"""Record the measured partial gain without claiming the scroll gate passed."""
import json
from pathlib import Path

def test_scroll_batching_evidence_keeps_adverse_maxima_and_unchanged_gate():
    d=json.loads((Path(__file__).resolve().parents[1]/'docs/scroll-tier-batching-p349.json').read_text())
    assert d['decision'].startswith('retain')
    assert len(d['series'])==2
    adverse=0
    for series in d['series']:
        for a,b in zip(series['baseline'],series['candidate']):
            assert a['scope']==b['scope'] and a['width']==b['width']==320
            assert a['expectedRows']==b['expectedRows']==1634
            assert a['sticky'] and b['sticky'] and not a['overflow'] and not b['overflow']
            for direction in ('down','up'):
                assert a[direction]['backward']==b[direction]['backward']==0
                assert a[direction]['finalRows']==b[direction]['finalRows']==1634
                assert b[direction]['p95FrameMs']<a[direction]['p95FrameMs']
            assert b['cdpPerfDelta']['ScriptDuration']<a['cdpPerfDelta']['ScriptDuration']
            assert b['cdpPerfDelta']['TaskDuration']<a['cdpPerfDelta']['TaskDuration']
            assert b['down']['p95FrameMs']>33.4
            assert b['down']['maxFrameMs']>250
            adverse+=b['down']['maxFrameMs']>a['down']['maxFrameMs']
    assert adverse==3
    assert sum(d['hosted_p343'][k] for k in ('worker','core','offline','server'))==1241
