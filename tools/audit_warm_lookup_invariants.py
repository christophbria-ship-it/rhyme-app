"""Paired warm UI and exact response experiment; temporary files only."""
import argparse
import functools
import hashlib
import http.server
import json
from pathlib import Path
import shutil
import statistics
import sys
import tempfile
import threading
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.audit_mobile_search_speed import SEARCH_JS,QUERIES,summarize

def change_shim(source):
    old='''function tail(ph){for(const m of["1","2"]){let i=-1;ph.forEach((p,j)=>{if(p.endsWith(m))i=j});if(i>=0)return ph.slice(i)}
  let i=-1;ph.forEach((p,j)=>{if(isV(p))i=j});return i>=0?ph.slice(i):ph}
function keys(ph){const raw=tail(ph),t=raw.map(strip),stressed=raw.some(p=>/[12]$/.test(p));'''
    new='''function tail(ph){for(const m of["1","2"]){for(let i=ph.length-1;i>=0;i--)if(ph[i].endsWith(m))return ph.slice(i)}
  for(let i=ph.length-1;i>=0;i--)if(isV(ph[i]))return ph.slice(i);return ph}
function keys(ph,raw){if(!Array.isArray(raw))raw=tail(ph);const t=raw.map(strip),stressed=raw.some(p=>/[12]$/.test(p));'''
    assert source.count(old)==1
    return source.replace(old,new).replace('function segments(ph){const s=[];for(const p of tail(ph).map(strip))','function segments(ph,raw){if(!Array.isArray(raw))raw=tail(ph);const s=[];for(const p of raw.map(strip))',1)

def change_sounds(s,phone):
    old=r'''  const stress = (p) =>
    p
      .filter((x) => /\d/.test(x))
      .map((x) => x.at(-1))
      .join("");'''
    new=r'''  const stress = (p) => {
    let out = "";
    for (const x of p) if (/\d/.test(x)) out += x.at(-1);
    return out;
  };'''
    assert s.count(old)==1
    s=s.replace(old,new)
    if phone:
        marker='    const selfEnding = word => word === query.last || word === writtenEnd || word === alt?.last;'
        assert s.count(marker)==1
        s=s.replace(marker,marker+'\n    const queryText = query.tokens.join(" ");')
        s=s.replace('word === query.tokens.join(" ")','word === queryText')
        old='''          const ck = echo ? null : keys(ph),
            m = matched(target, ph),
            ct = echo && !o.endingSize ? null : tail(ph),'''
        new='''          const ct = echo && !o.endingSize ? null : tail(ph),
            ck = echo ? null : keys(ph,ct),
            m = matched(target, ph),'''
    else:
        old='''          const ck = focus === "Embedded" ? null : keys(ph),
            m = matched(target, ph),
            ct = tail(ph),'''
        new='''          const ct = tail(ph),
            ck = focus === "Embedded" ? null : keys(ph,ct),
            m = matched(target, ph),'''
    assert s.count(old)==1
    s=s.replace(old,new)
    marker='        suffix = end.map(strip).join(" ");'
    assert s.count(marker)==1
    s=s.replace(marker,marker+'\n      const endingPattern = pattern(end), endingBeat = beat.slice(-2);')
    # Swap only uses below the declarations.
    a=s.index('      const endingPattern =')
    b=s.index('\n',a)
    s=s[:b]+s[b:].replace('pattern(end)','endingPattern').replace('beat.slice(-2)','endingBeat').replace('segments(ph);','segments(ph,ct);')
    return s

