"""Keep byte-matched legacy attribution accurate and separate from runtime."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_legacy_source_notice_and_exact_fingerprints():
    evidence=json.loads((ROOT/'docs/legacy-source-provenance-p389.json').read_text())
    assert evidence['not_original_revision_claim']
    assert set(evidence['files'])=={'data/freq.txt','data/ipa_en_US.txt'}
    notice=(ROOT/'data/LEGACY-SOURCES-NOTICE.txt').read_text()
    for path,record in evidence['files'].items():
        f=ROOT/path
        assert f.stat().st_size==record['bytes']
        assert len(f.read_text().splitlines())==record['lines']
        assert digest(f)==record['sha256']==record['upstream_sha256']
        assert record['upstream'] in notice and record['source_commit'] in record['upstream']
    for path,sha in evidence['notice_hashes'].items():
        assert digest(ROOT/path)==sha
        assert Path(path).name in notice
    assert 'https://creativecommons.org/licenses/by-sa/4.0/' in notice
    assert 'no modifications' in notice
    assert 'not distributed by the generated offline app' in notice
    assert 'data/LEGACY-SOURCES-NOTICE.txt' in (ROOT/'README.md').read_text()
    for script in ('build_index.py','build_static.py','build_phone.py','prepare_words.py'):
        source=(ROOT/script).read_text()
        assert 'ipa_en_US.txt' not in source and 'freq.txt' not in source
