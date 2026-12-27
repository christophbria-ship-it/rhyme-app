# Prepared private-preview update candidate (P428)

The exact development product tree at
`36c870e577d841146906f821e419779c601c15cf` was built with the existing
production AI endpoint. The 288 static assets match the required formats;
the [asset comparison](private-preview-candidate-assets-p428.json) against
private v11 has 22 changed and 266 unchanged files, zero additions/removals,
and byte-identical AI endpoint configuration. No AI generation was invoked.

Both [exact same-origin v11 → candidate browser upgrades](private-preview-candidate-migration-p428.json)
passed using actual prior and new assets at the 411 × 805 CSS-pixel handset
viewport. Word bank, draft, theme/rhyme-only preferences, fully visible
theme label and offline search survived. The new diagnostic codes worked
offline without revealing the injected private string, and the new source
audit notice was reachable offline. No page errors were recorded. Candidate
build IDs: primary `ded620de6a1e`, isolated phone `c154634a4f2a`.

The exact full hosted test run [51887947355](https://github.com/christophbria-ship-it/rhyme-app/actions/runs/51887947355)
was in progress when this record was saved. Do not publish this candidate
until the appropriate full verification is complete; the existing owner-only
private v11 remains available and unchanged. Main and public release remain
protected. This is browser migration evidence, not new physical A16 acceptance.
