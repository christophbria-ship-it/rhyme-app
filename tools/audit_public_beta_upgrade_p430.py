"""Same-origin/path upgrade of the actual prior public build, preserving user data.

The older root lacks manual snapshots. The older definition shard may differ
from the candidate; verify the new bytes are downloaded and then cached rather
than demanding retention of stale bytes. Test both separate storage scopes.
"""
import argparse, hashlib, json, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from audit_preview_upgrade import DRAFT, WORKER_VERSION, CACHE_HASH, version


def trial(browser,old,new,scope):
    class Handler(SimpleHTTPRequestHandler):
        active=old
        def __init__(self,*a,**kw):super().__init__(*a,directory=str(type(self).active),**kw)
        def do_GET(self):
            if not self.path.startswith('/rhyme-app/'):
                self.send_error(404);return
            self.path=self.path[len('/rhyme-app'):]
            for h in ('If-Modified-Since','If-None-Match'):
                if h in self.headers:del self.headers[h]
            super().do_GET()
        def end_headers(self):self.send_header('Cache-Control','no-store');super().end_headers()
        def log_message(self,*args):pass
    result={'scope':scope or 'root','old_version':version(old/scope),'new_version':version(new/scope),'steps':[],'page_errors':[]}
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        base=f'http://127.0.0.1:{server.server_port}/rhyme-app/{scope}'
        with browser.new_context(viewport={'width':411,'height':805},has_touch=True) as context:
            p=context.new_page();p.on('pageerror',lambda e:result['page_errors'].append(str(e)))
            p.add_init_script("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async text=>{window.copiedText=text}}})")
            def check(name,fn):
                print(scope or 'root',name,flush=True)
                try:fn();result['steps'].append({'step':name,'ok':True});print('PASS',flush=True)
                except Exception as e:result['steps'].append({'step':name,'ok':False,'error':str(e)});print('FAIL',str(e),flush=True);raise
            def seed():
                p.goto(base+'?w=forget');expect(p.locator('#status strong')).to_have_text('forget',timeout=30000)
                p.wait_for_function('!!navigator.serviceWorker.controller',timeout=60000);p.evaluate(WORKER_VERSION,result['old_version'])
                word=p.locator('#results .w[data-w="regret"]');word.tap();expect(word.locator('..').get_by_role('link',name='WordNet 3.0 · Princeton University')).to_be_visible(timeout=30000)
                p.locator('#results .star[data-save="regret"]').tap();expect(p.locator('#bankCount')).to_have_text('1')
                p.wait_for_function('async path=>!!await caches.match(path)',arg=base+'data/definitions/r.json')
                result['definition_before']=p.evaluate(CACHE_HASH,base+'data/definitions/r.json')
                assert result['definition_before']==hashlib.sha256((old/scope/'data/definitions/r.json').read_bytes()).hexdigest()
                p.locator('#t-pad').tap();p.locator('#pad').fill(DRAFT);expect(p.locator('#padSaved')).to_have_text('Saved')
                result['old_snapshot_supported']=bool(p.locator('#versions summary').count())
                if result['old_snapshot_supported']:
                    p.locator('#versions summary').tap();p.locator('#snapshot').tap();expect(p.locator('#versions [role=status]')).to_have_text('Version saved.')
            def validate_draft_bank():
                p.locator('#t-pad').tap();expect(p.locator('#pad')).to_have_value(DRAFT);p.locator('#padSuno').tap();expect(p.locator('#padSaved')).to_have_text('Suno copy');assert p.evaluate('window.copiedText')==DRAFT;expect(p.locator('#padBankCount')).to_have_text('1')
            def offline_old():
                context.set_offline(True);p.reload();validate_draft_bank();p.locator('#t-rhymes').tap();expect(p.locator('#status strong')).to_have_text('forget',timeout=30000)
            def activate():
                context.set_offline(False);Handler.active=new
                p.evaluate('navigator.serviceWorker.getRegistration().then(r=>r.update())');p.evaluate(WORKER_VERSION,result['new_version'])
                p.wait_for_function("navigator.serviceWorker.controller?.state==='activated'",timeout=60000)
                old_cache=('phone-rhymer-' if scope else 'rhymer-')+result['old_version']
                p.wait_for_function('async n=>!(await caches.keys()).includes(n)',arg=old_cache,timeout=60000)
                p.reload();expect(p.locator('.hero .sub')).to_contain_text('Public beta');validate_draft_bank()
                if result['old_snapshot_supported']:
                    if not p.locator('#versions').evaluate('el=>el.open'):p.locator('#versions summary').tap()
                    expect(p.locator('#versions details summary').first).to_contain_text('Saved')
                # Different dictionary definitions must be re-fetched, not silently carried forward.
                result['expected_definition']=hashlib.sha256((new/scope/'data/definitions/r.json').read_bytes()).hexdigest()
                p.locator('#t-rhymes').tap();expect(p.locator('#status strong')).to_have_text('forget',timeout=30000)
                word=p.locator('#results .w[data-w="regret"]')
                if word.get_attribute('aria-expanded')!='true':word.tap()
                expect(word.locator('..').get_by_role('link',name='WordNet 3.0 · Princeton University')).to_be_visible(timeout=30000)
                p.wait_for_function('async path=>!!await caches.match(path)',arg=base+'data/definitions/r.json')
                result['definition_after']=p.evaluate(CACHE_HASH,base+'data/definitions/r.json');assert result['definition_after']==result['expected_definition']
            def offline_new():
                context.set_offline(True);p.reload();validate_draft_bank();p.locator('#t-rhymes').tap();expect(p.locator('#status strong')).to_have_text('forget',timeout=30000)
                word=p.locator('#results .w[data-w="regret"]');expect(word).to_be_visible()
                if word.get_attribute('aria-expanded')!='true':word.tap()
                expect(word.locator('..').get_by_role('link',name='WordNet 3.0 · Princeton University')).to_be_visible(timeout=30000)
                expect(p.locator('#results .star[data-save="regret"]')).to_have_attribute('aria-pressed','true');assert not result['page_errors'],result['page_errors']
            try:
                check('seed actual prior public state',seed);check('old offline draft and copy',offline_old);check('activate beta, preserve draft and bank, refresh definition',activate);check('beta offline draft, bank, search, definition and copy',offline_new)
            except Exception:pass
        server.shutdown()
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('--old',type=Path,required=True);p.add_argument('--new',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    with sync_playwright() as pw:
        browser=pw.chromium.launch();results=[trial(browser,a.old.resolve(),a.new.resolve(),scope) for scope in ('','phone/')];browser.close()
    a.output.write_text(json.dumps(results,indent=2)+'\n');assert all(len(r['steps'])==4 and all(x['ok'] for x in r['steps']) for r in results)

if __name__=='__main__':main()
