# Native phone preview evidence — December 25, 2026 (Pacific)

The owner confirmed the original private preview link still showed the older
Line Helper (sparkle AI button, no Verified words only filter, clipped theme).
The Site version 10 source checkout is `4be987478712a8d8f4689e6a2eb193507f0e3110`;
its primary build is `bfbb0bb46ea1` and isolated phone build `8458d9420d65`.
Its root index, stylesheet and service worker match the exact P420 artifact
hashes. The owner has not yet provided the original-view build ID.

The owner opened the alternate phone view and shared its local report at
2026-12-26T02:31:01.690Z: exact build `8458d9420d65`, online, service-worker
controlled, viewport 411 × 805 CSS pixels, DOM-ready 822 ms, dictionary-ready
4515 ms, no reported errors. The accompanying native screenshot confirms the
isolated phone view. No searches or timing capture samples were present.

This is evidence of a real handset startup on the current isolated preview,
not yet a warm/cold benchmark, offline test, or confirmation of the theme
label on that build. The root-view discrepancy is not yet proven to be caused
by cache; no browser storage was deleted. The owner's phone uses separate
storage for the isolated phone view. Main remains untouched; no checklist
item has been changed based solely on this evidence.

At 2026-12-26T02:33:30Z the owner provided a second native screenshot:
Rhymes tab, Themed rhymes enabled, Night & dreams fully visible, Rhymes only
on its own row, no visible clipping or overlap. This confirms the precise
reported theme-label defect is fixed in the isolated phone-view Rhymes tab.
Line Helper confirmation and primary-view update remain pending.

At 2026-12-26T02:34:23Z the owner supplied the Line Helper screenshot from
the same isolated phone view. Night & dreams is fully visible, Rhymes only
wraps cleanly, and both proper-name and verified-word choices are visible.
The reported clipping defect is therefore confirmed fixed on both tabs of
the actual A16 for the v10 isolated phone view. The primary view's loaded
build and broader native UI, timing and writer acceptance still remain open.