CASES=[
 ("forget",{}),("night",{}),("break",{}),("fields",{}),("tickets",{}),("motion",{}),("light",{}),("running",{}),
 ("forget",{"range":0}),("forget",{"range":100}),("forget",{"names":True}),("forget",{"kind":"Phrases","range":0}),
 ("warmongering",{"focus":"Vowel echoes","accent":"North"}),("orange",{"focus":"Vowel echoes","kind":"Phrases"}),
 ("door hinge",{"focus":"End rhyme","kind":"Phrases"}),("orange",{"accent":"Merged","range":100}),
 ("love",{"focus":"Embedded","range":100}),("cat",{"focus":"Beginning","range":0}),("orange",{"focus":"Singing"}),
 ("row",{"pron":"1","range":0}),("night",{"endingSize":"1","range":24}),("night",{"theme":"love","only":True}),
 ("near",{"accent":"Nonrhotic","range":100}),("hello world",{"kind":"My lyric lines","lyrics":"Little world\nA cold world","range":100}),
 ("cat",{"focus":"Pararhyme","range":100}),("night",{"mode":"Rhymes and related words","range":24}),("cat",{"sort":"alpha","range":24})
]
def make_candidate(site,dest):
    # Copy only file links; replace the four source files in the private build.
    shutil.copytree(site,dest,copy_function=__import__("os").link)
    for scope in ("","phone/"):
        p=dest/scope
        for name,fn in (("api-shim.js",change_shim),("sounds.js",lambda s:change_sounds(s,bool(scope)))):
            path=p/name
            text=fn(path.read_text())
            path.unlink()
            path.write_text(text)

def capture(site, repeats):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self,*args):
            pass
    outputs=[]
    with tempfile.TemporaryDirectory(dir=site.parent) as t:
        root=Path(t)
        (root/"baseline").symlink_to(site,target_is_directory=True)
        make_candidate(site,root/"candidate")
        server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=t))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for i in range(repeats):
                    for variant in (("baseline","candidate") if i%2==0 else ("candidate","baseline")):
                        for scope in ("","phone/"):
                            with browser.new_context(viewport={"width":412,"height":892},has_touch=True,device_scale_factor=2,service_workers="block") as context:
                                page=context.new_page()
                                cdp=context.new_cdp_session(page);cdp.send("Emulation.setCPUThrottlingRate",{"rate":2})
                                page.goto(f"http://127.0.0.1:{server.server_address[1]}/{variant}/{scope}?w=hello")
                                page.wait_for_function("document.querySelector('#status')?.dataset.state==='done'",timeout=60000)
                                page.evaluate("""()=>{
                                  window.lookupTimes=[];
                                  const run=SoundSearch.run;
                                  SoundSearch.run=async (...args)=>{const t=performance.now();try{return await run(...args)}finally{lookupTimes.push(performance.now()-t)}}
                                }""")
                                samples=[]
                                for q in QUERIES:
                                    row=page.evaluate(SEARCH_JS,q)
                                    row["engine_ms"]=page.evaluate("lookupTimes.at(-1)")
                                    samples.append(row)
                                exact=page.evaluate("""async cases=>{
                                  const out=[];
                                  for(const [word,o] of cases){
                                    const r=await SoundSearch.run(word,{range:24,sort:"score",mode:"Rhymes only",...o});
                                    out.push(r.rows.map(x=>[x.word,x.strength,x.score,x.raw,x.adjustedQuery,x.type]));
                                  }
                                  return out;
                                }""",CASES)
                                digests=[{"case":case,"count":len(rows),"sha256":hashlib.sha256(json.dumps(rows,ensure_ascii=False).encode()).hexdigest()} for case,rows in zip(CASES,exact,strict=True)]
                                entry={"trial":i+1,"variant":variant,"format":scope or "primary","samples":samples,"summary":summarize(samples),"response_digests":digests}
                                outputs.append(entry);print(f"{i+1} {variant} {scope or 'primary'} complete",file=sys.stderr,flush=True)
                browser.close()
        finally:
            server.shutdown();thread.join()
    return outputs
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--site",type=Path,default=ROOT/"site");p.add_argument("--repeats",type=int,default=3);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    a.output.write_text(json.dumps(capture(a.site.resolve(),a.repeats),indent=2)+"\n")
