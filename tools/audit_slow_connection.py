"""Exercise real Chromium transfer throttling (not accelerated timeout mocks).

Usage: python tools/audit_slow_connection.py SITE REPORT.json [--raw] [--baseline] [--pwa]
Each format uses a fresh browser process and a real HTTP server. CDP limits
aggregate page throughput to 64 KiB/s, with 250 ms added latency; service
workers are disabled by default to isolate the page's network transfer and
SRI checks. With --pwa the server additionally paces the aggregate body bytes,
including service-worker requests that CDP may not throttle.
"""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread, Lock
from urllib.parse import unquote, urlsplit
import argparse
import gzip
import json
import mimetypes
import socket
import time
from playwright.sync_api import sync_playwright, expect

p = argparse.ArgumentParser()
p.add_argument("site", type=Path)
p.add_argument("report", type=Path)
p.add_argument("--raw", action="store_true")
p.add_argument("--baseline", action="store_true")
p.add_argument("--pwa", action="store_true")
args = p.parse_args()
root = args.site.resolve()


@lru_cache(maxsize=200)
def asset(path):
    raw = path.read_bytes()
    return raw if args.raw else gzip.compress(raw, mtime=0)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        if self.server.outage:
            self.server.denied += 1
            self.close_connection = True
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            return
        name = unquote(urlsplit(self.path).path).lstrip("/")
        if not name or name.endswith("/"):
            name += "index.html"
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            self.send_error(404)
            return
        data = asset(path)
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if not args.raw:
            self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        try:
            if args.pwa:
                # A single shared physical-link budget across page and worker.
                for offset in range(0, len(data), 8192):
                    chunk = data[offset:offset+8192]
                    with self.server.transfer_lock:
                        time.sleep(len(chunk) / 65536)
                        self.wfile.write(chunk)
            else:
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass


