"""Timing metadata must not mask actual rhyme-result differences."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_http_tail import canonical_response_digest


def fingerprint(payload):
    return canonical_response_digest(json.dumps(payload).encode())


def test_digest_ignores_only_top_level_elapsed_and_object_key_order():
    first = {"elapsed_ms": 1.5, "rows": [{"word": "debt", "score": 100}]}
    second = {"rows": [{"score": 100, "word": "debt"}], "elapsed_ms": 55.75}
    assert fingerprint(first) == fingerprint(second)
    second["rows"][0]["score"] = 99
    assert fingerprint(first) != fingerprint(second)


def test_digest_preserves_row_order_and_nested_timing_fields():
    first = {"elapsed_ms": 1, "rows": [{"word": "debt"}, {"word": "let"}]}
    second = {"elapsed_ms": 2, "rows": first["rows"][::-1]}
    assert fingerprint(first) != fingerprint(second)
    first["rows"][0]["elapsed_ms"] = 2
    different = {"elapsed_ms": 1, "rows": [{"word": "debt", "elapsed_ms": 3}, {"word": "let"}]}
    assert fingerprint(first) != fingerprint(different)


def test_digest_fails_if_expected_timing_metadata_disappears():
    with pytest.raises(KeyError):
        fingerprint({"rows": []})
