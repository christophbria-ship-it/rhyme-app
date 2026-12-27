# Historical revision candidates for the phrase source audit (P406)

The P399 audit found 3,103 distinct referenced current revisions newer than the first observed raw phrase-bank commit (2026-10-21 17:16:55 UTC, commit 353b8fc622d20f865ef0e0b2a72e3b6b42edc437). P406 follows each publicly returned Wiktionary revision's parent IDs back to the first revision dated at or before that cutoff. The metadata-only API lookup finished on December 25, 2026 at 20:16:14 UTC. 109 batches in 13 rounds returned 4,961 newly observed revision records; 8,064 distinct records participate in the candidate chains. All 3,103 chains reached a candidate (at most 14 revisions long); zero missing IDs, mismatches or unresolved chains.

- [Full audit, retrieval hash ledger, per-part hashes](wiktionary-ancestors-p406.json)
- [Candidate and parent-chain TSVs](wiktionary-ancestors-p406/)
- [P399 current revision chronology](wiktionary-chronology-p399.md)
- [Offline audit reproducer](../tools/audit_wiktionary_ancestor_p406.py)

Three separate offline replays of the captured responses gave byte-identical tables and audit report; all candidates and newly observed metadata were reconciled against the live retrieval. The independent test reconstructs every parent chain using the two older published tables and P406 metadata, verifies the cutoff and page identity, and verifies every sidecar hash.

**Limit:** The result confirms that a candidate revision exists before the first recorded repository commit, not that this was the actual source revision. The original scrape could predate the cutoff, category membership and page titles at that time were not recovered, and neither revision text nor author history was collected. This metadata cannot establish copyright clearance or identify the input of the generated phrase bank. The source-provenance gate remains open.
