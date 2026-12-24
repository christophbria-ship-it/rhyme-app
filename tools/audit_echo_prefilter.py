"""Paired temporary echo-search optimization experiment, no product mutation."""
import argparse
import functools
import hashlib
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading

from playwright.sync_api import sync_playwright,expect

QUERIES=[
    ("warmongering",{"kind":"Words"}),
    ("warmongering",{"kind":"Phrases"}),
    ("warmongering",{"kind":"Words","accent":"PinPen"}),
    ("warmongering",{"kind":"Words","accent":"North"}),
    ("running",{"kind":"Words","accent":"North"}),
    ("timing",{"kind":"Words","accent":"Sung"}),
    ("funny",{"kind":"Words","accent":"Rap"}),
    ("never met",{"kind":"Phrases"}),
    ("better yet",{"kind":"Phrases","accent":"Nonrhotic"}),
    ("orange",{"kind":"Words","accent":"Merged"}),
    ("water",{"kind":"Words","accent":"Flap"}),
    ("happened",{"kind":"Words","accent":"Cluster"}),
    ("warmongering",{"kind":"Words"}),
    ("warmongering",{"kind":"Phrases"}),
    ("family",{"kind":"My lyric lines","lyrics":"Happily\nI see a family\nEarlier on"}),
    ("warmongering",{"kind":"Words","endingSize":"2"}),
    ("never met",{"kind":"Phrases","mode":"Rhymes and related words"}),
    ("love",{"kind":"Words","mode":"Related words only"})
]

def candidate(source,phone,strategy="collector"):
    s=source
    start=s.index("  function echoKey(ph) {")
    end=s.index("  function* expressionEntries",start)
    part=s[start:end].replace('if (!/[012]$/.test(ph[i])) continue;',
            'const phone=ph[i], stress=phone[phone.length-1];\n      if (stress!=="0" && stress!=="1" && stress!=="2") continue;')
    s=s[:start]+part+s[end:]
    if strategy=="skip-keys":
        begin=s.index("          const ck = ",s.index("for (const [word, record] of o.kind"))
        end=s.index("          if (m < strictMinimum)",begin)
        original=s[begin:end]
        if "const ck = keys(ph)," not in original and 'const ck = focus === "Embedded" ? null : keys(ph),' not in original:
            raise ValueError("missing ending classifier anchor")
        changed=original.replace("const ck = keys(ph),","const ck = echo ? null : keys(ph),").replace('const ck = focus === "Embedded" ? null : keys(ph),','const ck = echo || focus === "Embedded" ? null : keys(ph),')
        changed=changed.replace("ct = tail(ph),","ct = echo && !o.endingSize ? null : tail(ph),")
        changed=changed.replace("same = ck.perfect === k.perfect,","same = !echo && ck.perfect === k.perfect,").replace('same = (ck ? ck.perfect : ct.map(strip).join(" ")) === k.perfect,','same = !echo && (ck ? ck.perfect : ct.map(strip).join(" ")) === k.perfect,')
        changed=changed.replace("asson = !!beat", "asson = !echo && !!beat").replace("asson = k.asson", "asson = !echo && k.asson").replace("cons = k.conson", "cons = !echo && k.conson")
        return s[:begin]+changed+s[end:]
    if strategy=="reading":
        anchor='''      for (const [word, record] of o.kind === "My lyric lines" ? personal : pool) {
        const phrase'''
        change='''      for (const [word, record] of o.kind === "My lyric lines" ? personal : pool) {
        // Test the required raw echo once, before metadata and ranking work.
        // Adjusted/association modes still evaluate their actual candidates.
        const prefilteredEcho=!!echoTarget && !o.accent && !related.has(word);
        const rawReadings=prefilteredEcho?record.prons.filter(p=>echoKey(p)===echoTarget):record.prons;
        if (!rawReadings.length) continue;
        const phrase'''
        if s.count(anchor)!=1:raise ValueError("missing scoring anchor")
        s=s.replace(anchor,change)
        s=s.replace("for (const raw of record.prons) {","for (const raw of rawReadings) {")
        s=s.replace("const echoMatch = echoTarget && echoKey(ph) === echoTarget;",
                    "const echoMatch = echoTarget && (prefilteredEcho || echoKey(ph) === echoTarget);")
        return s
    s=s.replace("function collectEchoes(W, pool, backing, accent, phrases)",
                "function collectEchoes(W, pool, backing, accent, target, phrases)")
    old='''          if (phrases) pool.set(item[0], item[1]);
          else { const word = W.words[item]; pool.set(word, W.info.get(word)); }''' if phone else '''          if (phrases) pool.set(item[0], item[1]);
          else pool.set(item, W.info.get(item));'''
    word="W.words[item]" if phone else "item"
    new='''          const word=phrases?item[0]:'''+word+''', record=phrases?item[1]:W.info.get(word);
          // In the unadjusted mode only, exact ending echo is a necessary
          // condition. Related associations are added separately downstream.
          if (!accent && !record.prons.some(ph=>echoKey(ph)===target)) continue;
          pool.set(word,record);'''
    if s.count(old)!=1:raise ValueError("missing collector anchor")
    s=s.replace(old,new)
    s=s.replace("collectEchoes(W, pool, backing, o.accent);","collectEchoes(W, pool, backing, o.accent, echoTarget);")
    s=s.replace("collectEchoes(W, pool, backing, o.accent, phrases);","collectEchoes(W, pool, backing, o.accent, echoTarget, phrases);")
    return s

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*_):pass

