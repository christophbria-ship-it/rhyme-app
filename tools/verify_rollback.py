"""Rehearse an actual static build rollback without a deployed target."""
import hashlib
import json
import re
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def build_version(directory):
    worker = (directory / "sw.js").read_text()
    return re.search(r'^const VERSION = "([^"]+)";', worker, re.MULTILINE).group(1)


def expect_activation(page, active, replaced=None):
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        version = page.evaluate("""async ([active, replaced]) => {
            const names = await caches.keys();
            if (!names.includes('rhymer-' + active) ||
                (replaced && names.includes('rhymer-' + replaced))) return null;
            const worker = navigator.serviceWorker.controller;
            if (!worker) return null;
            return new Promise(resolve => {
                const handler = event => { clearTimeout(timer); resolve(event.data?.version); };
                const timer = setTimeout(() => {
                    navigator.serviceWorker.removeEventListener('message', handler);
                    resolve(null);
                }, 1000);
                navigator.serviceWorker.addEventListener('message', handler, {once: true});
                worker.postMessage('version');
            });
        }""", [active, replaced])
        if version == active:
            return
        time.sleep(0.2)
    raise AssertionError(f"Worker {active} did not replace {replaced}")


def expect_loader(page, directory, *, version=None):
    expected = hashlib.sha256((directory / "api-shim.js").read_bytes()).hexdigest()
    actual = page.evaluate("""async version => {
        const cache = version ? await caches.open('rhymer-' + version) : null;
        const response = cache ? await cache.match(new URL('/api-shim.js', location.href).href)
                               : await fetch('/api-shim.js');
        if (!response?.ok) throw new Error('Missing loader. Cached keys: ' +
            JSON.stringify((await cache?.keys())?.slice(0, 20).map(request => request.url)));
        const hash = await crypto.subtle.digest('SHA-256', await response.arrayBuffer());
        return Array.from(new Uint8Array(hash), value => value.toString(16).padStart(2, '0')).join('');
    }""", version)
    assert actual == expected, (actual, expected, version)


def expect_pack(page, version):
    missing = page.evaluate("""async version => {
        const cache = await caches.open('rhymer-' + version);
        const files = await (await cache.match('offline-files.json')).json();
        const saved = new Set((await cache.keys()).map(request => request.url));
        return files.filter(([path]) => !saved.has(new URL(path, document.baseURI).href));
    }""", version)
    assert not missing, missing


def expect_draft(page, text, previous):
    page.locator("#t-pad").tap()
    expect(page.locator("#pad")).to_have_value(text)
    page.locator("#versions summary").tap()
    expect(page.locator("#versions > div")).to_contain_text(previous)


def main(prior, current):
    versions = tuple(map(build_version, (prior, current)))
    assert versions[0] != versions[1]
    active_dir = prior

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(active_dir), **kwargs)

        def log_message(self, *args):
            pass

        def do_GET(self):
            # Two local builds can have identical file mtimes to the second.
            # Always return the currently switched version from this test server.
            if "If-Modified-Since" in self.headers:
                del self.headers["If-Modified-Since"]
            super().do_GET()

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server, sync_playwright() as playwright:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        address = f"http://127.0.0.1:{server.server_port}/"
        try:
            for width in (320, 360, 412):
                active_dir = prior
                with playwright.chromium.launch() as browser:
                    context = browser.new_context(viewport={"width": width, "height": 800}, has_touch=True)
                    page = context.new_page()
                    page.goto(address + "?w=forget")
                    expect_activation(page, versions[0])
                    expect_loader(page, prior)
                    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
                    page.locator("#devicePanel summary").tap()
                    page.locator("#pack").tap()
                    expect(page.locator("#packState")).to_contain_text("Saved for offline", timeout=60000)
                    expect_pack(page, versions[0])
                    page.locator("#t-pad").tap()
                    original = "I close my eyes at night"
                    page.locator("#pad").fill(original)
                    page.locator("#versions summary").tap()
                    page.locator("#snapshot").tap()
                    expect(page.locator("#versions p[role=status]")).to_have_text("Version saved.")

                    active_dir = current
                    page.evaluate("navigator.serviceWorker.getRegistration().then(registration => registration.update())")
                    expect_activation(page, versions[1], versions[0])
                    expect_loader(page, current, version=versions[1])
                    expect_pack(page, versions[1])
                    page.goto(address + "?w=forget")
                    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
                    expect_loader(page, current)
                    expect_draft(page, original, original)
                    updated = "I carry sparks into the night"
                    page.locator("#pad").fill(updated)
                    page.locator("#snapshot").tap()
                    expect(page.locator("#versions p[role=status]")).to_have_text("Version saved.")

                    active_dir = prior
                    page.evaluate("navigator.serviceWorker.getRegistration().then(registration => registration.update())")
                    expect_activation(page, versions[0], versions[1])
                    expect_loader(page, prior, version=versions[0])
                    expect_pack(page, versions[0])
                    context.set_offline(True)
                    page.goto(address + "?w=forget")
                    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
                    expect_loader(page, prior)
                    page.locator('[data-w="regret"]').tap()
                    expect(page.locator(".senses")).to_contain_text("WordNet")
                    expect_draft(page, updated, original)
                    expect(page.locator("#versions > div")).to_contain_text(updated)
                    print(json.dumps({"width": width, "versions": [*versions, versions[0]],
                                      "offline_pack": True, "offline_rhyme_and_definition": True,
                                      "draft_and_two_saved_versions": True}), flush=True)
        finally:
            server.shutdown()


if __name__ == "__main__":
    main(*(Path(value).resolve() for value in sys.argv[1:]))
