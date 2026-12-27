# P389 — Byte-identical legacy file provenance

Both previously unidentified legacy repository files now match complete
public source files at pinned revisions, with no transformations required.
This is direct byte equality, independently reproduced by downloading the
current branch files and then the pinned revisions separately.

| Local file | Matching pinned source | Size / rows | Upstream data terms |
| --- | --- | --- | --- |
| data/freq.txt | [FrequencyWords, 2018 English en_50k](https://github.com/hermitdave/FrequencyWords/blob/525f9b560de45753a5ea01069454e72e9aa541c6/content/2018/en/en_50k.txt) | 622,749 bytes / 50,000 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) for content; the project documents the OPUS OpenSubtitles2018 corpus. Its generator's MIT license is separate. |
| data/ipa_en_US.txt | [ipa-dict General American English](https://github.com/open-dict-data/ipa-dict/blob/972cd67dd5f96bc5660e28070cde26e3928abcd7/data/en_US.txt) | 3,180,267 bytes / 125,927 | Upstream declares MIT unless otherwise specified; its US entry credits modified cmudict-ipa and syllabify. Underlying notices retained. |

The [machine-readable evidence](legacy-source-provenance-p389.json) records
file hashes, direct pinned source URLs, README fingerprints and matching notices.
The [repository-specific attribution](../data/LEGACY-SOURCES-NOTICE.txt)
credits the two data projects, the documented corpus, CMUdict, the IPA
conversion and the stress-marking tool, with explicit links and license terms.
The original MIT notices are stored beside the legacy files.

The source audit finds the frequency list only in the frozen test sample;
the IPA file is not a current production input. The generated sites neither
ship nor use either legacy file. No vocabulary or runtime files were changed.
No original historical download date or revision identity is asserted merely
because current pinned bytes match.

This is a scoped attribution repair. It does not settle the historical
Wiktionary page revisions, original generated phrase input, every underlying
corpus term, or maximum legally and phonetically eligible vocabulary. Keep
requirement 2.1 open pending those distinct obligations.
