"""Reproduce explicit root tab and row-detail CSS state candidate (no relational selector)."""
from pathlib import Path
import argparse
ROOT=Path(__file__).resolve().parents[1]
def patch(path):
    p=ROOT/path;s=p.read_text()
    if p.name=="app.js":
        pairs=[('document.body.dataset.tab=t;if(t===\'pad\')padAnalyze()',
                'document.body.dataset.tab=t;document.documentElement.dataset.tab=t;if(t===\'pad\')padAnalyze()')]
    elif p.name=="songsheet.js":
        pairs=[('''            li.lastChild.remove();
            expanded.delete(x.word);''','''            li.lastChild.remove();
            li.classList.remove("detail-open");
            expanded.delete(x.word);'''),
               ('''    li.append(info);
    const { W, tail, strip, isV } = soundData();''','''    li.append(info);
    li.classList.add("detail-open");
    const { W, tail, strip, isV } = soundData();''')]
    else:pairs=[('html:has(body[data-tab="rhymes"])','html[data-tab="rhymes"]'),
                ('#results .rhyme-row:has(.info)','#results .rhyme-row.detail-open')]
    for old,new in pairs:
        if s.count(old)!=1:raise ValueError("Missing or ambiguous anchor "+str(path)+": "+old)
        s=s.replace(old,new,1)
    return s
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply-to-source",action="store_true",required=True,help="Explicitly mutate only a disposable development source tree; restore after the experiment.")
    parser.parse_args()
    paths=[f"{scope}static/{name}" for scope in ("","phone/") for name in ("app.js","songsheet.js","songsheet.css")]
    changes={path:patch(path) for path in paths}
    for path,s in changes.items():(ROOT/path).write_text(s)
if __name__=="__main__":main()
