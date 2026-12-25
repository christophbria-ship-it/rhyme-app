# P399 — Chronology for every recovered Wiktionary phrase-reference revision

The original raw phrase bank first appears in [repository commit 353b8fc](https://github.com/christophbria-ship-it/rhyme-app/commit/353b8fc622d20f865ef0e0b2a72e3b6b42edc437),
timestamp 2026-10-21 17:16:55 UTC. P291 recovered current page/revision
candidates for 13,121 historic normalized Wiktionary entries, with multiple
candidate pages and one deleted title labeled explicitly.

Using the [MediaWiki revisions API](https://www.mediawiki.org/wiki/API:Revisions/en),
queried every one of the 13,144 distinct recorded revision IDs in 263 serial
batches of at most 50 IDs, requesting only revision ID, parent ID, timestamp,
page ID and page title. No revision/page content was retrieved. The last
batch completed at 2026-12-25 20:00:14 UTC. All 13,144 independently returned
the exact expected page ID, literal title and revision ID; zero missing
requested IDs, zero mismatches. The P291 deleted-title record has no
recorded revision ID and remains unresolved.

| Chronology against first raw-bank commit | Reference rows | Distinct normalized phrases by classification set |
| --- | ---: | ---: |
| Recorded revision at/before commit | 10,041 | 10,018 with only earlier candidate(s) |
| Recorded revision after commit | 3,103 | 3,097 with only later candidate(s) |
| Mixed earlier and later candidates | included above | 5 |
| No current recorded revision | 1 | 1 |
| Total | 13,145 | 13,121 |

Revision timestamps range from 2017-02-10 23:19:53 UTC through
2026-12-25 00:37:10 UTC. Earlier candidates are chronologically plausible,
not proof of the actual original scrape, its category membership or author
history. Later candidates **cannot** be the same already-existing historical
revision; an earlier revision might still exist for that page. The deleted
title is separate. We did not guess a historical revision from the current
title or override any P291 ambiguous/redirect status.

## Reference data

The numbered sidecars join one-to-one with the data rows (excluding header)
of [the unchanged P291 reference TSV](wiktionary-reference-p291.tsv).
The matching row ordinal and revision ID protect against accidental
misalignment. Each sidecar has only observed public revision timestamps,
parent revision IDs and explicit chronology classification. The original
P291 page ID and literal title remain the source of truth for the independently
validated matches; the P399 report contains zero mismatch records.

- [Rows 1–2,500](wiktionary-chronology-p399/revision-chronology-01.tsv)
- [Rows 2,501–5,000](wiktionary-chronology-p399/revision-chronology-02.tsv)
- [Rows 5,001–7,500](wiktionary-chronology-p399/revision-chronology-03.tsv)
- [Rows 7,501–10,000](wiktionary-chronology-p399/revision-chronology-04.tsv)
- [Rows 10,001–12,500](wiktionary-chronology-p399/revision-chronology-05.tsv)
- [Rows 12,501–13,145](wiktionary-chronology-p399/revision-chronology-06.tsv)

[Complete hash/report ledger](wiktionary-chronology-p399.json) retains the
source table hash, all 263 raw response hashes, full generated-table hash,
six published sidecar hashes and row-index spans, as well as exact counts.
Three independent offline regenerations over the same public API metadata
were byte-identical. [Audit-only reproducer](../tools/audit_wiktionary_chronology_p399.py)
accepts that recorded metadata capture. API calls for new observations must
respect normal 50-ID limits, maxlag, retry/backoff and reasonable request
spacing; new/later API responses are not a claim to reproduce the original
snapshot byte-for-byte.

No copyrighted page content or author data was downloaded or bundled, no
change to the actual phrase selection, rankings, source licenses, data
assets or model calls. This is a material improvement to the reference trail
but does not settle original page revisions, category membership or all
CC BY-SA attribution/distribution obligations. The 2.1 gate remains open.

**Follow-up:** [P406 parent-chain historical revision candidates](wiktionary-ancestors-p406.md) now account for all 3,103 distinct post-cutoff current IDs; this does not recover the original scrape or establish rights.
