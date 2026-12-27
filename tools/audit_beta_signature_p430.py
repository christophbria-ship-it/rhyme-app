"""Verify the beta label and licensed ink-like signature at phone widths and offline."""
import argparse, functools, hashlib, json, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright, expect


def main():
    p=argparse.ArgumentParser(); p.add_argument('--site',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--screenshot',type=Path);a=p.parse_args()
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *args): pass
    rows=[]
    with ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(a.site.resolve()))) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch()
        for scope in ('','phone/'):
            context=browser.new_context(viewport={'width':411,'height':805},has_touch=True)
            page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            base=f'http://127.0.0.1:{server.server_port}/{scope}'
            page.goto(base);page.wait_for_function('!!navigator.serviceWorker.controller',timeout=60000)
            expect(page.locator('.hero .sub')).to_contain_text('Public beta')
            credit=page.locator('.creator-credit');expect(credit).to_have_text('made by the Gooch')
            license_text=(a.site/scope/'fonts/GreatVibes-OFL.txt').read_text()
            assert 'SIL OPEN FONT LICENSE Version 1.1' in license_text
            font_digest=hashlib.sha256((a.site/scope/'fonts/gooch-signature.woff').read_bytes()).hexdigest()
            for offline in (False, True):
                if offline:context.set_offline(True);page.reload()
                assert page.evaluate('''async()=>{await document.fonts.load('32px GoochSignature','made by the Gooch');return [...document.fonts].some(f=>f.family==='GoochSignature'&&f.status==='loaded')}''')
                for width in (320,411,1366):
                    page.set_viewport_size({'width':width,'height':805})
                    for night in (False,True):
                        page.evaluate('night=>document.body.classList.toggle("night",night)',night)
                        credit.scroll_into_view_if_needed();result=credit.evaluate('''el=>{const s=getComputedStyle(el),r=el.getBoundingClientRect();return {color:s.color,bg:s.backgroundColor,font:s.fontFamily,width:r.width,height:r.height,inside:r.left>=0&&r.right<=innerWidth+1}}''')
                        assert result['color']=='rgb(0, 0, 0)' and result['bg']=='rgb(241, 229, 210)' and 'GoochSignature' in result['font'] and result['inside'],result
                        assert not errors,errors
                        rows.append({'scope':scope or 'root','offline':offline,'width':width,'dark':night,'font_sha256':font_digest,**result})
                        if a.screenshot and scope=='' and offline and width==411 and night:credit.screenshot(path=str(a.screenshot))
            context.close()
        browser.close();server.shutdown()
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print(f'{len(rows)} checks passed')

if __name__=='__main__':main()
