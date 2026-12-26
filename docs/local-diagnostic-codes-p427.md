# Local diagnostic error codes (P427)

The owner asked whether an error can identify what failed and where it occurred.
The existing local report already records the build, timestamp, severity,
component, error type, network availability and sanitized local stack frames.
This follow-up adds a stable code, plain-language description, structured
file/line/column/function when available, and limited operating conditions
(viewport, visible/hidden state and browser-reported connection class).

Open **Offline data & diagnostics → Show local report**. The optional Copy
local report action remains local and requires the user's explicit interaction.

Examples:

- `WSS-DICT-HTTP-503`: a dictionary request returned HTTP 503.
- `WSS-STORAGE-QUOTA`: the browser reported that a storage quota was exceeded.
- `WSS-DATA-MANIFEST-INTEGRITY`: the offline manifest failed its integrity check.
- `WSS-SEARCH-RANGE`: a search operation reported a range error.
- `WSS-OTHER-UNKNOWN`: the failure is recorded without an established cause.

Reports retain at most 20 recent errors, as before. Component labels, error
names, filenames, descriptions and HTTP-status pattern are constrained to
known diagnostic vocabulary; raw exception text, arbitrary route names, query
strings, lyrics, storage values and private URLs are not included. A numeric
HTTP status is reported only for an exact recognized status message. Location
is null if no recognized application frame or safe page-error location exists.
The type code is a reported category, not a guess at the underlying cause.
No telemetry upload, credential access or background network action was added.

The actual A16 v10 user report showed zero recorded errors. P427 is a
development-only enhancement until its own verification and later safe preview
publication; it does not retroactively change that phone report.

Verification: nine focused browser tests passed across both formats: error
classification/privacy/locations, native timing capture and copy fallback,
offline data diagnostics, and fresh/current/stale update handling. The 534
core tests also passed during this checkpoint. The browser tests were run
after adding viewport and connection conditions. Both diagnostics source
copies are byte-identical and pass JavaScript syntax checking.