def trial(scope):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.transfer_lock = Lock()
    server.outage = False
    server.denied = 0
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            ctx = browser.new_context(service_workers="allow" if args.pwa else "block", viewport={"width": 360, "height": 780}, has_touch=True)
            page = ctx.new_page()
            session = ctx.new_cdp_session(page)
            session.send("Network.enable")
            requests = {}
            completed = {}
            failed = []
            session.on("Network.requestWillBeSent", lambda e: requests.update({e["requestId"]: e["request"]["url"]}))
            session.on("Network.loadingFinished", lambda e: completed.update({e["requestId"]: e["encodedDataLength"]}))
            session.on("Network.loadingFailed", lambda e: failed.append({"url": requests.get(e["requestId"]), "error": e["errorText"]}))
            profile = {"offline": False, "latency": 250, "downloadThroughput": 65536,
                       "uploadThroughput": 32768, "connectionType": "cellular3g"}
            session.send("Network.emulateNetworkConditions", profile)
            started = t = time.monotonic()
            page.goto(f"http://127.0.0.1:{server.server_port}/{scope}?w=forget",
                      wait_until="domcontentloaded", timeout=60000)
            hint = page.evaluate("({type:navigator.connection.effectiveType,downlink:navigator.connection.downlink,rtt:navigator.connection.rtt})")
            page.wait_for_function("""document.querySelector('#status strong')?.textContent==='forget'
              || Array.from(document.querySelectorAll('button')).some(b=>b.textContent==='Retry search')""",
                                   timeout=310000)
            elapsed = round(time.monotonic() - t, 2)
            status = page.locator("#status").inner_text()
            record = {"scope": scope or "primary", "browser": browser.version, "profile": profile,
                      "hint": hint, "cold_seconds": elapsed, "status": status,
                      "wire_bytes": sum(completed.values()), "failed_at_cold": failed[:]}
            print(scope, elapsed, status, flush=True)
            if args.baseline:
                assert "Dictionary unavailable" in status, record
            else:
                expect(page.locator('#results [data-w="regret"]').first).to_be_visible()
                assert elapsed > 30, "Test must exceed original core deadline"
                assert not failed, failed
                assert "unavailable" not in status.lower(), status
                assert page.evaluate("""async () => (await SoundSearch.run('forget', {kind:'Phrases'}))
                    .rows.some(row => row.word === 'never met')""")
                assert page.evaluate("Object.keys(soundData().W.themes).length > 0")
                record["phrase_and_theme_data_available"] = True
                # Optional associations must also survive a progressing slow transfer.
                record["related_start_worker_installing"] = page.evaluate("!!window.SW_REG?.installing")
                t = time.monotonic()
                page.select_option("#mode", "Related words only")
                page.wait_for_function("""document.querySelector('#results h2')?.textContent==='Related words'
                  || document.querySelector('#status').textContent.includes('Related data unavailable')""", timeout=310000)
                assert "unavailable" not in page.locator("#status").inner_text().lower(), {
                    "scope": scope, "status": page.locator("#status").inner_text(),
                    "failed": failed, "installing": record["related_start_worker_installing"]}
                expect(page.locator("#results .w").first).to_be_visible()
                record["related_seconds"] = round(time.monotonic()-t, 2)
                record["related_wire_bytes"] = sum(completed.values()) - record["wire_bytes"]
                # A dropped mobile link must not prevent local rhyme searches.
                # Restore the same bandwidth rather than replacing it with fast Wi-Fi.
                session.send("Network.emulateNetworkConditions", {**profile, "offline": True})
                page.select_option("#mode", "Rhymes only")
                page.fill("#q", "night")
                page.press("#q", "Enter")
                expect(page.locator('#results [data-w="light"]').first).to_be_visible(timeout=30000)
                session.send("Network.emulateNetworkConditions", profile)
                page.fill("#q", "forget")
                page.press("#q", "Enter")
                expect(page.locator('#results [data-w="regret"]').first).to_be_visible(timeout=30000)
                record["offline_local_search_and_reconnect"] = True
                if args.pwa:
                    page.wait_for_function("!!navigator.serviceWorker.controller", timeout=310000)
                    record["pwa_ready_seconds"] = round(time.monotonic()-started, 2)
                    # CDP page emulation can disagree with service-worker
                    # connectivity after a reload. Deny actual network service
                    # at the origin instead, and prove an uncached request fails.
                    server.outage = True
                    page.reload(wait_until="domcontentloaded")
                    expect(page.locator('#results [data-w="regret"]').first).to_be_visible(timeout=30000)
                    assert page.evaluate("""async () => {
                      try { await fetch("offline-files.json?outage="+Date.now(),{cache:"no-store"}); return false }
                      catch { return true }
                    }""")
                    assert server.denied > 0
                    assert page.evaluate("caches.match('data/definitions/z.json').then(r=>!r)")
                    record["pwa_offline_reload"] = True
                # An optional dataset requested during an outage must fail
                # explicitly and then recover without a reload.
                if not args.pwa:
                    session.send("Network.emulateNetworkConditions", {**profile, "offline": True})
                optional = """async () => {
                  try {
                    const rows = await soundData().optionalData("data/definitions/z.json","json","Definition");
                    return {ok:true,count:Object.keys(rows).length};
                  } catch (error) { return {ok:false,message:error.message}; }
                }"""
                initial = page.evaluate(optional)
                assert not initial["ok"] and "unavailable" in initial["message"], initial
                if args.pwa:
                    record["outage_refused_requests"] = server.denied
                    server.outage = False
                session.send("Network.emulateNetworkConditions", profile)
                t = time.monotonic()
                recovered = page.evaluate(optional)
                assert recovered["ok"] and recovered["count"] > 0, recovered
                record["optional_retry_seconds"] = round(time.monotonic()-t,2)
                record["optional_retry_entries"] = recovered["count"]
                record["failed_after_reconnect"] = failed
            ctx.close()
            browser.close()
            return record
    finally:
        server.shutdown()


with ThreadPoolExecutor(max_workers=2) as pool:
    rows = list(pool.map(trial, ("", "phone/")))
args.report.write_text(json.dumps({"gzip": not args.raw, "baseline": args.baseline, "pwa_server_paced": args.pwa, "results": rows}, indent=2))
