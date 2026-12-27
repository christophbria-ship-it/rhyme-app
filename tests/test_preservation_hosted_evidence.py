"""Guard recorded successful regression runs during ongoing development."""
import json
import re
from pathlib import Path

def test_preservation_hosted_evidence_p320():
    entries=json.loads((Path(__file__).resolve().parents[1]/"docs/preservation-hosted-p320.json").read_text())
    assert len({e["run_id"] for e in entries})==11
    expected=[(354,692,94),(355,692,94),(356,692,94),(357,693,94),
              (358,693,94),(359,693,94),(360,693,94),(360,693,94),
              (360,693,94),(360,693,94),(361,694,94)]
    for e,counts in zip(entries,expected):
        lines="\n".join(e["summary"])
        assert e["conclusion"]=="success"
        assert tuple(int(x) for x in re.findall(r"(\d+) passed in",lines))==counts
        assert "# pass 15" in lines and "# fail 0" in lines
        assert "STRESS PASS" in lines and float(re.search(r"p99=([0-9.]+)",lines).group(1))<200
