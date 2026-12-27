"""Review the fixed spelling, regional, ambiguous and innocent token cohort."""
from pathlib import Path
import json
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def test_suggestion_language_review():
    ledger=json.loads((ROOT/"docs/suggestion-language-review-p205.json").read_text())
    source=ROOT/"static/suggestion-language.js"
    script=r"""
global.window=global;
require(process.argv[1]);
const assert=require("node:assert/strict");
const expected=JSON.parse(process.argv[2]);
for (const [group,items] of Object.entries(expected))for(const {text,hidden} of items)
    assert.equal(SuggestionLanguage.hasProfanity(text),hidden,group+": "+text);
assert(!SuggestionLanguage.hasProfanity(null));
for(const input of ["word ".repeat(5000),"f"+"*".repeat(5000)+"word","f"+" ".repeat(5000)+"word"])
    assert(!SuggestionLanguage.hasProfanity(input));
assert(SuggestionLanguage.hasProfanity("shitake mushroom and shit"));
assert(SuggestionLanguage.hasProfanity("shitakes and bullshit"));
"""
    subprocess.run(["node","-e",script,str(source),json.dumps(ledger["expected"])],check=True,capture_output=True,text=True)
