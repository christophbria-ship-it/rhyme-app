# P194: double contraction performance choices

## Scope and evidence

The original P52 derived readings of couldn't've, shouldn't've and wouldn't've retain the medial reduced vowel and final /v/, with optional medial /t/. These remain the only two readings in the canonical lookup buckets, Python results and browser default candidate records.

The three exact US entries from [couldn't've](https://en.wiktionary.org/wiki/couldn't've), [shouldn't've](https://en.wiktionary.org/wiki/shouldn't've) and [wouldn't've](https://en.wiktionary.org/wiki/wouldn't've) independently list optional medial schwa, medial /t/ and final /v/. [Rachel's English connected-speech demonstration](https://rachelsenglish.com/shoulda-woulda-coulda/) discusses reduced negative perfect forms and two versus three syllables depending on nasal articulation. [Cambridge have](https://dictionary.cambridge.org/pronunciation/english/have) distinguishes weak /əv/ from strong have; it does not by itself establish loss of /v/. These are pronunciation references, not audio imported into the application.

The new separate performance table selects four bounded realizations per spelling:
- three represented vowels with medial T retained, final V omitted;
- three represented vowels with medial T and final V omitted;
- two represented vowels with compressed medial schwa/T, final V retained;
- two represented vowels with compressed medial schwa/T and final V omitted.

The two-vowel options model a compressed nasal transition; a syllabic nasal may still be perceptible as another syllable. Neither source establishes exact universal duration, meter, or equivalence across genres and accents; never imply a sung syllable count is guaranteed. The two compressions with both T and medial schwa absent are offered explicitly, not generalized into an unlimited deletion rule.

## Implementation

The source-backed choices are deliberately not written to the canonical index or emitted in verified dictionary results. Ordinary query choices and aliases retain their two original readings. Both browser formats expose explicit performance-only options with a stable token-specific value, source link, explained sound omissions and represented vowel count. A stale or unrelated selection cannot silently widen the normal query. Phrase selection preserves the unmodified prefix.

Both static analyze APIs validate the exact approved phone string against the specific token before using a performance choice. A forged choice falls back to the ordinary reading. The primary Lyrics Pad lets the writer select, save, reload and use this occurrence-specific performance without modifying their lyrics; derived density, stanza combinations, internal phrases and personal-line matches respect the selected phones. The isolated phone preview can choose search performance and accept an explicit supported analysis choice, but its occurrence-specific pad picker/personal lyric occurrence control remains a separate unresolved requirement, not claimed here. Python canonical search and default analysis are intentionally unchanged.
