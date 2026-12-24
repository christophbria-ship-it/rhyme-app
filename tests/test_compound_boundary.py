"""Pure boundary rules: never invent a split or promote a partial rhyme."""
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def test_compound_boundary_review_rules():
    source=ROOT/"static/compound-boundaries.js"
    script=r"""
global.window=global;
require(process.argv[1]);
const assert=require("node:assert/strict");
const strip=p=>p.replace(/d/g,"");
const r=CompoundBoundaryReview;
const raw=["M","AY1","AH0","L","OW1","N"];
const readings=[["L","OW1","N"],["AH0","L","OW1","N"]];
const W={info:new Map([["loan",{prons:readings}],["light",{prons:[["L","AY1","T"]]}]])};
assert.deepEqual(r.expressionFinal(raw,[readings[0]],strip),{size:1,uncertain:false});
assert.deepEqual(r.expressionFinal(raw,readings,strip),{size:2,uncertain:true});
assert.deepEqual(r.expressionFinal(raw,W.info.get("light").prons,strip),{size:Infinity,uncertain:true});
const base={record:{conf:"phrase"},raw,queryFinal:1,lastWord:"loan",W,strip,m:2,strength:100,type:"Perfect",phrase:true,focus:"End rhyme"};
let ambiguous=r.compare(base);
assert(ambiguous.crossWord&&!ambiguous.mosaic&&ambiguous.uncertainBoundary);
assert(r.compare({...base,m:3}).mosaic); // spans every possible final-word reading
assert(!r.compare({...base,lastWord:"light",m:3}).mosaic);
let partial=r.compare({...base,m:3,strength:82,type:"Stress shift"});
assert(partial.partialMosaic&&partial.partialCrossWord&&!partial.crossWord&&!partial.mosaic);
assert(!r.compare({...base,m:3,strength:82,type:"Stress shift",focus:"Assonance"}).partialMosaic);
assert(!r.compare({...base,strength:100,type:"Sustained vowel"}).crossWord);
assert.equal(r.recordedFinal(raw,0),Infinity);
assert.equal(r.recordedFinal(raw,raw.length),Infinity);
assert.equal(r.recordedFinal(raw,3),1);
assert(!r.compare({...base,record:{conf:"line",finalStart:0},queryFinal:Infinity}).mosaic);
assert(r.compare({...base,record:{conf:"line",finalStart:3}}).mosaic);
"""
    subprocess.run(["node","-e",script,str(source)],check=True,capture_output=True,text=True)
