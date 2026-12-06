# Release checklist

Don't mark a row as passed without evidence for the revision going live. Keep the
last known-good commit available. A feature that is deferred, partial, or blocked
is not complete.

| User goal | Gate or audit | Remaining gap |
| --- | --- | --- |
| Rename the existing app without starting over | Assert browser title, visible heading, web manifest, Apple metadata and the previous saved-draft and word-bank keys. Keep the production URL and installed app ID stable. | Re-check the installed app name on a physical Android device. |
| Phone-first, readable, accessible | Test search, results, error states and all three tabs at mobile/tablet/desktop widths; check text contrast and at least a 320 px layout; keyboard-test results and autocomplete. | Conduct a screen-reader and physical-phone pass before calling the redesign finished. |
| Accurate, sound-first rhymes | Test perfect/near/slant, stress, multiple pronunciations, slang, uncommon input and multisyllable matches. Compare server and offline results; don't label a guessed pronunciation as verified. | Build a writer-scored fixture set for mosaic, internal and consonance cases. |
| Sound-alikes without fake dictionary hits | Test optional, labeled suggestions linked to a known sound, duplicates, unknown inputs, star/save, and offline behavior. Turning them on must not change the existing rhyme results. | Expand sound families and gather feedback on poor spellings. |
| Useful songwriting tools | Exercise the line helper, rhyme schemes, syllables, saved favorites and unchanged Suno export. | Evaluate lyric organization, multiword internal rhymes, synonyms and antonyms as separate improvements. |
| Offline, private, fast | Exercise an actual cold reload offline, cache update, malformed input, network errors, and load. Keep drafts on the device unless the writer explicitly requests cloud AI. | Audit cloud retention and test optional voice on supported devices before promising it. |
| Verified releases | Run browser, server, worker and stress checks before production. Check the published revision and smoke-test search and the pad on the live route. Record the release and any known limits. | Repeat at every milestone; do a fresh independent review before calling the product complete. |

## Competitive baseline

[RhymeZone](https://www.rhymezone.com/help/?loc=nearrhymes) already offers near
rhymes, vocabulary exploration and experimental phrase rhymes. Breadth alone
isn't a reason to switch. Make the first useful result easier to find: fewer
unexplained weak matches, clearer sound labels, and a quick path from a word
into a draft that still works offline.

[Datamuse](https://www.datamuse.com/api/) documents sound-alike and meaning-related
matching. Test those concepts independently: a rhyme can sound right without being
a good word for the line, and a related word need not rhyme.
