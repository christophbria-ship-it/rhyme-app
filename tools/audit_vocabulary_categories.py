"""Measure frozen category samples and shipped lexical data, offline, in both formats.

The samples are coverage probes, not an exhaustive English dictionary or a
claim that selected words are representative of every speaker.
"""
import argparse
from collections import Counter
import hashlib
import json
import functools
import os
from pathlib import Path
import sys
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from build_index import DOCUMENTED_WORDS, CONTRACTION_DATA, RARE_ENTRIES, strip
from engine import Engine
from playwright.sync_api import sync_playwright, expect


def definition_inventory(folder):
    senses, forms = {}, {}
    for file in sorted(folder.glob("*.json")):
        shard=json.loads(file.read_text())
        forms.update(shard.get("_forms",{}))
        senses.update({w:rows for w,rows in shard.items() if not w.startswith("_")})
    return senses, forms


def meaning_flags(word, senses, forms):
    rows=list(senses.get(word,[]))
    for part, root in forms.get(word,[]):
        rows.extend(s for s in senses.get(root,[]) if s[0]==part)
    doc=DOCUMENTED_WORDS.get(word,{})
    return {
        "meaning":bool(rows or doc.get("meaning") or word in CONTRACTION_DATA["forms"] or word in RARE_ENTRIES),
        "wordnet_synonym":any(len(s)>2 and bool(s[2]) for s in rows),
        "wordnet_antonym":any(len(s)>3 and bool(s[3]) for s in rows),
        "source_review":bool(doc.get("source") and doc.get("url")),
    }


def measure(engine, samples, senses, forms):
    rows={}
    browser_expected={}
    number_expected={}
    eligible=[word for word in engine.words if engine.verified_result_word(word)]
    phonemes=sorted({strip(p) for w in eligible for reading in engine.info[w]["prons"] for p in reading.split()})
    for key,scope in samples.items():
        words=scope["samples"]
        if not words or len(words)!=len(set(words)):
            raise ValueError("Missing or duplicate sample: "+key)
        row={"label":scope["label"],"kind":scope["kind"],"samples":len(words)}
        if scope["kind"]=="phoneme":
            row.update(known=len(set(words)&set(phonemes)),missing=sorted(set(words)-set(phonemes)))
        elif scope["kind"]=="number":
            for raw in words:
                data=engine.analyze(raw)
                line=data["lines"][0]
                number_expected[raw]={"words":[w["norm"] for w in line["words"]],
                    "known":bool(line["words"]) and all(w["known"] for w in line["words"]),"text":line["text"]}
            row.update(known=sum(x["known"] for x in number_expected.values()),
                missing=[raw for raw,x in number_expected.items() if not x["known"]])
        else:
            counts=Counter()
            missing=[]
            lookup_only=[]
            no_meaning=[]
            for raw in words:
                result=engine.word_info(raw)
                word=result["norm"]
                entry=engine.info.get(word)
                known=bool(result["known"] and entry and entry["prons"])
                verified=bool(entry and engine.verified_result_word(word))
                browser_expected[word]={"prons":entry["prons"] if entry else [],
                    "confidence":entry["conf"] if entry else None,"eligible":verified}
                if known:
                    counts["known"]+=1
                else:
                    missing.append(raw)
                if verified:
                    counts["eligible"]+=1
                elif known:
                    lookup_only.append(raw)
                flags=meaning_flags(word,senses,forms)
                counts.update(k for k,v in flags.items() if v)
                if not flags["meaning"]:
                    no_meaning.append(raw)
            row.update({k:counts[k] for k in ("known","eligible","meaning","wordnet_synonym","wordnet_antonym","source_review")})
            row.update(missing=missing,known_lookup_only=lookup_only,no_shipped_meaning=no_meaning)
        rows[key]=row
    meanings=Counter()
    for w in eligible:
        meanings.update(k for k,v in meaning_flags(w,senses,forms).items() if v)
    return rows,browser_expected,number_expected,{
      "indexed_spellings":len(engine.words),
      "confidence":dict(Counter(engine.info[w]["conf"] for w in engine.words)),
      "verified_result_words":len(eligible),
      "verified_confidence":dict(Counter(engine.info[w]["conf"] for w in eligible)),
      "alternate_verified_readings":sum(len(engine.info[w]["prons"])>1 for w in eligible),
      "phonemes":phonemes,
      "verified_words_with_shipped_data":dict(meanings)}


