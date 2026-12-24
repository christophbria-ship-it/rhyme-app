"""Deterministic concurrent-publication and eviction regression fixtures."""
import builtins
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event, Lock
from types import SimpleNamespace
import json
import subprocess
import sys

import engine as module
from engine import Assoc


def test_assoc_ready_sentinel_published_after_all_fields():
    # On the old implementation the second reader deterministically raised
    # AttributeError, because _v was assigned before lyric.
    class DelayedPublication(Assoc):
        def __init__(self):
            self.published=Event()
            self.release=Event()
            super().__init__()

        def __setattr__(self,key,value):
            super().__setattr__(key,value)
            if key=="_v" and value is not None:
                self.published.set()
                self.release.wait(5)

    a=DelayedPublication()
    with ThreadPoolExecutor(2) as pool:
        first=pool.submit(a.vocab)
        assert a.published.wait(5)
        second=pool.submit(lambda:(a.vocab(),len(a.lyric),a.dim,a.per))
        try:
            v,n,dim,per=second.result(timeout=5)
            assert n==len(v["lyric"]) and dim==v["dim"] and per==v["q_per_shard"]
        finally:
            a.release.set()
            first.result(timeout=5)


def test_assoc_concurrent_cold_shards_loaded_once(monkeypatch):
    a=Assoc()
    real_open=builtins.open
    lock=Lock()
    reads=Counter()
    def counted(path,*args,**kwargs):
        if str(path).startswith(str(a.path)+"/"):
            with lock:reads[Path(path).name]+=1
        return real_open(path,*args,**kwargs)
    monkeypatch.setattr(builtins,"open",counted)
    barrier=Barrier(16)
    def request(_):
        barrier.wait(timeout=10)
        return a.query("forget"),len(a.group("EH")),len(a.phrases("EH")),a.lookup("EH","forget")
    with ThreadPoolExecutor(16) as pool:
        results=list(pool.map(request,range(16)))
    assert all(x==results[0] for x in results)
    assert results[0][0] and results[0][1] and results[0][2]
    assert reads["vocab.json"]==reads["g-EH.bin"]==reads["p-EH.json"]==reads["p-EH.bin"]==1
    assert sum(v for k,v in reads.items() if k.startswith("q-"))==1


def test_related_cache_concurrent_eviction_is_bounded_and_per_engine(monkeypatch):
    gate=Barrier(2)
    def fake(self,word,*args,**kwargs):
        if word in {"alpha","beta"}:gate.wait(timeout=5)
        return {"word":word,"source":self.label,"nested":[]}
    monkeypatch.setattr(module,"_related",fake)
    first=SimpleNamespace(label="one",_related_lock=Lock(),_related_cache={
        (str(i),(),()):{"word":str(i)} for i in range(256)})
    second=SimpleNamespace(label="two",_related_lock=Lock(),_related_cache={})
    with ThreadPoolExecutor(2) as pool:
        results=list(pool.map(lambda w:module._related_cached(first,w),["alpha","beta"]))
    assert {r["word"] for r in results}=={"alpha","beta"}
    assert len(first._related_cache)==256
    a=module._related_cached(first,"same")
    b=module._related_cached(second,"same")
    assert a["source"]=="one" and b["source"]=="two"
    a["nested"].append("edit")
    assert module._related_cached(first,"same")["nested"]==[]


def test_structured_server_failure_is_redacted():
    root=Path(__file__).resolve().parents[1]
    script='''from server import report_failure
try:
    raise RuntimeError("private lyric or TOKEN")
except RuntimeError as exc:
    report_failure("GET","/api/related",exc)
'''
    p=subprocess.run([sys.executable,"-c",script],cwd=root,check=True,capture_output=True,text=True)
    assert "private lyric" not in p.stderr and "TOKEN" not in p.stderr
    result=json.loads(p.stderr)
    assert result["route"]=="/api/related" and result["error_type"]=="RuntimeError"
    assert result["severity"]=="error" and result["timestamp"].endswith("+00:00")
    assert result["stack"] and result["line"] and result["function"]
