"""Profile the lyrics pad under a fixed synthetic mobile CPU/viewport setup.

Only synthetic lyrics are submitted. Timings are host-relative Chromium, not
actual Galaxy A16 hardware measurements. Keep rejections and stale DOM visible.
"""
import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import statistics
import tempfile
import threading

from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
COMMON=("go\nno\nso\nshow\n"*500).rstrip()
MID=COMMON.index("go",len(COMMON)//2)
EDITED=COMMON[:MID]+"cat"+COMMON[MID+2:]
BOUNDARY=("the night is still and bright".ljust(29)+"\n")*1999+"the light is still and bright".ljust(30)
LONG="x"*9999
PROFILE={"width":360,"height":800,"dpr":2,"cpu":4,"touch":True}

SCENARIO_JS="""async ({action,value,expected,key,edit})=>{
  const pad=document.querySelector("#pad"),plan=document.querySelector("#padPlan"),
        stats=document.querySelector("#padStats"),lines=document.querySelector("#padLines");
  let observer,timer;
  const started=performance.now();
  const result=await new Promise(resolve=>{
    const done=state=>{
      observer.disconnect();clearTimeout(timer);
      const text=stats.textContent,match=text.match(/(\\d+) lines? · (\\d+) words? · (\\d+) syllables?/);
      resolve({state,ms:Math.round((performance.now()-started)*100)/100,
        line_nodes:lines.children.length,
        analyzed_lines:match?Number(match[1]):null,
        analyzed_words:match?Number(match[2]):null,
        analyzed_syllables:match?Number(match[3]):null,
        invalid_plan:text.includes("Target scheme should be"),
        plan:text.match(/Plan ([A-H]{2,8})/)?.[1]??null,
        alert:stats.querySelector('[role="alert"]')?.textContent??null,
        draft_intact:pad.value===expected,
        stored_intact:localStorage.getItem(key)===expected,
        overflow_px:Math.max(0,document.documentElement.scrollWidth-innerWidth),
        focused:document.activeElement?.id??null});
    };
    observer=new MutationObserver(()=>done("rendered"));
    observer.observe(stats,{childList:true,characterData:true,subtree:true});
    timer=setTimeout(()=>done("timeout"),30000);
    if(action==="plan"){
      plan.value=value;plan.dispatchEvent(new Event("input",{bubbles:true}));
    }else if(action==="edit"){
      pad.focus();pad.setSelectionRange(edit.start,edit.end);
      pad.dispatchEvent(new InputEvent("beforeinput",{bubbles:true,inputType:"insertText",data:edit.text}));
      pad.setRangeText(edit.text,edit.start,edit.end,"end");
      pad.dispatchEvent(new InputEvent("input",{bubbles:true,inputType:"insertText",data:edit.text}));
    }else{
      pad.value=value;pad.dispatchEvent(new Event("input",{bubbles:true}));
    }
  });
  result.frame_ms=await Promise.race([
     new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(Math.round((performance.now()-started)*100)/100)))),
     new Promise(resolve=>setTimeout(()=>resolve(null),3000))
  ]);
  return result;
}"""


def metrics(values):
    valid=sorted(values)
    return {"count":len(valid),"median":round(statistics.median(valid),2) if valid else None,
            "p95":round(valid[math.ceil(.95*len(valid))-1],2) if valid else None,
            "maximum":max(valid) if valid else None}


def run(site,repeats):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*_):pass
    trials=[]
    with tempfile.TemporaryDirectory() as temp:
        os.symlink(site.resolve(),Path(temp)/"rhyme-app")
        server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=temp))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch();version=browser.version
                for iteration in range(1,repeats+1):
                    for scope in ("","phone/"):
                        with browser.new_context(viewport={"width":PROFILE["width"],"height":PROFILE["height"]},
                                device_scale_factor=PROFILE["dpr"],has_touch=True,is_mobile=True) as ctx:
                            page=ctx.new_page();cdp=ctx.new_cdp_session(page)
                            cdp.send("Emulation.setCPUThrottlingRate",{"rate":PROFILE["cpu"]})
                            page.goto(f"http://127.0.0.1:{server.server_address[1]}/rhyme-app/{scope}?w=hello",timeout=120000)
                            expect(page.locator("#status strong")).to_have_text("hello",timeout=120000)
                            page.wait_for_function("!!navigator.serviceWorker.controller",timeout=120000)
                            ctx.set_offline(True)
                            page.tap("#t-pad")
                            key="phone-rhymer-pad" if scope else "rhymer-pad"
                            scenarios=[]
                            def measure(label,action,value,expected,edit=None):
                                r=page.evaluate(SCENARIO_JS,{"action":action,"value":value,
                                    "expected":expected,"key":key,"edit":edit})
                                scenarios.append({"label":label,"chars":len(expected),"source_lines":len(expected.split("\n")),**r})
                                if r["state"]=="timeout":
                                    raise RuntimeError(f"{scope} {label} timed out")
                            measure("common-2000","fill",COMMON,COMMON)
                            # Actual keyboard focus order, no simulated physical IME.
                            page.locator("#padPlan").focus()
                            page.keyboard.press("Tab")
                            forward=page.evaluate("document.activeElement?.id")
                            page.keyboard.press("Shift+Tab")
                            backward=page.evaluate("document.activeElement?.id")
                            page.keyboard.press("Tab")
                            after=page.evaluate("document.activeElement?.id")
                            keyboard={"tab_from_plan":forward,"shift_tab_from_pad":backward,"tab_back":after,
                                      "intact":page.locator("#pad").input_value()==COMMON}
                            measure("edit-middle","edit",None,EDITED,{"start":MID,"end":MID+2,"text":"cat"})
                            measure("invalid-plan-Z","plan","Z",EDITED)
                            measure("invalid-plan-A1","plan","A1",EDITED)
                            measure("invalid-plan-IJ","plan","IJ",EDITED)
                            measure("valid-plan-ABAB","plan","ABAB",EDITED)
                            measure("free-plan","plan","",EDITED)
                            measure("uninterrupted-9999","fill",LONG,LONG)
                            measure("boundary-60000","fill",BOUNDARY,BOUNDARY)
                            measure("above-boundary","fill",BOUNDARY+"x",BOUNDARY+"x")
                            measure("recover-common","fill",COMMON,COMMON)
                            trials.append({"trial":iteration,"format":scope or "static","keyboard":keyboard,"scenarios":scenarios})
                            print(f"trial {iteration} {scope or 'static'} completed",file=__import__("sys").stderr,flush=True)
                browser.close()
        finally:server.shutdown()
    groups=[]
    for scope in ("static","phone/"):
        for label in [r["label"] for r in trials[0]["scenarios"]]:
            subset=[s for t in trials if t["format"]==scope for s in t["scenarios"] if s["label"]==label]
            groups.append({"format":scope,"label":label,"timing_ms":metrics([s["ms"] for s in subset]),
               "alerts":[s["alert"] for s in subset if s["alert"]],
               "intact":sum(s["draft_intact"] and s["stored_intact"] for s in subset),
               "line_nodes":[s["line_nodes"] for s in subset],
               "max_overflow_px":max(s["overflow_px"] for s in subset)})
    return {"browser":version,"profile":PROFILE,
        "protocol":"Offline ready dictionary, synthetic mobile CPU proxy. Input/plan event to stats DOM mutation includes debounce, plus two-frame paint opportunity; no physical IME or device timings.",
        "trials":trials,"groups":groups}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site",type=Path,default=ROOT/"site")
    parser.add_argument("--repeats",type=int,default=3)
    opts=parser.parse_args()
    if not 1<=opts.repeats<=3:raise ValueError("Expected 1–3 fresh trials")
    print(json.dumps(run(opts.site,opts.repeats),indent=2))
