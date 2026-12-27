"""Verify staged pytest commands collect exactly the original suite, once each."""
import shlex
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PARTITIONS={
    "core":["tests","--ignore=tests/test_static.py","--ignore=tests/test_ui.py"],
    "offline_browser":["tests/test_static.py"],
    "server_browser":["tests/test_ui.py"],
}


def collect(args):
    completed=subprocess.run([sys.executable,"-m","pytest","--collect-only","-q",*args],
                             cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                             timeout=120,check=False)
    if completed.returncode:
        raise RuntimeError(completed.stdout[-6000:])
    ids=[line for line in completed.stdout.splitlines()
         if line.startswith("tests/") and "::" in line]
    if not ids:
        raise RuntimeError(f"No test node IDs collected: {args}")
    if len(ids)!=len(set(ids)):
        raise RuntimeError(f"Duplicate node IDs within {args}")
    return ids


def verify(full, groups):
    expected=Counter(full)
    actual=Counter(node for group in groups.values() for node in group)
    if expected!=actual:
        missing=sorted((expected-actual).elements())
        duplicate=sorted((actual-expected).elements())
        raise ValueError(f"Partition mismatch: missing={missing}, excess={duplicate}")
    return {name:len(ids) for name,ids in groups.items()}

def verify_workflow_commands(workflow, partitions=PARTITIONS):
    prefix="run: python -m pytest -v "
    actual=Counter(tuple(shlex.split(line.strip()[len(prefix):]))
                   for line in workflow.splitlines() if line.strip().startswith(prefix))
    expected=Counter(tuple(args) for args in partitions.values())
    if actual!=expected:
        raise ValueError("Workflow pytest stages differ from verified partitions")


if __name__=="__main__":
    verify_workflow_commands((ROOT/".github/workflows/test.yml").read_text())
    full=collect(["tests"])
    groups={name:collect(args) for name,args in PARTITIONS.items()}
    print("Exact collection partition:",verify(full,groups),"total",len(full))
