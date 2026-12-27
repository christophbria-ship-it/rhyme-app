"""Current cold mobile-proxy weakness review; no claim about physical hardware."""
import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import platform
import threading

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


def run(site, repeats):
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *_):
            pass

    rows = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for trial in range(1, repeats + 1):
                for scope in ("", "phone/"):
                    with browser.new_context(viewport={"width":360,"height":800}, has_touch=True,
                                             is_mobile=True, device_scale_factor=2) as context:
                        page = context.new_page()
                        client = context.new_cdp_session(page)
                        client.send("Emulation.setCPUThrottlingRate", {"rate":4})
                        errors = []
                        page.on("pageerror", lambda error:errors.append(str(error)))
                        record = {"trial":trial,"format":scope or "static","page_errors":errors}
                        try:
                            page.goto(f"http://127.0.0.1:{server.server_port}/{scope}", wait_until="commit")
                            page.locator("#q").fill("forget", timeout=120000)
                            expect(page.locator("#q")).to_have_value("forget")
                            record["input_ms"] = round(page.evaluate("performance.now()"),2)
                            page.locator("#go").click(timeout=60000)
                            expect(page.locator("#status strong")).to_have_text("forget", timeout=120000)
                            metric = page.evaluate("""async ()=>{
                                await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
                                return {frame_ms:performance.now(),rows:document.querySelectorAll('#results .w').length,
                                        viewport:innerWidth,scroll_width:document.documentElement.scrollWidth};
                            }""")
                            record.update({"outcome":"done","result_frame_ms":round(metric["frame_ms"],2),
                                           "rows":metric["rows"],"viewport":metric["viewport"],
                                           "scroll_width":metric["scroll_width"]})
                        except Exception as error:
                            record.update({"outcome":"error","error":type(error).__name__+": "+str(error)[:2000]})
                        rows.append(record)
                        print(f"cold trial {trial} {scope or 'static'} completed", file=__import__("sys").stderr,flush=True)
            version = browser.version
            browser.close()
    finally:
        server.shutdown()
    return {"browser":version,"platform":platform.system(),"architecture":platform.machine(),
            "protocol":"Fresh Chromium 360 CSS px, 4x host CPU emulation, loopback server with no network throttle; elapsed navigation-to-verified input and first result two-frame paint opportunity, not physical A16 measurements.",
            "rows":rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=ROOT/"site")
    parser.add_argument("--repeats", type=int, choices=(1,2,3), default=3)
    args = parser.parse_args()
    print(json.dumps(run(args.site.resolve(),args.repeats),indent=2))
