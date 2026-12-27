"""Coverage audit measures missing data honestly instead of filling gaps."""
import json
from pathlib import Path

from tools.audit_vocabulary_categories import meaning_flags, measure

ROOT=Path(__file__).resolve().parents[1]


def test_frozen_vocabulary_sample_denominators():
    samples=json.loads((ROOT/"docs/vocabulary-audit-samples.json").read_text())
    assert list(samples)==[f"2.{i}" for i in range(2,34)]
    assert all(len(v["samples"])==len(set(v["samples"])) and v["source"] for v in samples.values())
    assert len(samples["2.2"]["samples"])==1000
    assert samples["2.2"]["samples"]==list(dict.fromkeys(
        line.split()[0] for line in (ROOT/"data/freq.txt").read_text().splitlines() if line.strip()))[:1000]
    assert len(samples["2.6"]["samples"])==73
    assert len(samples["2.7"]["samples"])==92
    assert len(samples["2.9"]["samples"])==87
    assert len(samples["2.25"]["samples"])==39


def test_meaning_coverage_requires_real_sense_or_documented_evidence():
    senses={"walk":[["verb","Move on foot",["stroll"],[]]],
             "cat":[["noun","Animal",["feline"],[]]]}
    forms={"walked":[["verb","walk"]],"cats":[["noun","cat"]],"mislinked":[["noun","walk"]]}
    assert meaning_flags("walked",senses,forms)["wordnet_synonym"]
    assert meaning_flags("cats",senses,forms)["meaning"]
    assert not meaning_flags("mislinked",senses,forms)["meaning"]
    assert meaning_flags("braai",{}, {})["source_review"]
    assert meaning_flags("can't",{}, {})["meaning"]  # documented expansion
    assert not meaning_flags("zzqxnever",{}, {})["meaning"]


def test_coverage_counts_estimates_and_real_definitions_separately(engine):
    samples={"test":{"kind":"lexical","label":"fixture",
                     "samples":["cat","braai","zzqxnever","vlog"]},
             "number":{"kind":"number","label":"fixture","samples":["42"]},
             "phones":{"kind":"phoneme","label":"fixture","samples":["AA","ZZ"]}}
    rows,expect,numbers,inventory=measure(engine,samples,{"cat":[["noun","Animal",["feline"],[]]]},{})
    assert rows["test"]["samples"]==4
    assert rows["test"]["known"]==rows["test"]["eligible"]==2
    assert rows["test"]["meaning"]==2 and rows["test"]["wordnet_synonym"]==1
    assert rows["test"]["missing"]==["zzqxnever","vlog"]
    assert expect["vlog"]["confidence"]=="g2p" and not expect["vlog"]["eligible"]
    assert numbers["42"]["words"]==["forty","two"] and numbers["42"]["known"]
    assert rows["phones"]["missing"]==["ZZ"]
    assert len(inventory["phonemes"])==39