def run(site,strategy):
    results=[]
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        for fmt,scope in (("primary",""),("phone","phone/")):
            for variant in ("baseline","candidate"):
                source=site/scope;dest=root/fmt/variant;dest.mkdir(parents=True)
                for path in source.iterdir():
                    if path.name=="sounds.js" and variant=="candidate":
                        (dest/path.name).write_text(candidate(path.read_text(),fmt=="phone",strategy))
                    else:(dest/path.name).symlink_to(path.resolve(),target_is_directory=path.is_dir())
        with ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=temp)) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            with sync_playwright() as pw:
                b=pw.chromium.launch()
                for width in (320,360,412):
                    for fmt in ("primary","phone"):
                        for variant in (("baseline","candidate") if width!=360 else ("candidate","baseline")):
                            with b.new_context(viewport={"width":width,"height":780},has_touch=True,
                                               service_workers="block") as ctx:
                                p=ctx.new_page();cdp=ctx.new_cdp_session(p)
                                cdp.send("Emulation.setCPUThrottlingRate",{"rate":4})
                                p.goto(f"http://127.0.0.1:{server.server_port}/{fmt}/{variant}/?w=forget")
                                expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=120000)
                                data=p.evaluate("""async fixtures=>{
                                  const out=[];
                                  for(const [term,opts] of fixtures){
                                    const start=performance.now(),r=await SoundSearch.run(term,{focus:"Vowel echoes",...opts});
                                    out.push({term,opts,ms:performance.now()-start,rows:r.rows.map(x=>[x.word,x.strength,x.score,x.raw,x.adjustedQuery,x.type])});
                                  }
                                  return out;
                                }""",QUERIES)
                                rows=[{"query":r["term"],"options":r["opts"],"ms":r["ms"],"count":len(r["rows"]),
                                       "sha256":hashlib.sha256(json.dumps(r["rows"],ensure_ascii=False).encode()).hexdigest()} for r in data]
                                results.append({"format":fmt,"width":width,"variant":variant,"rows":rows})
                                print(fmt,width,variant,round(rows[0]["ms"],2),round(rows[1]["ms"],2),flush=True)
                b.close()
            server.shutdown()
    return results

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--site",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--strategy",choices=["collector","reading","skip-keys"],default="collector")
    a=p.parse_args();d=run(a.site,a.strategy);a.output.write_text(json.dumps(d,indent=2)+"\n")
    for fmt in ("primary","phone"):
        for width in (320,360,412):
            x,y=(next(r for r in d if r["format"]==fmt and r["width"]==width and r["variant"]==v) for v in ("baseline","candidate"))
            assert [(r["sha256"],r["count"]) for r in x["rows"]]==[(r["sha256"],r["count"]) for r in y["rows"]]
