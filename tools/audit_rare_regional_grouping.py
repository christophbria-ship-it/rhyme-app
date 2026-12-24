"""Capture rare-rhyme membership, strength and phrase order in both offline builds."""
import argparse
import functools
import json
import os
from pathlib import Path
import threading
import tempfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright

QUERIES = ("orange", "purple", "silver", "month", "forget", "door hinge", "never met")
def capture(site):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *_):
            pass
    results = {}
    with tempfile.TemporaryDirectory() as directory:
        os.symlink(site.resolve(), Path(directory) / "rhyme-app")
        server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=directory))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                for scope in ("", "phone/"):
                    with browser.new_context(viewport={"width":360,"height":800}, has_touch=True) as context:
                        page = context.new_page()
                        page.goto(f"http://127.0.0.1:{server.server_address[1]}/rhyme-app/{scope}")
                        page.wait_for_function("!!window.SoundSearch")
                        results[scope or "static"] = page.evaluate("""async words => {
                            const out = {};
                            for (const word of words) for (const range of [0, 24, 100]) {
                                const {rows} = await SoundSearch.run(word,{range,sort:"score",mode:"Rhymes only",focus:"End rhyme"});
                                out[word+":"+range] = rows.map(r => [r.word,r.strength,r.type,r.m]);
                            }
                            return out;
                        }""", list(QUERIES))
                browser.close()
        finally:
            server.shutdown()
    return results

def compare(before, after):
    report = []
    for scope, cases in before.items():
        for key, old in cases.items():
            new = after[scope][key]
            left, right = ({r[0]:r[1:] for r in rows} for rows in (old,new))
            common = left.keys() & right.keys()
            changed = sorted(w for w in common if left[w] != right[w])
            stable = [r[0] for r in old if r[0] in common]
            reordered = [r[0] for r in new if r[0] in common]
            ranks = {w:i for i,w in enumerate(reordered,1)}
            moved = [dict(word=w,before=i,after=ranks[w]) for i,w in enumerate(stable,1) if i!=ranks[w]]
            report.append(dict(format=scope,case=key,before=len(old),after=len(new),
                added=len(right.keys()-left.keys()),removed=sorted(left.keys()-right.keys()),
                changed=changed,retained_order_changed=len(moved),phrase_order_changed=sum(" " in m["word"] for m in moved),
                first_rank_changes=moved[:20],new_strict=[r[0] for r in new if r[1]==100 and r[0] not in left],
                before_top20=old[:20],after_top20=new[:20]))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=Path(__file__).resolve().parents[1]/"site")
    parser.add_argument("--compare", nargs=2, type=Path, metavar=("BEFORE", "AFTER"))
    args = parser.parse_args()
    if args.compare:
        print(json.dumps(compare(*(json.loads(p.read_text()) for p in args.compare)), indent=2))
    else:
        print(json.dumps(capture(args.site)))
