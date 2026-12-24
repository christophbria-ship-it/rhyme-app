"""Review shared static formats for actual UI/API drift, not ranking identity."""
import argparse,json,threading
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
class H(SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
FIXTURES=[
 ("analyze-basic","POST","api/analyze",{"text":"night\nlight\nrain\nstrain"}),
 ("analyze-phrase","POST","api/analyze",{"text":"ice cream I scream\nvibration vie bray shun"}),
 ("analyze-held","POST","api/analyze",{"text":"[Verse]\nI will faaaall\nDown the wall\nI read the night","plan":"AAA"}),
 ("analyze-numeric","POST","api/analyze",{"text":"21 words\n101 birds"}),
 ("analyze-unknown","POST","api/analyze",{"text":"zzqxnight\nlight"}),
 ("line-basic","GET","api/line?prev=I+see+the+light&line=I+still",None),
 ("line-names","GET","api/line?prev=The+waves+were+crashing+at+my+feet&line=My+heart+was+skipping&names=1",None),
 ("line-held-related","GET","api/line?prev=Say+goooodbyeee&line=I+still&theme=related&theme_only=1",None),
 ("line-invalid","GET","api/line?prev=",None),
 ("verify","POST","api/verify",{"word":"night","items":["light","my light","zzqxnight","bright","a loan"]}),
 ("rank-basic","POST","api/rank_lines",{"line":"I see the light","lines":["I search at night","I wait at night","I hear the rain"]}),
 ("rank-held","POST","api/rank_lines",{"line":"Say goooodbyeee","lines":["Touch the skyyyy","I wonder why"]}),
 ("rank-invalid","POST","api/rank_lines",{"line":"","lines":[]}),
 ("related-grief","GET","api/related?word=grief&limit=30&phrases=30",None),
 ("related-love","GET","api/related?word=love&limit=30&phrases=30",None),
 ("suggest-typo","GET","api/suggest?q=for&limit=8",None),
 ("rhymes-plain","GET","api/rhymes?word=forget&limit=40",None),
 ("rhymes-syllables","GET","api/rhymes?word=night&syllables=2&limit=40",None),
 ("rhymes-theme","GET","api/rhymes?word=snow&theme=related&theme_only=1&limit=40",None),
 ("rhymes-invalid","GET","api/rhymes?word=",None),
]
def snapshot(browser,url,scope,trial):
    with browser.new_context(viewport={"width":360,"height":780},has_touch=True) as c:
        p=c.new_page();p.goto(url+scope)
        p.evaluate("window.RHYME_READY")
        controls=p.evaluate("""()=>{
          const rows=[...document.querySelectorAll('button[id],input[id],select[id],textarea[id],details[id]')];
          return rows.map(e=>({id:e.id,tag:e.tagName,type:e.type||null,role:e.getAttribute('role'),
            label:e.getAttribute('aria-label')||null,
            name:e.tagName==='BUTTON'?e.textContent.trim():null,
            options:e.tagName==='SELECT'?[...e.options].map(o=>[o.value,o.textContent.trim()]):null,
            checked:e.type==='checkbox'?e.checked:null})).sort((a,b)=>a.id.localeCompare(b.id));
        }""")
        results=[]
        for name,method,path,body in FIXTURES:
            result=p.evaluate("""async ({path,method,body})=>{
              const r=await fetch(path,method==='POST'?{method,body:JSON.stringify(body)}:undefined);
              const value=await r.json();if(value&&typeof value==='object')delete value.elapsed_ms;
              return {status:r.status,value};
            }""",{"path":path,"method":method,"body":body})
            results.append({"name":name,**result})
        return {"scope":scope or"primary","trial":trial,"controls":controls,"api":results}
def main():
    a=argparse.ArgumentParser();a.add_argument("--site",type=Path,default=ROOT/"site");a.add_argument("--output",type=Path,required=True);a.add_argument("--repeats",type=int,default=1);args=a.parse_args()
    cases=[]
    with ThreadingHTTPServer(("127.0.0.1",0),partial(H,directory=str(args.site))) as srv:
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        url=f"http://127.0.0.1:{srv.server_port}/"
        with sync_playwright() as pw:
            b=pw.chromium.launch()
            for trial in range(1,args.repeats+1):
                for scope in ("","phone/"):
                    cases.append(snapshot(b,url,scope,trial))
            b.close()
        srv.shutdown()
    report=[]
    for i in range(0,len(cases),2):
        x,y=cases[i:i+2];a={r["id"]:r for r in x["controls"]};b={r["id"]:r for r in y["controls"]}
        diffs=[{"id":k,"primary":a.get(k),"phone":b.get(k)} for k in sorted(set(a)|set(b)) if a.get(k)!=b.get(k)]
        api=[{"name":r["name"],"status_equal":r["status"]==s["status"],"value_equal":r["value"]==s["value"]} for r,s in zip(x["api"],y["api"])]
        report.append({"trial":x["trial"],"control_differences":diffs,"api":api})
    args.output.write_text(json.dumps({"cases":cases,"comparison":report},indent=2)+"\n")
    for r in report:print("trial",r["trial"],"control diffs",[d["id"] for d in r["control_differences"]],"API mismatches",[a["name"] for a in r["api"] if not a["value_equal"] or not a["status_equal"]])
if __name__=="__main__":main()