def audit_browser(site, expected, numbers):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*args):
            pass
    results=[]
    with tempfile.TemporaryDirectory() as directory:
        os.symlink(site.resolve(),Path(directory)/"rhyme-app")
        server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=directory))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        url=f"http://127.0.0.1:{server.server_address[1]}/rhyme-app/"
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for scope in ("","phone/"):
                    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
                        page=context.new_page()
                        page.goto(url+scope+"?w=night")
                        expect(page.locator("#status strong")).to_have_text("night",timeout=30000)
                        page.wait_for_function("!!navigator.serviceWorker.controller")
                        context.set_offline(True)
                        data=page.evaluate("""async ({expected,numbers})=>{
                          const {W,verifiedResultWord,strip}=soundData();
                          const mismatch=[];
                          for(const [word,wanted] of Object.entries(expected)){
                            const row=W.info.get(word);
                            const actual={prons:row?row.prons.map(p=>p.join(" ")):[],
                              confidence:row?.conf??null,eligible:row?!!verifiedResultWord(word):false};
                            if(JSON.stringify(actual)!==JSON.stringify(wanted))mismatch.push({word,wanted,actual});
                          }
                          const actualNumbers={};
                          for(const raw of Object.keys(numbers)){
                            const body=await(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text:raw})})).json();
                            const l=body.lines?.[0];
                            actualNumbers[raw]={words:(l?.words||[]).map(w=>w.norm),known:!!l?.words.length&&l.words.every(w=>w.known),text:l?.text??null};
                          }
                          const eligible=W.words.filter(w=>verifiedResultWord(w));
                          const phones=new Set();
                          for(const w of eligible)for(const p of W.info.get(w).prons)for(const n of p)phones.add(strip(n));
                          return {sample_mismatches:mismatch,numbers:actualNumbers,verified_words:eligible.length,phonemes:[...phones].sort()};
                        }""",{"expected":expected,"numbers":numbers})
                        mismatches={raw:{"expected":numbers[raw],"actual":value} for raw,value in data["numbers"].items() if value!=numbers[raw]}
                        results.append({"format":scope or "static","sample_lexical_words":len(expected),
                             "sample_mismatches":data["sample_mismatches"],"numeric_mismatches":mismatches,
                             "verified_words":data["verified_words"],"phonemes":data["phonemes"]})
                browser.close()
        finally:
            server.shutdown()
    return results


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site",type=Path,default=ROOT/"site")
    parser.add_argument("--samples",type=Path,default=ROOT/"docs/vocabulary-audit-samples.json")
    args=parser.parse_args()
    samples=json.loads(args.samples.read_text())
    if list(samples)!=[f"2.{i}" for i in range(2,34)]:
        raise ValueError("Expected every category 2.2–2.33")
    senses,forms=definition_inventory(args.site/"data/definitions")
    engine=Engine()
    rows,expected,numbers,inventory=measure(engine,samples,senses,forms)
    browser=audit_browser(args.site,expected,numbers)
    primary={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (args.site/"data/definitions").glob("*.json")}
    preview={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (args.site/"phone/data/definitions").glob("*.json")}
    print(json.dumps({"categories":rows,"inventory":inventory,"browser":browser,
          "definition_shards_identical":primary==preview,"definition_shards":len(primary)},indent=2,ensure_ascii=False))
    # Report adverse data rather than pretending categories are comprehensive.
    return bool(primary!=preview or any(r["sample_mismatches"] or r["numeric_mismatches"] or
        r["verified_words"]!=inventory["verified_result_words"] or r["phonemes"]!=inventory["phonemes"] for r in browser))


if __name__=="__main__":
    raise SystemExit(main())
