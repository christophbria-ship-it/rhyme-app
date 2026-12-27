"""Guard reviewed public-facing language; not a substitute for human review."""
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]
SURFACES=["static/index.html","static/data-sources.html","static/app.js",
          "phone/static/app.js","static/songsheet.js","phone/static/songsheet.js",
          "README.md"]
UNSUPPORTED=re.compile(
    r"\b(?:world['’]s\s+(?:best|most accurate)|world-class accuracy|"
    r"100\s*%\s+(?:accurate|accuracy|correct|correctness|reliable|reliability)|"
    r"guaranteed\s+(?:accuracy|correctness|perfection)|checking every rhyme|"
    r"the worker drops anything the rhyme app would reject)\b",re.I)


def test_reviewed_surfaces_do_not_make_specific_unsupported_claims():
    for relative in SURFACES:
        content=(ROOT/relative).read_text()
        assert not UNSUPPORTED.search(content),relative


def test_readme_explicitly_separates_development_and_estimates():
    content=(ROOT/"README.md").read_text()
    for statement in ("not an assertion of the current public deployment",
                      "not a probability or proof of rhyme accuracy or lyric quality",
                      "Physical device migration acceptance remains open",
                      "does not verify remaining quota or live request cost",
                      "Explicit related-word modes are separate"):
        assert statement in content
    assert (ROOT/"docs/songwriter-choice-p244.md").is_file()
