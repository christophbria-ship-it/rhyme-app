# P195: bare informal verbs and protected lexical collisions

The prior P50/P51 implementation intentionally confined /ɪŋ/→/ɪn/ to reviewed verb forms. [The variable-ING phonetic research](https://pmc.ncbi.nlm.nih.gov/articles/PMC8117961/) supports that phonological alternation, not the assertion that every bare spelling is a dictionary headword, proper name, or individual person's pronunciation. Keep generated forms explicitly labeled derived.

## New scoped verbs

31 ordinary, dictionary-backed verb parents were reviewed for the original final IH0 NG and appended as explicit apostrophe-marked variants: winning, losing, planning, putting, cutting, carrying, creating, lying, hoping, dying, dropping, stopping, hitting, swimming, throwing, letting, adding, lifting, stating, hurting, helping, holding, climbing, falling, calling, pulling, washing, breathing, bleeding, biting and writing. Both parent readings of putting and carrying remain available. Existing reliable parents and spellings stay intact. Bare spelling restoration is allowed for the 27 absent or estimated bare forms only. The three existing dictionary-backed apostrophe variants singin', payin' and shootin' now accept their bare aliases only because their bare readings were estimated. Rollin' is also already documented, but its separate Rollin dictionary reading prevents automatic aliasing. No blanket “-in” stripping or replacement; ceiling, spring and fabricated unknown words remain negative controls.

## Ambiguous bare spellings

The source/decision register is `data/informal-spelling-choices.json`. Public references establish the distinct spellings, not the pronunciation of the individual:
- Chasin: [Columbia](https://humanrights.columbia.edu/directory/noah-b-chasin).
- Lovin: [James Madison University](https://www.jmu.edu/mathstat/people/faculty-emeritus/lovin-louann.shtml).
- Talkin: [Government Publishing Office](https://www.govinfo.gov/content/pkg/CRI-1991/html/CRI-1991-TALKIN-PAMELA.htm).
- Fallin: [U.S. House history](https://history.house.gov/People/Detail/13553).
- Pullin: [Louisiana State University](https://apa.lsu.edu/physics/people/faculty/pullin.php).
- Rollin: [Bethel University](https://www.bethel.edu/academics/faculty/king-rollin); [rollin' lexical spelling](https://en.wiktionary.org/wiki/rollin%27).
- Liftin: [Hunter College alumni publication](https://www2.hunter.cuny.edu/pending-migration/communications/at-hunter-spring-2013.pdf#page=10).
- Statin: [Cambridge](https://dictionary.cambridge.org/us/dictionary/english/statin) identifies a distinct medical noun with TRAP, not FACE; [Collins](https://www.collinsdictionary.com/dictionary/english/statin) also documents reduced final schwa. The CMUdict entry used FACE, which exactly confused it with statin' (stating). Corrected that explicitly disproven lexical reading for statin/statins to the sourced two pronunciations, including the regular plural; preserve the separate verb. Not a claim about possible undiscovered personal-name variants.
- Fuckin: [Wiktionary](https://en.wiktionary.org/wiki/fuckin) documents the vulgar verb/adjective pronunciation spelling. Existing phones remain unchanged; added independently documented POS and vulgar register. Separate apostrophe choice is optional, and clean filter still excludes profanity.

No new proper names were assigned verified general-word tags. Both offline search formats now offer these nine choices, with source/why note and reset, including a phrase with a changed token. The written query is unchanged; both the written and explicitly performed ending are excluded as self results. The primary pad accepts and retains explicit choices; both offline analysis APIs accept only an available reading of an explicitly offered alternate. Preview pad occurrence picker remains an independent task.

## Index and association evidence

The before/after ordered index membership contains 251,460 words versus 251,429: exactly 31 new derived entries, no removals, and exactly three existing records changed (statin, statins, fuckin). The pronunciation dataset itself is untouched. Replaying all 15,448 non-ConceptNet association sequences found the single change from rejected to accepted: “hittin every stop,” whose recorded sequence matches the newly derived verb. The former failure was missing verified pronunciation, not independently demonstrated meaningless padding. The two other prior rejection fixtures remain rejected. The corrected test retains the fixed complete cohort and explicitly verifies that one restored sequence; 15,247 accepted. The expression bank remains 12,500 entries. No claims of complete regional, dialect, surname or slang coverage.
