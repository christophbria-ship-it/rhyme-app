"""Audit numbered requirement identity, historical retention, and evidence references."""
import collections
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DOCS=ROOT/"docs"
BASE="9953e42f7f7c4099ba4581356f3463b687a47394"
ROW=re.compile(r"^- \[([ x])\] (\d+\.\d+) (.*)$",re.M)
def parse(text):
    rows={}
    for status,key,rest in ROW.findall(text):
        assert key not in rows,key
        description=rest.split(" · ",1)[0]
        labels=[token for label in re.findall(r"\*\*([^*]+)\*\*",rest)
                for token in re.findall(r"P\d+|(?<![A-Za-z0-9])[A-Z](?![A-Za-z0-9])",label)]
        rows[key]={"checked":status=="x","description":description,"refs":labels}
    return rows

def identity(rows):return {k:v["description"] for k,v in rows.items()}
def sha(identity):return hashlib.sha256(json.dumps(identity,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
def headings():
    anchors=collections.defaultdict(list)
    for path in ("acceptance.md","directive-checklist.md","songwriter-release.md","development-checkpoint.md"):
        text=(DOCS/path).read_text()
        for m in re.finditer(r"^#+\s+(P\d+)\b[^\n]*",text,re.M):
            anchors[m[1]].append({"file":path,"heading":m[0]})
    text=(DOCS/"directive-checklist.md").read_text()
    for m in re.finditer(r"^- \*\*([A-Z])\*\* (.*)$",text,re.M):
        anchors[m[1]].append({"file":"directive-checklist.md","heading":"Evidence register: "+m[0]})
    return anchors
def git(*args):return subprocess.check_output(["git",*args],cwd=ROOT,text=True).strip()
def audit():
    path="docs/directive-checklist.md"
    base=parse(git("show",BASE+":"+path));assert len(base)==509
    baseid=identity(base);commits=[BASE]+git("log","--reverse","--format=%H",BASE+"..HEAD","--",path).splitlines()
    retained=[]
    for commit in commits:
        rows=parse(git("show",commit+":"+path))
        assert list(rows)==list(base) and identity(rows)==baseid,commit
        retained.append({"sha":commit,"total":len(rows),"checked":sum(r["checked"] for r in rows.values())})
    current=parse((DOCS/"directive-checklist.md").read_text())
    assert list(current)==list(base) and identity(current)==baseid
    anchors=headings()
    checked={k:r["refs"] for k,r in current.items() if r["checked"]}
    assert all(checked.values()),[k for k,v in checked.items() if not v]
    refs=set(ref for v in checked.values() for ref in v)
    assert refs <= anchors.keys(),refs-anchors.keys()
    recovered={}
    for key,(ref,short) in {"7.7":("P211","3f0f132"),"7.8":("P210","cd3eac2"),"7.12":("P212","b50bcef"),"10.9":("P209","a8542a3"),"12.35":("P224","f0c18b2")}.items():
        commit=git("rev-parse",short)
        before=parse(git("show",commit+"^:"+path))[key]
        after=parse(git("show",commit+":"+path))[key]
        assert not before["checked"] and after["checked"] and not after["refs"]
        assert git("log","-1","--format=%s",commit).startswith(ref+" ")
        assert ref in current[key]["refs"]
        recovered[key]={"commit":commit,"reference":ref}
    return dict(recovered_inline_refs=recovered,baseline=BASE,baseline_count=len(base),baseline_checked=sum(r["checked"] for r in base.values()),
                identity_sha256=sha(baseid),historical_revisions=retained,verified_at_head=git("rev-parse","HEAD"),
                current_count=len(current),current_checked=len(checked),current_open=len(current)-len(checked),
                checked_evidence=checked,evidence_anchors={k:anchors[k] for k in sorted(refs)},
                limitations="Evidence links are traceable; this audit does not re-prove artistic quality, physical handset behavior or every historical test execution.")
if __name__=="__main__":
    print(json.dumps(audit(),indent=2,ensure_ascii=False))
