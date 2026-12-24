"""Install both PWAs using a real full Chromium in a disposable local profile."""
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from threading import Thread
import os
import subprocess
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]

class QuietServer(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass


def audit():
    with TemporaryDirectory(prefix="pwa-acceptance-") as temp:
        work=Path(temp)
        (work/"rhyme-app").symlink_to(ROOT/"site",target_is_directory=True)
        http=ThreadingHTTPServer(("127.0.0.1",0),partial(QuietServer,directory=temp))
        Thread(target=http.serve_forever,daemon=True).start()
        env={**os.environ,"HOME":str(work),"XDG_DATA_HOME":str(work/"data"),
             "XDG_CONFIG_HOME":str(work/"config"),"XDG_CACHE_HOME":str(work/"cache")}
        for name in ("data","config","cache"):
            (work/name).mkdir()
        try:
            with sync_playwright() as p:
                executable=Path(p.chromium.executable_path)
            if not executable.is_file():
                raise RuntimeError("Full Chromium required; headless shell is insufficient")
            subprocess.run(["node",str(ROOT/"tools/pwa_installability_cdp.mjs"),
                str(executable),str(work/"profile"),
                f"http://127.0.0.1:{http.server_port}/rhyme-app/"],env=env,check=True,timeout=210)
        finally:
            http.shutdown()


if __name__=="__main__":
    audit()
