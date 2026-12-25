"""Reconstruct current Wiktionary candidate reference table from saved public API metadata."""
import argparse
import collections
import csv
import hashlib
import io
import json
import re
from pathlib import Path

CATEGORIES = ("English_idioms", "English_similes", "English_proverbs", "English_phrasal_verbs")
CODES = {"English_idioms": "I", "English_similes": "S", "English_proverbs": "P", "English_phrasal_verbs": "V"}


def historical_clean(s):
    s = s.lower().replace("’", "'").replace("‘", "'").strip()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z' \-]", " ", s)).strip()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def audit(snapshot, phrases):
    raw_phrases = phrases.read_bytes()
    words = sorted(s for s, src in (line.split("\t") for line in raw_phrases.decode().splitlines()) if src == "wikt")
    if len(set(words)) != len(words):
        raise ValueError("Duplicate historical phrase")
    wanted = set(words)
    index = collections.defaultdict(dict)
    source_hashes = {}
    counts = {}
    cross_category = {}

    def read(p):
        body = p.read_bytes()
        source_hashes[str(p.relative_to(snapshot))] = sha(body)
        return json.loads(body)

    for category in CATEGORIES:
        parts = sorted((snapshot/"snapshot").glob(f"{category}-*.json"))
        seen = set()
        if not parts:
            raise ValueError(f"Missing category {category}")
        for i, part in enumerate(parts):
            if part.name != f"{category}-{i:03}.json":
                raise ValueError("Missing batch")
            j = read(part)
            if bool(j.get("continue")) != (i < len(parts)-1):
                raise ValueError("Incomplete continuation sequence")
            for page in j["query"]["pages"]:
                pid, rev, title = page["pageid"], page["lastrevid"], page["title"]
                if pid in seen or page["ns"] != 0 or rev <= 0:
                    raise ValueError("Unexpected category record")
                seen.add(pid)
                old = cross_category.setdefault(pid, (title, rev))
                if old != (title, rev):
                    raise ValueError("Page changed while traversing categories")
                key = historical_clean(title)
                if key in wanted:
                    value = index[key].setdefault(pid, [title, rev, set()])
                    value[2].add(CODES[category])
        counts[category] = len(seen)
    capture = read(snapshot/"snapshot-meta.json")
    if counts != {k:v["pages"] for k,v in capture["categories"].items()}:
        raise ValueError("Category ledger count mismatch")
    table = []
    category_unique = category_ambiguous = category_missing = alternate_title = 0
    missing = set()
    for word in words:
        found = index.get(word, {})
        if not found:
            category_missing += 1
            missing.add(word)
            continue
        label = "category_unique" if len(found) == 1 else "category_ambiguous"
        if len(found) == 1:
            category_unique += 1
            alternate_title += next(iter(found.values()))[0] != word
        else:
            category_ambiguous += 1
        for pid, (title,rev,cats) in sorted(found.items()):
            table.append((word,label,pid,rev,title,"".join(sorted(cats))))
    original_missing = sorted(missing)
    direct = read(snapshot/"missing-direct-False.json")
    followed = read(snapshot/"missing-direct-True.json")
    redirects = {x["from"]:x["to"] for x in followed["query"].get("redirects",[])}
    targets = {p["title"]:p for p in followed["query"]["pages"] if "lastrevid" in p}
    direct_count = redirect_count = search_count = 0
    for page in direct["query"]["pages"]:
        title = page["title"]
        key = historical_clean(title)
        if key not in missing or "lastrevid" not in page:
            continue
        if "redirect" in page:
            target = targets[redirects[title]]
            table.append((key,"current_redirect",page["pageid"],page["lastrevid"],title,""))
            table.append((key,"redirect_target",target["pageid"],target["lastrevid"],target["title"],""))
            redirect_count += 1
        else:
            table.append((key,"current_title_outside_categories",page["pageid"],page["lastrevid"],title,""))
            direct_count += 1
        missing.remove(key)
    search_ids = set()
    for i in range(4):
        j = read(snapshot/f"missing-search-{i}.json")
        search_ids.update(p["pageid"] for p in j["query"]["search"])
    for page in read(snapshot/"missing-search-info.json")["query"]["pages"]:
        title=page["title"]; key=historical_clean(title)
        if key not in missing or page["pageid"] not in search_ids:
            raise ValueError("Search title does not normalize to unresolved phrase")
        table.append((key,"current_search_title_outside_categories",page["pageid"],page["lastrevid"],title,""))
        search_count += 1
        missing.remove(key)
    deleted = read(snapshot/"room-for-doubt-delete.json")["query"]["logevents"]
    moved = read(snapshot/"room-for-doubt-move.json")["query"]["logevents"]
    deletion = next((r for r in deleted if r.get("title") == "room for doubt" and r.get("type") == "delete" and r.get("action") == "delete"), None)
    if not deletion or moved or "room for doubt" not in missing:
        raise ValueError("Deletion log evidence does not match unresolved title")
    for word in sorted(missing):
        if word == "room for doubt":
            table.append((word,"deleted_title_log",deletion["logpage"],"",word,""))
        else:
            table.append((word,"unresolved","","","",""))
    table.sort(key=lambda row:(row[0],row[1],str(row[2])))
    stream=io.StringIO(newline="")
    writer=csv.writer(stream,delimiter="\t",lineterminator="\n")
    writer.writerow(("historical_normalized_phrase","current_reference_status","pageid","revisionid","current_title","current_category_codes"))
    writer.writerows(table)
    result=stream.getvalue().encode()
    sample=read(snapshot/"sample-verification.json")
    observed={rv["revid"]:(p["pageid"],p["title"]) for f in sorted(snapshot.glob("verify-*.json"))
              for p in read(f)["query"]["pages"] for rv in p["revisions"]}
    by_rev={rev:(pid,title) for _,_,pid,rev,title,_ in table if rev}
    if sorted(observed)!=sample["verified_ids"] or len(observed)!=sample["exact"] or any(by_rev.get(rev)!=pair for rev,pair in observed.items()):
        raise ValueError("Sample revision verification differs")
    if set(row[0] for row in table)!=wanted:
        raise ValueError("Not every historical source row represented")
    report={"capture":capture,"raw_phrase_sha256":sha(raw_phrases),"historical_wikt_rows":len(words),
            "unique_category_matches":category_unique,"ambiguous_category_matches":category_ambiguous,
            "category_missing":category_missing,"unique_nonliteral_titles":alternate_title,
            "direct_title_references":direct_count,"search_title_references":search_count,
            "redirect_references":redirect_count,"unresolved_current_revision":sorted(missing),"historical_deletion_log":deletion,"historical_move_log":moved,"category_missing_phrases":original_missing,
            "candidate_rows_including_unresolved":len(table),"distinct_category_pages":len(cross_category),
            "verified_revision_sample":sample,"source_response_sha256":source_hashes,
            "table_sha256":sha(result)}
    return result,report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot","phrases","output-table","output-report"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    table,report=audit(a.snapshot,a.phrases)
    a.output_table.write_bytes(table)
    a.output_report.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
