# Historical candidate content evidence for the phrase bank (P428)

On December 26, 2026 UTC we completed a separate read-only retrieval of
all 3,103 candidate pre-cutoff revisions identified in P406 using the
public [Wiktionary MediaWiki API](https://en.wiktionary.org/w/api.php).
All 78 batches returned content for all 3,103 candidates: page IDs and
timestamps matched historical metadata, and every fetched revision contained
an English section. 2,906 contained at least one recognized lexical heading.
A separate stratified 24-revision sample independently retrieved earlier had
24/24 equal revision-content hashes, page IDs and timestamps in the full audit.

For each candidate the compact sidecar preserves current and candidate
revision IDs, page ID, date, current category code, English-section flag,
recognized lexical headings, explicit idiom/simile labels, proverb heading,
verb or verb-phrase marker, and SHA-256 of the retrieved revision content.
The original revision text and any authors or raw responses are not
distributed with the app. Each candidate can be independently inspected
using the public Wiktionary revision link `https://en.wiktionary.org/w/index.php?oldid=<candidate_revisionid>`.

- [Exact retrieval counts, cohort evidence and batch hashes](wiktionary-historical-content-p428.json)
- [Per-revision evidence and content digests](wiktionary-historical-content-p428/)
- [Reproducible read-only audit tool](../tools/audit_historical_phrase_content_p428.py)
- [Historical ancestor candidate audit](wiktionary-ancestors-p406.md)

2,911 rows had a recognized marker for every nonempty current category code,
using a deliberately broad verb-heading proxy for V. This is **not**
verification of historical category membership: an English verb heading
does not establish that a word was listed in the phrasal-verb category;
a rendered template/category can depend on a later template revision.
Absence of a marker does not establish that an expression is invalid.
The 14 rows without a current category code were not counted as satisfying
a category-code comparison. The remaining marker differences remain unresolved.

**Scope:** the original extraction date, exact original downloaded revision
and actual historical category snapshot are not known. These contemporaneous
reference candidates independently strengthen the source trail but do not
prove they were inputs to the original imported phrase bank or establish
worldwide license clearance. No vocabulary entries were removed or changed
by this evidence audit, and the checklist's licensing gate remains open.

Verification: 536 core tests and four focused browser tests passed across
both formats (offline source notices and private-safe error diagnostic
regressions). An independent two-test replay verified all 3,103 sidecar
identities, the 78 retained-packet hashes, lexical marker totals, and the
24 repeated content hashes. No source data or app vocabulary was changed.
