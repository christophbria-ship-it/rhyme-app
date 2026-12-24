"""Repeat actual touch-driven core workflows in the two static formats.

Synthetic form filling is not a measurement of a native keyboard or human
dexterity. Timings are host-relative and exclude download setup. No account
or external API is used; all draft text is synthetic.
"""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import statistics
import threading
import time

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
DRAFT = "I remember the night\nI see the light"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def exercise(browser, root_url, scope, width, iteration):
    result = {"scope": scope or "primary", "width": width, "iteration": iteration,
              "tasks": [], "target_observations": [], "errors": []}
    with browser.new_context(viewport={"width": width, "height": 780},
                             device_scale_factor=2, has_touch=True, is_mobile=True) as ctx:
        page = ctx.new_page()
        page.set_default_timeout(12000)
        page.on("pageerror", lambda e: result["errors"].append(str(e)))
        cdp = ctx.new_cdp_session(page)
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
        taps = 0
        fills = 0
        selects = 0

        def tap(target):
            nonlocal taps
            loc = page.locator(target) if isinstance(target, str) else target
            loc.scroll_into_view_if_needed()
            box = loc.bounding_box()
            result["target_observations"].append({"target": str(target), "width": box["width"],
                                                  "height": box["height"]})
            loc.tap()
            taps += 1

        def fill(selector, text):
            nonlocal fills
            page.locator(selector).fill(text)
            fills += 1

        def task(name, fn):
            a, b, c, start = taps, fills, selects, time.perf_counter()
            record = {"task": name}
            try:
                fn()
                record["ok"] = True
            except Exception as exc:
                record.update(ok=False, error=str(exc))
            record.update(ms=round((time.perf_counter()-start)*1000, 2),
                          taps=taps-a, synthetic_fills=fills-b, synthetic_selects=selects-c)
            if not page.is_closed():
                record.update(page.evaluate("""()=>({
                    horizontal_overflow:document.documentElement.scrollWidth>innerWidth,
                    hidden_focus:!!document.activeElement?.closest('[hidden]'),
                    visual_width:innerWidth, viewport_height:innerHeight
                })"""))
            result["tasks"].append(record)

        def landing():
            page.goto(root_url+scope)
            expect(page.locator("#q")).to_be_visible()
            page.wait_for_function("!!navigator.serviceWorker.controller", timeout=60000)
            ctx.set_offline(True)

        def search():
            tap("#q")
            fill("#q", "forget")
            tap("#go")
            expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
            expect(page.locator("#results .rhyme-row").first).to_be_visible()

        def shortlist():
            tap(page.get_by_role("button", name="30 common rhymes"))
            expect(page.locator("#results .rhyme-row")).to_have_count(30)

        def save():
            word = page.locator('#results .w[data-w="regret"]')
            tap(word)
            expect(word).to_have_attribute("aria-expanded", "true")
            star = word.locator("xpath=ancestor::*[contains(@class,'rhyme-row')]").locator(".star")
            tap(star)
            expect(star).to_have_attribute("aria-pressed", "true")

        def bank():
            if not page.locator("#bankBox").evaluate("el=>el.open"):
                tap("#bankBox summary")
            tap(page.locator("#bankList").get_by_role("button", name="Find rhymes for regret", exact=True))
            expect(page.locator("#status strong")).to_have_text("regret", timeout=30000)
            expect(page.locator("body")).to_have_attribute("data-tab", "rhymes")

        def draft():
            tap("#t-pad")
            pad = page.locator("#pad")
            expect(pad).to_be_visible()
            rect = pad.bounding_box()
            result["editor_initial_visible_px"] = round(max(0, min(780, rect["y"]+rect["height"])-max(0,rect["y"])),2)
            tap("#pad")
            fill("#pad", DRAFT)
            expect(page.locator("#padSaved")).to_have_text("Saved")
            expect(page.locator("#padLines .endw").last).to_have_text("light")
            tap("#t-rhymes")
            tap("#t-pad")
            expect(pad).to_have_value(DRAFT)

        def line():
            tap("#t-line")
            tap("#prevLine")
            fill("#prevLine", "I seek the light")
            tap("#curLine")
            fill("#curLine", "I still")
            tap("#lineGo")
            expect(page.locator("#lineStatus")).to_contain_text("needs", timeout=30000)
            expect(page.locator("#prevLine")).to_have_value("I seek the light")
            expect(page.locator("#curLine")).to_have_value("I still")

        def filters():
            nonlocal selects
            tap("#t-rhymes")
            if not page.locator("#filters").evaluate("el=>el.open"):
                tap("#filters summary")
            tap("#syl")
            page.select_option("#syl","2")
            selects += 1
            expect(page.locator("#syl")).to_have_value("2")
            expect(page.locator("#status strong")).to_have_text("regret", timeout=30000)
            page.wait_for_function("""()=>{const rows=[...document.querySelectorAll("#results .rhyme-row .w > small:last-child")];return rows.length>0&&rows.every(el=>el.textContent.trim()==="2 syll.")}""")
            page.select_option("#syl","")
            selects += 1
            expect(page.locator("#syl")).to_have_value("")
            page.wait_for_function("""()=>[...document.querySelectorAll("#results .rhyme-row .w > small:last-child")].some(el=>el.textContent.trim()!=="2 syll.")""")

        def recover():
            page.reload()
            expect(page.locator("#q")).to_be_visible()
            tap("#t-pad")
            expect(page.locator("#pad")).to_have_value(DRAFT)
            tap("#t-rhymes")
            if not page.locator("#bankBox").evaluate("el=>el.open"):
                tap("#bankBox summary")
            expect(page.locator("#bankList").get_by_role("button", name="Find rhymes for regret", exact=True)).to_be_visible()

        for title, action in [("install and offline", landing), ("find rhymes", search),
                              ("common shortlist", shortlist), ("expand and save", save),
                              ("direct bank lookup", bank), ("draft and switch", draft),
                              ("line helper", line), ("filter change and reset", filters),
                              ("offline reload recovery", recover)]:
            task(title, action)
    result["all_ok"] = all(t["ok"] and not t["horizontal_overflow"] and not t["hidden_focus"]
                           for t in result["tasks"]) and not result["errors"]
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--site", type=Path, default=ROOT/"site")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--widths", type=int, nargs="+", default=[320,360,412])
    args = p.parse_args()
    with ThreadingHTTPServer(("127.0.0.1",0), partial(QuietHandler, directory=str(args.site))) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
        rows = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for i in range(1,args.repeats+1):
                for scope in ("", "phone/"):
                    for width in args.widths:
                        row=exercise(browser,url,scope,width,i)
                        rows.append(row)
                        print(scope or "primary",width,i,row["all_ok"],flush=True)
                        for task in row["tasks"]:
                            if not task["ok"]:
                                print(task["task"],task["error"][:300],flush=True)
            browser.close()
        summary = {"cases":len(rows),"tasks":sum(len(r["tasks"]) for r in rows),
                   "completed":sum(t["ok"] for r in rows for t in r["tasks"]),
                   "all_ok":sum(r["all_ok"] for r in rows),
                   "undersized_touches":[{"scope":r["scope"],"width":r["width"],**x} for r in rows
                                         for x in r["target_observations"] if min(x["width"],x["height"])<44],
                   "task_median_ms":{n:round(statistics.median(t["ms"] for r in rows for t in r["tasks"] if t["task"]==n and t["ok"]),2)
                                     for n in {t["task"] for r in rows for t in r["tasks"] if t["ok"]}}}
        args.output.write_text(json.dumps({"method":{"cpu":4,"touch":True,"height":780,
                          "native_keyboard":False,"physical_handset":False,"offline_after_install":True},
                          "summary":summary,"cases":rows},indent=2)+"\n")
        server.shutdown()
        print(json.dumps(summary,indent=2))


if __name__ == "__main__":
    main()
