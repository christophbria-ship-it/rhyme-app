"""Fail-closed read-only preflight before editing the development branch."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

EXPECTED_BRANCH="development/songwriter-acceptance-20261214"
EXPECTED_ORIGIN="https://github.com/christophbria-ship-it/rhyme-app.git"
PROTECTED={"refs/heads/main":"337dbdcb60e9bf35647c104a1053b53c0a4304b2",
           "refs/heads/preview/chris-p199-20261224":"23d3c6f89ed4a6ef804c14033df16d912b19ae16"}
DEV_REF="refs/heads/"+EXPECTED_BRANCH
BASE_IDENTITY="62930a36807fa309022e7a68a6bcb3f363f74f2bb7d6ace5197665d2119e7fde"
def identity_digest(text):
    rows=re.findall(r"^- \[([ x])\] (\d+\.\d+) (.*)$",text,re.M)
    ids={key:desc.split(" · ",1)[0] for _,key,desc in rows}
    if len(rows)!=509 or len(ids)!=509:
        raise ValueError("Checklist inventory must contain 509 unique items")
    digest=hashlib.sha256(json.dumps(ids,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    return digest,sum(status=="x" for status,_,_ in rows)

def validate(snapshot,expected_queue,expected_head=None):
    checks={
        "correct_repository":snapshot["origin"]==EXPECTED_ORIGIN,
        "correct_branch":snapshot["branch"]==EXPECTED_BRANCH,
        "clean_checkout":not snapshot["dirty"],
        "exact_remote_development":snapshot["remote"].get(DEV_REF)==snapshot["head"],
        "unchanged_protected_refs":all(snapshot["remote"].get(key)==value for key,value in PROTECTED.items()),
        "expected_head":expected_head is None or snapshot["head"]==expected_head,
        "checklist_identity":snapshot["identity_sha256"]==BASE_IDENTITY,
        "expected_queue":snapshot["queue"]==expected_queue,
        "target_open":bool(snapshot["open_target_ids"]),
        "inspected_files_tracked":all(item["tracked"] and item["bytes"]>0 for item in snapshot["inspected"]),
    }
    failed=[key for key,val in checks.items() if not val]
    if failed:
        raise ValueError("Preflight rejected: "+", ".join(failed))
    return checks

def capture(root,inspect=()):
    def git(*args):
        return subprocess.check_output(["git",*args],cwd=root,text=True).strip()
    # Do not fetch, checkout, reset, push or change a ref during preflight.
    origin=git("remote","get-url","origin")
    # Don't contact an unexpected repository even to validate it.
    if origin!=EXPECTED_ORIGIN:
        raise ValueError("Preflight rejected: correct_repository")
    branch=git("branch","--show-current")
    if branch!=EXPECTED_BRANCH:
        raise ValueError("Preflight rejected: correct_branch")
    dirty=git("status","--porcelain")
    if dirty:
        raise ValueError("Preflight rejected: clean_checkout")
    head=git("rev-parse","HEAD")
    remote=dict((r,sha) for sha,r in (line.split() for line in git("ls-remote","origin",DEV_REF,*PROTECTED).splitlines()))
    checklist=(root/"docs/directive-checklist.md").read_text()
    digest,checked=identity_digest(checklist)
    queue_rows=re.findall(r"^\| (\d+) \| ([^|]+) \| ([^|]+) \|$", (root/"docs/dot-priority-queue.md").read_text(),re.M)
    if not queue_rows:
        raise ValueError("No numbered queue")
    queue,requirement,action=queue_rows[-1]
    open_ids=set(re.findall(r"^- \[ \] (\d+\.\d+) ",checklist,re.M))
    targets=re.findall(r"\d+\.\d+",requirement)
    open_target_ids=[key for key in targets if key in open_ids]
    inspected=[]
    for file in inspect:
        path=(root/file).resolve()
        if not path.is_relative_to(root.resolve()):
            raise ValueError("Inspection path outside repository")
        tracked=bool(git("ls-files","--",file))
        content=path.read_bytes()
        inspected.append(dict(path=file,tracked=tracked,bytes=len(content),sha256=hashlib.sha256(content).hexdigest()))
    return dict(origin=origin,branch=branch,dirty=dirty,head=head,tree=git("rev-parse","HEAD^{tree}"),remote=remote,
                identity_sha256=digest,checked=checked,open=509-checked,queue=int(queue),requirement=requirement.strip(),
                queue_action=action.strip(),open_target_ids=open_target_ids,inspected=inspected)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument("--queue",type=int,required=True)
    p.add_argument("--expected-head")
    p.add_argument("--inspect",action="append",default=[])
    args=p.parse_args()
    snapshot=capture(args.root,args.inspect)
    snapshot["checks"]=validate(snapshot,args.queue,args.expected_head)
    print(json.dumps(snapshot,indent=2))

if __name__=="__main__":
    main()
