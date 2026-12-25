"""Manual public service smoke, excluded from automated/offline acceptance.

Use the environment's configured proxy and its existing trusted CA via a
temporary browser trust store when needed. Never disable TLS verification.
Only the fixed public example word "sesh" is requested after explicit click.
"""
from pathlib import Path
import os
import argparse
from urllib.parse import urlsplit, unquote
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from playwright.sync_api import sync_playwright, expect

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

parser=argparse.ArgumentParser(description="Opt-in live public lookup smoke; never sends lyrics or account data.")
parser.add_argument("--live",action="store_true",required=True,help="Explicitly initiate one public dictionary request.")
parser.add_argument("--phone",action="store_true")
args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(root/"site")))
Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/"
try:
    with sync_playwright() as p:
        configured=os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
        proxy=None
        if configured:
            u=urlsplit(configured)
            proxy={"server":f"{u.scheme}://{u.hostname}:{u.port}","bypass":"localhost,127.0.0.1"}
            if u.username:proxy["username"]=unquote(u.username)
            if u.password:proxy["password"]=unquote(u.password)
        browser=p.chromium.launch(proxy=proxy)
        page=browser.new_page(viewport={"width":320,"height":740},has_touch=True)
        observed=[]
        failed=[]
        page.on("requestfailed",lambda r:failed.append(r.failure) if "/api/rest_v1/page/definition/" in r.url else None)
        page.on("response",lambda r:observed.append((r.status,r.url)) if "/api/rest_v1/page/definition/" in r.url else None)
        page.goto(url+("phone/" if args.phone else "")+"?w=fresh")
        expect(page.locator("#status strong")).to_have_text("fresh",timeout=60000)
        row=page.locator('#results [data-w="sesh"]')
        row.tap()
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("time spent practicing")
        assert not observed
        box.get_by_role("button",name="Look up on Wiktionary").tap()
        try:
            expect(box).to_contain_text("Meaning of “sesh”",timeout=12000)
        except Exception:
            print("LIVE FAILURE",observed,failed)
            raise
        expect(box).to_contain_text("time spent practicing")
        expect(box.get_by_role("link",name="Wiktionary")).to_be_visible()
        assert observed and any(status==200 for status,_ in observed)
        print("LIVE PASS",observed,"existing reviewed meaning intact; public response rendered")
        browser.close()
finally:
    server.shutdown()
