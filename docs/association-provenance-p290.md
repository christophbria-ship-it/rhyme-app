# P290 exact historical association and ConceptNet phrase reconstruction

Follow-up to [P251](source-provenance-p251.md), [P288](source-provenance-p288.md) and [P289](pronunciation-provenance-p289.md). The original one-off script names GloVe, ConceptNet Numberbatch and WordNet, but the original download logs and build environment are absent. This audit establishes a matching source release and algorithm, not a uniquely identified historical installation.

| Input | Independent evidence |
|---|---|
| GloVe 6B 100d | [Gensim pinned catalog](https://github.com/piskvorky/gensim-data/blob/bd93f51f7536dbf84f194cd8a81c0644b7b95b41/list.json) identifies the [official compressed release](https://github.com/RaRe-Technologies/gensim-data/releases/download/glove-wiki-gigaword-100/glove-wiki-gigaword-100.gz), 134,300,434 bytes and MD5 40ec481866001177b8cd4cb0df92924f. Both match. Catalog SHA-256 a6cf32eebecd2385ba9f8f1946edecda76d24889dfeeb67cf020c46aa1ee6c58; matching archive SHA-256 recorded in ledger. |
| Numberbatch 19.08 English | [Pinned official download listing](https://github.com/commonsense/conceptnet-numberbatch/blob/5559f04ccc9f6ff54684901f6ce99efede3fedfd/README.md) links the [exact English archive](https://conceptnet.s3.amazonaws.com/downloads/2019/numberbatch/numberbatch-en-19.08.txt.gz), from which all 516,782 rows were parsed. SHA-256 recorded in ledger; the project does not publish a SHA-256 in that listing. Exact derived artifacts independently corroborate the matching raw data. |
| WordNet 3.0 | [NLTK official archive index](https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/index.xml) published SHA-256 cbda5ea6eef7f36a97a43d4a75f85e07fccbb4f23657d27b4ccbc93e2646ab59 matches downloaded ZIP; all eleven historical bundled index, exception and notice files exactly match archive members. |
| Original pipeline | Git history 353b8fc, exported historical build_index.py, engine.py, association, phrase and dictionary inputs, not the expanded current index. Rebuilt with the original scoring, proper-noun exclusion, normalization, PCA, quantization, phrase reading and grouping logic using NumPy 2.5.5/NLTK 3.10.4. |

The first independently staged probe matches the complete 51,512-word ordered selection (47,232 represented in Numberbatch), all 49,928 historical rhyme-group postings (48,728 distinct words), all 51,512 query vectors and their 24-slot neighbor arrays, all 30,003 phrase vector rows/phones/source tags and the lyric vocabulary IDs. No floating-point/sign correction, changed ranking assumption, fuzzy vector equivalence or rounding relaxation was needed. Two independent unified end-to-end reproductions check all 78 original association files, including vocabulary metadata, for exact bytes; **all 78 match in both runs**, with identical final machine ledgers. The source label in the historical vocabulary file is preserved as metadata, not evidence for the unrelated upstream phrase origins.

The original ConceptNet phrase selection and normalization rule independently reconstructs all 14,555 ConceptNet-tagged raw phrase rows from the English archive, including exact ordering and source-priority behavior while holding retained Wiktionary and generated entries fixed. The whole original raw phrase-bank file matches byte for byte given those original independently sourced non-ConceptNet rows. This does not establish historical Wiktionary revisions, authorship or generated phrase prompt/model snapshots. Those remain open.

Current raw association files differ from historical 353b8fc only in the one reviewed P262 good-for-nothing pronunciation metadata row in p-AH.json. The historical vector bytes are unchanged; the reviewed pronunciation is preserved, not reverted. The [hash ledger](association-provenance-p290.json) contains exact original/reproduced hashes and current delta. No live ranking, word, phrase, vector or inference code changed as a consequence of this audit.

## Distribution

The [upstream Numberbatch license](https://github.com/commonsense/conceptnet-numberbatch/blob/5559f04ccc9f6ff54684901f6ce99efede3fedfd/LICENSE.txt) states CC BY-SA 4.0 for the data and MIT for code. The pinned README explains the transformed-vector attribution requirement. The app packages [a scoped association notice](../data/ASSOCIATION-NOTICE.txt), including credit, source/archive identifiers, description of data transformations, CC BY-SA 4.0 terms for the combined association vector data containing Numberbatch and its derived terms, GloVe's PDDL 1.0 data source terms, and the original upstream license text. No upstream code or input archives are distributed here. This does not certify legal clearance of unrelated phrase content or relicense application code.

## Reproduce

In a temporary working directory, extract the historical snapshot from this repository:

```sh
git archive 353b8fc build_index.py engine.py build_assoc.py build_phrases.py data/cmudict.dict data/extra_words.tsv data/zipf.tsv data/wordnet data/phrases.txt data/themes.json data/assoc | tar -xf - -C PATH_TO_EMPTY_HISTORICAL_DIR
OPENBLAS_NUM_THREADS=4 python tools/audit_association_provenance.py \
  --historical PATH_TO_EMPTY_HISTORICAL_DIR \
  --glove PATH_TO_VERIFIED_GLOVE_GZ \
  --numberbatch PATH_TO_VERIFIED_NB_GZ \
  --nltk-data PATH_TO_ISOLATED_NLTK_DATA \
  --current-assoc data/assoc --output REPORT.json
```

Download the official source archives above to the isolated audit environment, place the verified WordNet archive at NLTK_DATA/corpora/wordnet.zip, and install the recorded NumPy/NLTK versions. The tool does not download, modify or replace any app asset; the output is a JSON evidence report. It deliberately reproduces the original full-neighbor matrix blocks (requires several GiB free RAM). Failure retains the exact file-difference report. The deployed app does not require these additional audit dependencies or downloads.

Follow-up [P291](wiktionary-provenance-p291.md) records current page/revision candidates for all historical Wiktionary normalization rows with explicit ambiguity and missing/current-deletion distinctions. It does not recover the original historical revisions or the original generated phrase inputs.
