"""Stress explanation must follow selected suffix phones and never assume delivery."""
from pathlib import Path
import subprocess


def test_stress_review_actual_suffix():
    source=Path(__file__).resolve().parents[1]/"static/stress-review.js"
    script=r"""
global.window=global;
require(process.argv[1]);
const assert=require("node:assert/strict");
const strip=p=>p.replace(/[012]$/,"");
const r=StressReview;
const query=["F","ER0","G","EH1","T"], result=["IH1","N","T","ER0","N","EH2","T"];
assert.deepEqual(r.mismatches(query,result,strip),[{vowel:"EH",query:"primary",result:"secondary"}]);
assert.deepEqual(r.mismatches(result,query,strip),[{vowel:"EH",query:"secondary",result:"primary"}]);
assert.deepEqual(r.mismatches(["AH0","N"],["AH1","N"],strip),[{vowel:"AH",query:"weak",result:"primary"}]);
assert.deepEqual(r.mismatches(["N","AY1","T"],["L","AY1","T"],strip),[]);
assert.deepEqual(r.mismatches(["AH0","N"],["AH2","M"],strip),[]);
const x={adjustedQuery:query,adjustedWord:result,type:"Stress shift",strength:82};
assert.match(r.detail(x,strip),/EH: search primary, result secondary/);
assert.match(r.detail(x,strip),/not a confirmed performed rhyme/);
assert.equal(r.emphasis(x),"");
assert.match(r.emphasis({...x,emphasized:true}),/last syllable of this result/);
assert.match(r.emphasis({...x,adjustedQuery:result,adjustedWord:query,emphasized:true}),/last syllable of your search/);
assert.equal(r.detail({...x,type:"Perfect",strength:100},strip),"");
assert.match(r.detail({...x,adjustedQuery:["AH0","N"],adjustedWord:["AH1","M"]},strip),/no individual matched vowel stress difference/);
"""
    subprocess.run(["node","-e",script,str(source)],check=True,capture_output=True,text=True)
