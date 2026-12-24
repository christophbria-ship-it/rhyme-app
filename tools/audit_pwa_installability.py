"""Install and launch both built web apps in a disposable full-Chromium profile.

Run with a real browser (e.g. xvfb-run -a python tools/audit_pwa_installability.py).
Headless shell manifest diagnostics alone are not evidence of an installation.
No user profile, production origin, real AI endpoint or external service is used.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from threading import Thread
import json
import os
import subprocess
import time
from playwright.sync_api import sync_playwright, expect
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parents[1]


class QuietServer(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def audit():
    with TemporaryDirectory(prefix="pwa-acceptance-") as temp:
        work = Path(temp)
        (work/"rhyme-app").symlink_to(ROOT/"site", target_is_directory=True)
        http = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietServer,directory=temp))
        Thread(target=http.serve_forever,daemon=True).start()
        base=f"http://127.0.0.1:{http.server_port}/rhyme-app/"
        profile=work/"profile"
        env={**os.environ,"HOME":str(work),"XDG_DATA_HOME":str(work/"data"),
             "XDG_CONFIG_HOME":str(work/"config"),"XDG_CACHE_HOME":str(work/"cache")}
        for name in ("data","config","cache"):
            (work/name).mkdir()
        log=work/"chrome.log"
        try:
            with sync_playwright() as p:
                executable=Path(p.chromium.executable_path)
                if not executable.is_file():
                    raise RuntimeError("Full Chromium required; headless shell is insufficient")
                with log.open("wb") as output:
                    proc=subprocess.Popen([str(executable),f"--user-data-dir={profile}",
                        "--remote-debugging-port=0","--enable-devtools-pwa-handler",
                        "--no-first-run","--no-default-browser-check",
                        "--no-sandbox","--disable-dev-shm-usage","--disable-background-networking",
                        "--disable-component-update","--disable-sync",
                        "--no-proxy-server",
                        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1",
                        "about:blank"],env=env,stdout=output,stderr=output)
                    try:
                        port_file=profile/"DevToolsActivePort"
                        for _ in range(100):
                            if port_file.is_file():break
                            if proc.poll() is not None:raise RuntimeError(f"Chromium exited: {proc.returncode}")
                            time.sleep(.15)
                        if not port_file.is_file():raise RuntimeError("No DevTools debugging port")
                        port=port_file.read_text().splitlines()[0]
                        browser=p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
                        browser_cdp=browser.new_browser_cdp_session()
                        context=browser.contexts[0]
                        observations=[]
                        for suffix in ("","phone/"):
                            url=base+suffix
                            page=context.new_page()
                            page.goto(url)
                            page.evaluate("window.RHYME_READY")
                            page.evaluate("navigator.serviceWorker.ready")
                            page.reload()
                            page.wait_for_function("!!navigator.serviceWorker.controller")
                            assert page.evaluate("isSecureContext")
                            cdp=context.new_cdp_session(page)
                            m=cdp.send("Page.getAppManifest")
                            assert not m["errors"],m["errors"]
                            manifest=m["manifest"]
                            identity=urljoin(url,"/words-that-kind-of-sound-similar-test" if suffix else "/")
                            assert manifest["id"]==identity
                            assert manifest["scope"]==manifest["startUrl"]==url
                            assert manifest["display"]=="kStandalone"
                            errors=cdp.send("Page.getInstallabilityErrors")["installabilityErrors"]
                            assert not errors,errors
                            # This is the actual browser installation operation,
                            # not a simulation or a test of manifest JSON only.
                            browser_cdp.send("PWA.install",{"manifestId":identity,"installUrlOrBundleUrl":url})
                            state=browser_cdp.send("PWA.getOsAppState",{"manifestId":identity})
                            with context.expect_page(timeout=30000) as launch:
                                target=browser_cdp.send("PWA.launch",{"manifestId":identity})
                            app=launch.value
                            app.wait_for_load_state("domcontentloaded")
                            app.evaluate("window.RHYME_READY")
                            assert app.url==url,(app.url,url)
                            assert app.evaluate("matchMedia('(display-mode: standalone)').matches"),"Not standalone"
                            # Verify the launched app can search while offline.
                            context.set_offline(True)
                            app.fill("#q","forget")
                            app.press("#q","Enter")
                            expect(app.locator("#status strong")).to_have_text("forget",timeout=30000)
                            expect(app.locator('#results [data-w="regret"]')).to_be_visible()
                            context.set_offline(False)
                            observations.append({"url":url,"manifest":manifest,"installability_errors":errors,
                                                 "os_state":state,"launch_target":target,
                                                 "standalone":True,"offline_search":True})
                            browser_cdp.send("PWA.uninstall",{"manifestId":identity})
                            page.close()
                        print(json.dumps({"browser":browser.version,"observations":observations},indent=2))
                        browser.close()
                        return observations
                    finally:
                        if proc.poll() is None:
                            proc.terminate()
                            try:proc.wait(timeout=10)
                            except subprocess.TimeoutExpired:
                                proc.kill();proc.wait()
        finally:
            http.shutdown()


if __name__=="__main__":
    audit()
