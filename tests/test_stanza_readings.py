"""Focused advisory scoring: stress, repeated lexical evidence, and manual choice."""
import subprocess
from pathlib import Path


def test_stanza_reading_advisory_unit():
    root = Path(__file__).resolve().parents[1]
    script = r'''
    global.window = {};
    require("./static/stanza-readings.js");
    const record=(...reads)=>({conf:"dict",prons:reads.map(p=>p.split(" "))});
    const W={info:new Map([
      ["read",record("R EH1 D","R IY1 D")],
      ["red",record("R EH1 D")], ["bed",record("B EH1 D")],
      ["seed",record("S IY1 D")], ["lead",record("L EH1 D","L IY1 D")],
      ["weak",record("W IY0 D")], ["alternate",record("AE1 L","EY1 L")],
      ["letter",record("L EH1 T ER0")], ["mixed",record("M IY1 D","M IY0 D")],
    ])};
    const tail=ph=>{let i=ph.findLastIndex(p=>/[12]$/.test(p));return i<0?ph:ph.slice(i)};
    const isV=p=>/[012]$/.test(p);
    const keys=ph=>{
      const perfect=tail(ph).map(p=>p.replace(/[012]$/,"")).join(" ");
      return {perfect,family:perfect.replace(/\b[DG]\b/g,"voiced-stop")};
    };
    const data={W,tail,isV,keys,selectableReadings:w=>W.info.get(w)?.prons||[]};
    const line=(norm,selected)=>({words:[{norm,known:true,...(selected==null?{}:{selected})}]});
    const blank={words:[]}, section={words:[],section:"Chorus"};
    const compare=(lines,plan="")=>window.StanzaReadingReview.compare(lines,0,0,plan,data,()=>null);
    const assert=(condition,message)=>{if(!condition)throw Error(message)};
    const base=[line("read"),line("seed"),line("red"),line("bed")];
    assert(compare(base).preferred==="R EH1 D","whole-stanza evidence");
    assert(compare(base,"AABB").preferred==="R IY1 D","plan constraint");
    assert(compare(base,"ABAB").preferred===null,"cross-slot conflict");
    const duplicate=compare([line("read"),line("seed"),...Array(40).fill(line("red"))]);
    assert(duplicate.preferred===null && duplicate.peers===2,"repeated word must not inflate evidence");
    assert(compare([line("read"),line("seed"),blank,line("red"),line("bed")]).preferred==="R IY1 D","blank boundary");
    assert(compare([line("read"),line("seed"),section,line("red"),line("bed")]).preferred==="R EH1 D","section grouping");
    assert(compare([line("read"),line("lead")]).preferred===null,"unchosen peer ambiguity");
    const explicit=compare([line("read"),line("lead",1)]);
    assert(explicit.preferred==="R IY1 D","chosen peer evidence");
    const weak=compare([line("read"),line("weak")]);
    assert(weak.preferred===null && weak.peers===0,"unstressed peer not anchored");
    const mixed=compare([line("read"),line("mixed")]);
    assert(mixed.candidates.find(c=>c.phones==="R IY1 D").possibleExact===1 && mixed.preferred===null,"one unanchored variant prevents definite support");
    const selected=compare([line("read",1),line("red"),line("bed")]);
    assert(selected.candidates.find(c=>c.phones==="R IY1 D").selected && selected.preferred==="R EH1 D","advisory must not overwrite manual choice");
    assert(!("signature" in selected.candidates[0]) && !("evidence" in selected.candidates[0]),"internal state exposed");
    '''
    result = subprocess.run(["node", "-e", script], cwd=root, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr or result.stdout
