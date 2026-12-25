"""Bounded, checksum-pinned source acquisition with real atomic local writes."""
import hashlib
import io
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
import pytest
import build_lexicon as lex

@pytest.fixture
def pinned_small(monkeypatch):
    payload=b"exact synthetic archive"
    monkeypatch.setattr(lex,"DIGEST",hashlib.sha256(payload).hexdigest())
    monkeypatch.setattr(lex,"ARCHIVE_BYTES",len(payload))
    sleeps=[]
    monkeypatch.setattr(lex.time,"sleep",sleeps.append)
    return payload,sleeps

def test_wordnet_cached_archive_never_fetches_p335(tmp_path,pinned_small,monkeypatch):
    payload,_=pinned_small
    path=tmp_path/"wordnet.zip";path.write_bytes(payload)
    monkeypatch.setattr(lex.urllib.request,"urlopen",lambda *_a,**_k:pytest.fail("Unnecessary network fetch"))
    assert lex.wordnet_archive(path)==path
    path.write_bytes(b"corrupt")
    with pytest.raises(ValueError,match="checksum mismatch"):
        lex.wordnet_archive(path)
    assert path.read_bytes()==b"corrupt"

def test_wordnet_transient_failures_then_atomic_verified_cache_p335(tmp_path,pinned_small,monkeypatch):
    payload,sleeps=pinned_small;path=tmp_path/"wordnet.zip";calls=[]
    def open_url(url,timeout):
        calls.append((url,timeout))
        if len(calls)==1:
            raise URLError("temporary network problem")
        if len(calls)==2:
            raise HTTPError(url,503,"temporary service error",None,None)
        assert not path.exists()
        return io.BytesIO(payload)
    monkeypatch.setattr(lex.urllib.request,"urlopen",open_url)
    assert lex.wordnet_archive(path)==path and path.read_bytes()==payload
    assert calls==[(lex.URL,lex.ARCHIVE_TIMEOUT)]*3 and sleeps==[1,2]
    assert list(tmp_path.iterdir())==[path]

@pytest.mark.parametrize("code",[403,404])
def test_wordnet_terminal_http_error_no_retry_p335(tmp_path,pinned_small,monkeypatch,code):
    _,sleeps=pinned_small;path=tmp_path/"wordnet.zip";calls=[]
    def open_url(url,timeout):
        calls.append(url);raise HTTPError(url,code,"terminal",None,None)
    monkeypatch.setattr(lex.urllib.request,"urlopen",open_url)
    with pytest.raises(RuntimeError,match=f"HTTP {code}"):
        lex.wordnet_archive(path)
    assert len(calls)==1 and not sleeps and not list(tmp_path.iterdir())

def test_wordnet_transient_exhaustion_no_partial_file_p335(tmp_path,pinned_small,monkeypatch):
    _,sleeps=pinned_small;path=tmp_path/"wordnet.zip";calls=[]
    def open_url(url,timeout):
        calls.append(url);raise TimeoutError("temporary")
    monkeypatch.setattr(lex.urllib.request,"urlopen",open_url)
    with pytest.raises(RuntimeError,match="after 3 attempts"):
        lex.wordnet_archive(path)
    assert len(calls)==3 and sleeps==[1,2] and not list(tmp_path.iterdir())

@pytest.mark.parametrize("kind",["same_size_wrong_digest","too_long"])
def test_wordnet_integrity_failure_never_retry_or_publish_p335(tmp_path,pinned_small,monkeypatch,kind):
    payload,sleeps=pinned_small;path=tmp_path/"wordnet.zip";calls=[]
    wrong=(b"x"*len(payload) if kind=="same_size_wrong_digest" else payload+b"x")
    class TrackingResponse(io.BytesIO):
        def read(self,n=-1):
            calls.append(n);return super().read(n)
    monkeypatch.setattr(lex.urllib.request,"urlopen",lambda *_a,**_k:TrackingResponse(wrong))
    with pytest.raises(ValueError,match="size or checksum"):
        lex.wordnet_archive(path)
    assert calls==[len(payload)+1] and not sleeps and not list(tmp_path.iterdir())

def test_wordnet_atomic_publish_failure_cleans_temporary_p335(tmp_path,pinned_small,monkeypatch):
    payload,_=pinned_small;path=tmp_path/"wordnet.zip"
    monkeypatch.setattr(lex.urllib.request,"urlopen",lambda *_a,**_k:io.BytesIO(payload))
    def fail(src,dst):
        assert Path(src).read_bytes()==payload;raise PermissionError("synthetic write failure")
    monkeypatch.setattr(lex.os,"replace",fail)
    with pytest.raises(PermissionError):
        lex.wordnet_archive(path)
    assert not list(tmp_path.iterdir())

def test_actual_uncached_build_evidence_p335():
    p=json.loads((Path(__file__).resolve().parents[1]/"docs/fresh-wordnet-build-p335.json").read_text())
    assert not p["initial_wordnet_archive_present"] and not p["initial_index_present"]
    assert p["archive_url"]==lex.URL and p["archive_bytes"]==lex.ARCHIVE_BYTES
    assert p["archive_sha256"]==p["candidate_archive_sha256"]==lex.DIGEST
    assert p["candidate_fresh_archive_byte_identical"]
    assert p["cached_index_sha256"]==p["fresh_index_sha256"]
    assert p["built_word_count"]==251515
    assert p["asset_count"]==p["identical_assets"]==p["candidate_assets"]==p["candidate_identical_assets"]==286
    assert not p["differing_assets"] and not p["candidate_differing_assets"]
    assert len(p["asset_hashes"])==286 and all(len(v)==64 for v in p["asset_hashes"].values())
    assert not p["root_cause_of_p328_reproduced"]
