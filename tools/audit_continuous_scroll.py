"""Measure actual-rendered, automatic long-list scrolling in Chromium.
Usage: python tools/audit_continuous_scroll.py SITE REPORT.json [WIDTH ...]
A 4x CPU mobile browser proxy, not physical-phone timing. No explicit Show
more clicks: each batch must be revealed by the real intersection observer.
"""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright, expect

p=argparse.ArgumentParser()
p.add_argument("site",type=Path)
p.add_argument("report",type=Path)
p.add_argument("width",nargs="*",type=int,default=[320,360,412])
p.add_argument("--legacy-probe",action="store_true",help="Reproduce the initial per-frame DOM-counting instrumentation")
args=p.parse_args()

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self,*_): pass

server=ThreadingHTTPServer(("127.0.0.1",0),partial(QuietHandler,directory=str(args.site.resolve())))
Thread(target=server.serve_forever,daemon=True).start()
script=r"""async ({expected,legacy})=>{
  // The original stress probe queried the entire result DOM on every
  // animation frame. Track real append mutations instead, without a
  // repeated full-list query affecting the scrolling workload.
  const rendered=new Set(document.querySelectorAll('#results .rhyme-row'));
  const collect=(node,fn)=>{
    if(node.nodeType!==1)return;
    if(node.matches('.rhyme-row'))fn(node);
    for(const row of node.querySelectorAll('.rhyme-row'))fn(row);
  };
  const mutation=new MutationObserver(records=>{
    for(const record of records){
      for(const node of record.addedNodes)collect(node,row=>rendered.add(row));
      for(const node of record.removedNodes)collect(node,row=>{
        if(!document.querySelector('#results').contains(row))rendered.delete(row);
      });
    }
  });
  if(!legacy)mutation.observe(document.querySelector('#results'),{childList:true,subtree:true});
  const rowCount=()=>legacy?document.querySelectorAll('#results .rhyme-row').length:rendered.size;
  const maxY=()=>document.scrollingElement.scrollHeight-innerHeight;
  const quant=(a,p)=>[...a].sort((x,y)=>x-y)[Math.max(0,Math.ceil(a.length*p)-1)]||0;
  const long=[];
  const obs=new PerformanceObserver(list=>long.push(...list.getEntries().map(e=>e.duration)));
  obs.observe({type:"longtask"});
  const step=180;
  const direction=async down=>{
    const start=performance.now(),frames=[],batches=[];
    let lastTime=start,lastY=scrollY,lastN=rowCount(),lastAdvance=start,maxWait=0,backward=0;
    for(;;){
      await new Promise(resolve=>requestAnimationFrame(resolve));
      const now=performance.now(),n=rowCount(),y=scrollY;
      frames.push(now-lastTime);
      lastTime=now;
      if(n!==lastN){batches.push(n-lastN);lastN=n;lastAdvance=now}
      if(Math.abs(y-lastY)>1){if(down&&y<lastY-2||!down&&y>lastY+2)backward++;lastAdvance=now;lastY=y}
      if((down&&n===expected&&y>=maxY()-2)||(!down&&y<=2))break;
      maxWait=Math.max(maxWait,now-lastAdvance);
      if(now-lastAdvance>5000||now-start>120000)
        throw Error("Scroll stalled: "+JSON.stringify({down,n,expected,y,maxY:maxY(),maxWait}));
      window.scrollBy({top:down?step:-step,behavior:"instant"});
    }
    return {durationMs:performance.now()-start,frames:frames.length,
      medianFrameMs:quant(frames,.5),p95FrameMs:quant(frames,.95),maxFrameMs:Math.max(...frames),
      framesOver50ms:frames.filter(t=>t>50).length, maxWaitMs:maxWait,backward,
      autoBatches:batches,finalRows:rowCount(),finalY:scrollY};
  };
  const initialRows=rowCount();
  const down=await direction(true);
  const rows=[...document.querySelectorAll('#results .rhyme-row')].map(row=>
    [row.value,row.querySelector('[data-w]').dataset.w]);
  const sticky=[...document.querySelectorAll('#f #q,#f #go')].every(el=>{
     const r=el.getBoundingClientRect();
     const hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
     return r.top>=0&&r.bottom<=innerHeight&&(hit===el||el.contains(hit));
  });
  const up=await direction(false);
  await new Promise(r=>requestAnimationFrame(r));
  obs.disconnect();
  mutation.disconnect();
  return {initialRows,down,up,longTasks:long,sticky,rows,overflow:document.documentElement.scrollWidth>innerWidth};
}"""
results=[]
try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for width in args.width:
            for scope in ("","phone/"):
                ctx=browser.new_context(viewport={"width":width,"height":780},has_touch=True)
                page=ctx.new_page()
                cdp=ctx.new_cdp_session(page)
                cdp.send("Emulation.setCPUThrottlingRate",{"rate":4})
                page.goto(f"http://127.0.0.1:{server.server_port}/{scope}?w=night")
                expect(page.locator("#status strong")).to_have_text("night",timeout=60000)
                page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
                ctx.set_offline(True)
                page.tap("#filters summary")
                page.select_option("#kind","Words")
                page.locator("#range").press("End")
                expect(page.locator("#range")).to_have_value("100")
                expected=page.evaluate("""async ()=>(await SoundSearch.run('night',{kind:'Words',range:100})).rows.map(r=>r.word)""")
                assert len(expected)>1000 and len(set(expected))==len(expected)
                expect(page.locator("#status")).to_contain_text(f"{len(expected)} results",timeout=60000)
                if page.locator("#filters").evaluate("e=>e.open"): page.tap("#filters summary")
                page.evaluate("scrollTo({top:0,behavior:'instant'})")
                cdp.send("Performance.enable")
                perf_before={m["name"]:m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
                measured=page.evaluate(script,{"expected":len(expected),"legacy":args.legacy_probe})
                perf_after={m["name"]:m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
                measured["cdpPerfDelta"]={key:perf_after[key]-perf_before.get(key,0) for key in
                    ("LayoutCount","RecalcStyleCount","LayoutDuration","RecalcStyleDuration","ScriptDuration","TaskDuration")
                    if key in perf_after}
                assert measured["rows"]==[[i,w] for i,w in enumerate(expected,1)]
                assert measured["sticky"] and not measured["overflow"]
                measured.pop("rows")
                row={"scope":scope or "primary","width":width,"browser":browser.version,
                     "cpuRate":4,"probe":"per-frame DOM queries" if args.legacy_probe else "mutation-tracked row count","expectedRows":len(expected),**measured}
                print(json.dumps(row),flush=True)
                results.append(row)
                args.report.write_text(json.dumps(results,indent=2)+"\n")
                ctx.close()
        browser.close()
finally:
    server.shutdown()
