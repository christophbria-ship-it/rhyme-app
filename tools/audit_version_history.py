"""Audit the retained checklist history on an explicitly selected Git ref."""
import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKLIST = "docs/directive-checklist.md"
ENTRY = re.compile(r"^- \[([ x])\] (\d+(?:\.\d+)+) (.+)$")


def parse_checklist(text):
    entries = {}
    for line in text.splitlines():
        if not line.startswith(("- [ ]", "- [x]")):
            continue
        match = ENTRY.fullmatch(line)
        if not match:
            raise ValueError("Malformed checklist entry: " + line)
        status, identifier, description = match.groups()
        if identifier in entries:
            raise ValueError("Duplicate requirement: " + identifier)
        # Evidence/reopening annotations follow the checked requirement's
        # immutable wording, separated by a middle dot.
        entries[identifier] = (status == "x", description.split(" · ", 1)[0])
    if not entries:
        raise ValueError("No checklist requirements")
    return entries


def audit_versions(versions):
    previous = {}
    reopened = []
    records = []
    for commit, text in versions:
        current = parse_checklist(text)
        missing = previous.keys() - current.keys()
        if missing:
            raise ValueError(f"{commit}: removed requirements {sorted(missing)}")
        altered = [i for i in previous.keys() & current.keys() if previous[i][1] != current[i][1]]
        if altered:
            raise ValueError(f"{commit}: changed requirement wording {sorted(altered)}")
        reopened_ids = sorted(i for i, (checked, _) in previous.items() if checked and not current[i][0])
        if reopened_ids:
            reopened.append({"commit": commit, "requirements": reopened_ids})
        records.append({"commit": commit, "requirements": len(current),
                        "checked": sum(ck for ck, _ in current.values())})
        previous = current
    if not records:
        raise ValueError("No retained checklist history")
    return {"revisions": len(records), "first": records[0], "latest": records[-1],
            "added": records[-1]["requirements"] - records[0]["requirements"],
            "reopened": reopened, "removed": 0, "changed_wording": 0, "duplicate_ids": 0}


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default="HEAD", help="Git ref or full commit ID")
    args = parser.parse_args()
    ref = git("rev-parse", "--verify", args.ref + "^{commit}")
    commits = git("log", "--first-parent", "--format=%H", "--reverse", ref, "--", CHECKLIST).splitlines()
    report = audit_versions((sha, git("show", f"{sha}:{CHECKLIST}")) for sha in commits)
    report["ref"] = ref
    report["first_parent_commits"] = int(git("rev-list", "--first-parent", "--count", ref))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
