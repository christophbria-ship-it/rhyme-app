"""Static (GitHub Pages) build: served under a sub-path, engine runs in-browser. Checks parity with the Python engine."""
import os, re, json, tempfile, threading, functools, pytest
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright, expect
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SHOTS = os.path.join(ROOT, "screenshots")
SIZES = {"mobile": (375, 812), "tablet": (768, 1024), "desktop": (1366, 900)}

@pytest.fixture(scope="module")
def site_url():
    from tools.static_test_build import require_static_build
    require_static_build(ROOT)
    tmp = tempfile.mkdtemp(); os.symlink(os.path.join(ROOT, "site"), os.path.join(tmp, "rhyme-app"))
    class Q(SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    s = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=tmp))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_address[1]}/rhyme-app/"; s.shutdown()

@pytest.fixture(scope="module")
def playwright_driver():
    with sync_playwright() as p:
        yield p

@pytest.fixture(scope="module")
def browser(playwright_driver):
    b = playwright_driver.chromium.launch()
    yield b
    b.close()

def test_parity_with_python_engine(browser, site_url, engine):
    pg = browser.new_page(); pg.goto(site_url); pg.evaluate("window.RHYME_READY")
    cases = ["cat", "orange", "silver", "month", "purple", "colonel", "phlegm", "love", "it", "glorbify", "nation", "day",
             "Computer", "dog", "rhythm", "x", "don't", "well-known", "fields", "feels"]
    for w in cases:
        js = pg.evaluate("async w => (await (await fetch('api/rhymes?limit=5000&word='+encodeURIComponent(w))).json())", w)
        py = engine.rhymes(w, limit=5000)
        for t in ("perfect", "near", "slant"):
            assert [x["word"] for x in js[t]] == [x["word"] for x in py[t]], (w, t)
            assert [x["score"] for x in js[t]] == [x["score"] for x in py[t]] and [x["matched_syllables"] for x in js[t]] == [x["matched_syllables"] for x in py[t]]
        assert js["guessed_from"] == py["guessed_from"]
    for w in ["forget", "tickets", "biscuits", "fields", "glorbify", "banjo", "orange", "rhythm", "depth", "world", "month", "purple", "time"]:
        js = pg.evaluate("async w => (await (await fetch('api/rhymes?limit=5000&verified_words=1&word='+encodeURIComponent(w))).json())", w)
        py = engine.rhymes(w, limit=5000, verified_words=True)
        for t in ("perfect", "near", "slant"):
            assert js[t] == py[t] and js[t+"_total"] == py[t+"_total"]
    for q in ["rhy", "ora", "zzzq"]:
        js = pg.evaluate("async q => (await (await fetch('api/suggest?q='+q)).json()).suggestions", q)
        assert js == engine.suggest(q)
    for bad in ["", "%3Cb%3E", "cat&sort=nope", "cat&pos=zz", "cat&syllables=a"]:
        st = pg.evaluate("async q => (await fetch('api/rhymes?word='+q)).status", bad); assert st == 400, bad
    pg.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_dictionary_phone_codebook_round_trips(browser, site_url, engine, scope):
    import hashlib

    # Hash a canonical inventory in each engine to check every reading in order
    # without sending hundreds of thousands of entries through Playwright.
    expected = hashlib.sha256()
    for word in engine.words:
        entry = engine.info[word]
        fields = [word, str(entry["syl"]), entry["conf"], ",".join(entry["pos"]), "|".join(entry["prons"])]
        expected.update(("\t".join(fields) + "\n").encode("utf-8"))

    page = browser.new_page(viewport={"width": 360, "height": 800})
    page.goto(site_url+scope)
    actual = page.evaluate("""async () => {
        await window.RHYME_READY;
        const { W } = soundData();
        const rows = W.words.map(word => {
            const { syl, conf, pos, prons } = W.info.get(word);
            return [word, syl, conf, pos.join(','), prons.map(p => p.join(' ')).join('|')].join('\\t');
        });
        const bytes = new TextEncoder().encode(rows.join('\\n') + '\\n');
        const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
        return Array.from(hash, value => value.toString(16).padStart(2, '0')).join('');
    }""")
    assert actual == expected.hexdigest()
    page.close()


def test_exact_rhymes_follow_spoken_readings_rather_than_spelling(browser, site_url):
    positives = [("colonel", "kernel"), ("bough", "cow"), ("rough", "tough"),
                 ("through", "blue"), ("height", "night"), ("sew", "go"),
                 ("debt", "bet"), ("knight", "night")]
    negatives = [("cough", "bough"), ("though", "through"), ("love", "move"),
                 ("height", "weight"), ("now", "know"), ("said", "paid")]
    chosen = [("wound", "W UW1 N D", "bound"), ("read", "R IY1 D", "red")]

    with browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + "?w=debt")
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        expect(page.locator("#status strong")).to_have_text("debt", timeout=30000)
        context.set_offline(True)
        results = page.evaluate("""async ({positives, negatives, chosen}) => {
            const exact = async (word, pron = "") => (await SoundSearch.run(word, {
                kind: "Words", range: 0, pron
            })).rows;
            const strength = (rows, word) => rows.find(row => row.word === word)?.strength ?? 0;
            const tested = [];
            for (const [pairs, expected] of [[positives, 100], [negatives, 0]])
                for (const [a, b] of pairs) {
                    tested.push([a, b, expected, strength(await exact(a), b)]);
                    tested.push([b, a, expected, strength(await exact(b), a)]);
                }
            const { W } = soundData();
            for (const [word, phones, other] of chosen) {
                const index = W.info.get(word).prons.findIndex(p => p.join(" ") === phones);
                if (index < 0) throw Error("No documented reading for " + word);
                tested.push([word, other, 0, strength(await exact(word, String(index)), other)]);
                tested.push([word, other, 100, strength(await exact(word), other)]);
            }
            return tested;
        }""", {"positives": positives, "negatives": negatives, "chosen": chosen})
        assert len(results) == 32
        assert all(expected == observed for _, _, expected, observed in results), results


@pytest.mark.parametrize("size", list(SIZES))
def test_static_ui(browser, site_url, size):
    w, h = SIZES[size]; ctx = browser.new_context(viewport={"width": w, "height": h}); pg = ctx.new_page()
    errs = []; pg.on("pageerror", lambda e: errs.append(e))
    held = []; pg.route("**/data/words-*.json", lambda r: held.append(r))
    pg.goto(site_url); pg.fill("#q", "orange"); pg.click("#go")
    expect(pg.locator("#status")).to_have_attribute("data-state", "loading")
    pg.screenshot(path=os.path.join(SHOTS, f"static-{size}-loading.png"), full_page=True)
    for r in held: r.continue_()
    pg.unroute("**/data/words-*.json")
    expect(pg.locator('#results .tier[data-tier="near"] [data-w="porridge"]')).to_be_visible(timeout=20000)
    expect(pg.locator('#results .tier[data-tier="perfect"] [data-w="gorringe"]')).to_be_visible()
    expect(pg.locator("#showSlant")).to_have_count(0)
    pg.fill("#q", "banjo"); pg.click("#go")
    expect(pg.locator('#results .tier[data-tier="near"] [data-w="tango"]')).to_be_visible()
    pg.fill("#q", "tickets"); pg.click("#go")
    expect(pg.locator('.tier[data-tier="near"] .w[data-w="biscuits"]')).to_be_visible()
    pg.screenshot(path=os.path.join(SHOTS, f"static-{size}-results.png"), full_page=True)
    pg.locator("#filters summary").click()
    pg.fill("#maxl", "2"); pg.locator("#maxl").dispatch_event("change"); expect(pg.locator("#empty")).to_be_visible()
    pg.fill("#maxl", ""); pg.fill("#q", ""); pg.click("#go"); expect(pg.locator(".err")).to_be_visible()
    assert pg.evaluate("document.documentElement.scrollWidth") <= w
    ctx.close(); assert not errs, errs

def test_static_data_failure_shows_error(browser, site_url):
    # A newly installed worker can satisfy a retry outside Playwright routing.
    # Force a persistent outage here. Worker recovery is tested separately.
    pg = browser.new_page(service_workers="block")
    pg.route("**/data/words-2.json", lambda r: r.abort())
    pg.goto(site_url); pg.fill("#q", "cat"); pg.click("#go")
    expect(pg.locator(".err")).to_be_visible()
    expect(pg.locator(".err")).to_contain_text("words-2.json")
    expect(pg.get_by_role("button", name="Retry search")).to_be_visible()
    pg.screenshot(path=os.path.join(SHOTS, "static-error-data.png"))
    pg.close()

# ---- PWA ----
def test_manifest_valid(browser, site_url):
    pg = browser.new_page(); pg.goto(site_url)
    href = pg.evaluate("document.querySelector('link[rel=manifest]').href")
    assert href == site_url + "manifest.webmanifest"
    m = pg.evaluate("async h => { const r = await fetch(h); return {ct: r.headers.get('content-type'), j: await r.json()} }", href)
    j = m["j"]
    assert j["name"] == "Words That Kind of Sound Similar . Com" and j["short_name"] and j["display"] == "standalone"
    assert j["background_color"].upper() == "#D8C6AB" and j["theme_color"].upper() == "#D8C6AB"
    assert j["start_url"] == "./" and j["scope"] == "./"
    sizes = {(i["sizes"], i["purpose"]) for i in j["icons"]}
    assert {("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")} <= sizes
    for i in j["icons"]:  # every icon loads, is a PNG of the declared size
        dim = pg.evaluate("""async src => { const r = await fetch(new URL(src, document.querySelector('link[rel=manifest]').href));
            const img = await createImageBitmap(await r.blob()); return [r.status, r.headers.get('content-type'), img.width, img.height] }""", i["src"])
        w, h = map(int, i["sizes"].split("x")); assert dim == [200, "image/png", w, h], (i, dim)
    apple = pg.evaluate("""async () => { const l = document.querySelector('link[rel=apple-touch-icon]'); const r = await fetch(l.href);
        const img = await createImageBitmap(await r.blob()); return [r.status, img.width] }""")
    assert apple == [200, 180]
    for name, val in [("apple-mobile-web-app-capable", "yes"), ("apple-mobile-web-app-title", "Words That Kind of Sound Similar . Com"), ("theme-color", "#D8C6AB")]:
        assert pg.evaluate(f"document.querySelector('meta[name=\"{name}\"]').content") == val
    pg.close()

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_full_brand_across_development_surfaces(browser, site_url, scope):
    brand = "Words That Kind of Sound Similar . Com"
    base = site_url + scope
    with browser.new_context(viewport={"width": 320, "height": 800}, has_touch=True) as context:
        page = context.new_page()
        page.goto(base + "?w=forget")
        page.wait_for_function("script => navigator.serviceWorker.controller?.scriptURL === script",
                               arg=base + "sw.js")
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        context.set_offline(True)
        expect(page).to_have_title(brand)
        expect(page.get_by_role("heading", level=1)).to_have_text(brand)
        for selector in ['meta[property="og:title"]', 'meta[name="application-name"]',
                         'meta[name="apple-mobile-web-app-title"]']:
            expect(page.locator(selector)).to_have_attribute("content", brand)
        manifest = page.evaluate("async () => (await fetch('manifest.webmanifest')).json()")
        assert manifest["name"] == brand + (" · Test" if scope else "")
        assert manifest["short_name"] == ("Sound Similar Test" if scope else "Sound Similar")
        assert manifest["id"] == ("/words-that-kind-of-sound-similar-test" if scope else "./")
        assert manifest["scope"] == manifest["start_url"] == "./"
        if scope:
            expect(page.locator(".testflag")).to_contain_text("Phone test")
        for tab in ("#t-line", "#t-pad", "#t-rhymes"):
            page.locator(tab).tap()
            expect(page.get_by_role("heading", level=1)).to_have_text(brand)
        page.get_by_role("link", name="Data sources and licenses").tap()
        expect(page).to_have_title("Data sources and licenses · " + brand)
        expect(page.get_by_role("main")).to_contain_text(brand)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.get_by_role("link", name="Back to rhymes").tap()
        expect(page).to_have_title(brand)


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("width,height", [(320, 800), (360, 800), (412, 800), (800, 360)])
def test_search_remains_reachable_in_long_results(browser, site_url, scope, width, height):
    with browser.new_context(viewport={"width": width, "height": height}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + scope + "?w=night")
        expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
        page.locator("#filters summary").click()
        page.locator("#large").check()
        page.locator("#filters summary").click()
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        context.set_offline(True)
        page.evaluate("scrollTo({top: 1600, behavior: 'instant'})")
        page.wait_for_function("scrollY >= 1000")
        query = page.get_by_role("combobox", name="Word", exact=True)
        submit = page.get_by_role("button", name="Find rhymes")
        for control in (query, submit):
            assert control.evaluate("""el => {
                const rect = el.getBoundingClientRect();
                const hit = document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2);
                return rect.top >= 0 && rect.bottom <= innerHeight && rect.height >= 48 &&
                    (hit === el || el.contains(hit));
            }"""), (scope, width, height, control)
        query.tap()
        query.fill("forget")
        submit.tap()
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        expect(query).to_have_value("forget")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_service_worker_offline(browser, site_url):
    ctx = browser.new_context(); pg = ctx.new_page(); pg.goto(site_url)
    scope = pg.evaluate("navigator.serviceWorker.ready.then(r => r.scope)"); assert scope == site_url
    pg.reload(); pg.wait_for_function("navigator.serviceWorker.controller !== null", timeout=15000)
    keys = pg.evaluate("caches.keys()"); assert len([k for k in keys if k.startswith("rhymer-") and k != "rhymer-fonts"]) == 1
    version = open(os.path.join(ROOT, "site", "sw.js")).read().split('const VERSION = "')[1].split('"')[0]
    assert "rhymer-" + version in keys and len(version) == 12
    cached = pg.evaluate("caches.open('rhymer-' + arguments[0]).then(c => c.keys()).then(ks => ks.map(r => r.url))".replace("arguments[0]", repr(version)))
    assert any(u.endswith("data/words-7.json") for u in cached) and any(u.endswith("icons/icon-512.png") for u in cached)
    ctx.set_offline(True)
    pg.goto(site_url + "?w=silver")
    expect(pg.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    expect(pg.locator('.w[data-w="quicksilver"]')).to_be_visible()
    ctx.close()

def test_service_worker_version_changes_with_content():
    import hashlib
    sw = open(os.path.join(ROOT, "site", "sw.js")).read()
    assert "__VERSION__" not in sw and "__ASSETS__" not in sw and '"./"' in sw and "words-0.json" in sw


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_source_notices_open_offline_as_documents(browser, site_url, scope):
    with browser.new_context(viewport={"width": 320, "height": 800}, has_touch=True) as context:
        page = context.new_page()
        base = site_url + scope
        page.goto(base + "?w=forget")
        page.wait_for_function("script => navigator.serviceWorker.controller?.scriptURL === script",
                               arg=base + "sw.js")
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        context.set_offline(True)
        page.get_by_role("link", name="Data sources and licenses").tap()
        expect(page).to_have_url(base + "data-sources.html")
        expect(page.get_by_role("heading", name="Data sources and licenses")).to_be_visible()
        expect(page.get_by_role("main")).to_contain_text("Luminoso Technologies, Inc.")
        expect(page.get_by_role("main")).to_contain_text("Individually reviewed vocabulary")
        expect(page.get_by_role("main")).to_contain_text("Historical source snapshots")
        expect(page.get_by_role("main")).to_contain_text("Marc Brysbaert")
        expect(page.get_by_role("main")).to_contain_text("share-alike terms")
        expect(page.get_by_role("main")).to_contain_text("revision IDs")
        expect(page.get_by_role("main")).to_contain_text("235,851 stored frequency rows")
        expect(page.get_by_role("main")).to_contain_text("wordfreq 3.1.1")
        expect(page.get_by_role("main")).to_contain_text("115,071 model estimates")
        expect(page.get_by_role("main")).to_contain_text("51,512 historical vocabulary entries")
        expect(page.get_by_role("main")).to_contain_text("30,003 phrase vector rows")
        expect(page.get_by_role("main")).to_contain_text("13,085 of 13,121 historical Wiktionary entries")
        expect(page.get_by_role("link",name="Current Wiktionary page and revision references (optional online index)")).to_have_attribute("href","https://github.com/christophbria-ship-it/rhyme-app/blob/development/songwriter-acceptance-20261214/docs/wiktionary-reference-p291.tsv")
        expect(page.get_by_role("main")).to_contain_text("does not make an estimate a verified dictionary reading")
        expect(page.get_by_role("link",name="g2p_en 2.1.0 release")).to_have_attribute("href","https://pypi.org/project/g2p-en/2.1.0/")
        expect(page.get_by_role("link", name="verified source revision")).to_have_attribute(
            "href","https://github.com/cmusphinx/cmudict/tree/74790861f652b15e4ac49015a90074ad62a27690")
        for name, filename, author in (
            ("Packaged CMUdict notice", "CMUdict-LICENSE.txt", "Carnegie Mellon University"),
            ("Packaged WordNet notice", "WordNet-LICENSE.txt", "Princeton University"),
            ("Packaged wordfreq notice", "WORDFREQ-NOTICE.txt", "Copyright 2022 Robyn Speer"),
            ("Packaged association notice", "ASSOCIATION-NOTICE.txt", "Luminoso Technologies, Inc."),
        ):
            page.get_by_role("link", name=name).tap()
            expect(page).to_have_url(base + "data/" + filename)
            expect(page.locator("body")).to_contain_text(author)
            page.go_back()
            expect(page.get_by_role("heading", name="Data sources and licenses")).to_be_visible()

        from pathlib import Path
        expected=(Path(ROOT)/"data/WORDFREQ-NOTICE.txt").read_text()
        assert page.evaluate("async ()=>(await fetch('data/WORDFREQ-NOTICE.txt')).text()")==expected
        expected=(Path(ROOT)/"data/ASSOCIATION-NOTICE.txt").read_text()
        assert page.evaluate("async ()=>(await fetch('data/ASSOCIATION-NOTICE.txt')).text()")==expected
        expect(page.get_by_role("link",name="Oxford Learner’s Dictionaries")).to_have_attribute("href","https://www.oxfordlearnersdictionaries.com/")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.get_by_role("link", name="Back to rhymes").tap()
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        if not scope:
            page.get_by_role("link", name="CMU Pronouncing Dictionary license").tap()
            expect(page).to_have_url(base + "data/CMUdict-LICENSE.txt")
            expect(page.locator("body")).to_contain_text("Carnegie Mellon University")

@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("night", [False, True])
def test_cream_palette_without_saturated_yellow_or_decorative_gradients(browser, site_url, scope, night):
    with browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + scope + "?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        page.evaluate("""() => {
            window.isBrightYellow = (r, g, b) => {
                const max = Math.max(r, g, b), min = Math.min(r, g, b), range = max - min;
                if (max < 200 || range / max < 0.65 || max === b) return false;
                const hue = max === r ? 60 * (g - b) / range : 60 * (2 + (b - r) / range);
                return hue >= 43 && hue <= 70;
            };
        }""")
        if night:
            page.locator("#filters summary").click()
            page.locator("#night").check()
        assert page.locator("body").evaluate("el => el.classList.contains('night')") is night
        for tab in ("#t-rhymes", "#t-line", "#t-pad"):
            page.locator(tab).tap()
            findings = page.evaluate(r"""() => {
                const outcomes = [];
                const properties = ['color', 'backgroundColor', 'borderTopColor', 'accentColor', 'fill', 'stroke'];
                for (const node of [document.body, ...document.body.querySelectorAll('*')]) {
                    if (!node.getClientRects().length) continue;
                    for (const pseudo of [null, '::before', '::after']) {
                        const style = getComputedStyle(node, pseudo);
                        if (pseudo && style.content === 'none') continue;
                        if (style.backgroundImage.includes('gradient(') &&
                            !(node.id === 'pad' && style.backgroundImage.startsWith('repeating-linear-gradient('))) {
                            outcomes.push([node.id || node.tagName, style.backgroundImage]);
                        }
                        for (const property of properties) {
                            const rgb = style[property].match(/^rgba?\((\d+), (\d+), (\d+)(?:, ([\d.]+))?\)$/);
                            if (rgb && (rgb[4] === undefined || +rgb[4] > 0.5) &&
                                window.isBrightYellow(...rgb.slice(1, 4).map(Number))) {
                                outcomes.push([node.id || node.tagName, property, style[property]]);
                            }
                        }
                    }
                }
                return outcomes;
            }""")
            assert not findings, (scope, night, tab, findings)
        icons = page.evaluate("""async () => {
            const manifest = await (await fetch('manifest.webmanifest')).json();
            const canvas = document.createElement('canvas');
            const context = canvas.getContext('2d', {willReadFrequently: true});
            const icons = [...new Set(manifest.icons.map(icon => icon.src))];
            for (const src of icons) {
                const image = new Image();
                image.src = src;
                await image.decode();
                canvas.width = image.width;
                canvas.height = image.height;
                context.drawImage(image, 0, 0);
                const {data} = context.getImageData(0, 0, image.width, image.height);
                for (let i = 0; i < data.length; i += 4) {
                    if (data[i + 3] > 127 && window.isBrightYellow(data[i], data[i + 1], data[i + 2])) {
                        throw new Error('Bright yellow in ' + src);
                    }
                }
            }
            return icons.length;
        }""")
        assert icons >= 2


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_service_worker_update_replaces_old_cache(browser, site_url, scope):
    path = os.path.join(ROOT, "site", scope, "sw.js"); orig = open(path).read()
    old = orig.split('const VERSION = "')[1].split('"')[0]
    ctx = browser.new_context(); pg = ctx.new_page(); pg.goto(site_url + scope)
    pg.evaluate("navigator.serviceWorker.ready"); pg.reload(); pg.wait_for_function("navigator.serviceWorker.controller !== null")
    # Use the actual pack, including an incomplete download and a same-size bad file.
    pg.click('#devicePanel summary')
    pg.click('#pack')
    expect(pg.locator('#packState')).to_contain_text('Saved for offline', timeout=60000)
    prefix = "phone-rhymer-" if scope else "rhymer-"
    pg.evaluate("""async ([old,prefix]) => {
        const cache = await caches.open(prefix+old)
        const bad = "data/definitions/z.json"
        const body = new Uint8Array(await (await cache.match(bad)).arrayBuffer())
        body[0] ^= 1
        await cache.put(bad, new Response(body))
        await cache.delete("data/definitions/x.json")
        const other = await caches.open(prefix+"abcdef123456")
        await other.put("/other/offline-files.json", new Response("[]"))
    }""", [old,prefix])
    try:
        open(path, "w").write(orig.replace(old, "test-update1"))
        pg.evaluate("navigator.serviceWorker.getRegistration().then(r => r.update())")
        pg.wait_for_function("caches.keys().then(k => window._k = k), (window._k||[]).includes('%stest-update1') && !(window._k||[]).includes('%s%s')" % (prefix,prefix,old), timeout=60000, polling=300)
        assert pg.evaluate("name=>caches.has(name)", prefix+"abcdef123456")
        missing = pg.evaluate("""async prefix => {
            const cache = await caches.open(prefix+"test-update1")
            const manifest = await (await cache.match("offline-files.json")).json()
            const saved = new Set((await cache.keys()).map(r => r.url))
            return manifest.map(([path]) => path).filter(path => !saved.has(new URL(path, document.baseURI).href))
        }""",prefix)
        assert sorted(missing) == ["data/definitions/x.json", "data/definitions/z.json"]
        ctx.set_offline(True)
        pg.goto(site_url + scope + "?w=forget")
        expect(pg.locator('#status')).to_have_attribute("data-state", "done", timeout=30000)
        pg.click('[data-w=regret]')
        expect(pg.locator('.senses')).to_contain_text('WordNet')
        pg.select_option('#mode','Related words only')
        expect(pg.locator('#results h2').first).to_have_text('Related words')
    finally:
        open(path, "w").write(orig); ctx.close()

def test_songwriting_parity(browser, site_url, engine):
    pg = browser.new_page(); pg.goto(site_url); pg.evaluate("window.RHYME_READY")
    texts = ["I walked along the lonely shore\nThe waves were crashing at my feet\nI couldn't take it anymore\nMy heart was skipping every beat",
             "my love\nthe sky above\nthe month\nonce\nmy love", "[Chorus]\nBright light cuts the night\nThe month comes once\nCat cat sleeps", "one two\nred shoe\n\nbig tree\nsee me", "glorbify the zzyzx!!\n\n\n", "", "Rock'n'roll — well-known don't"]
    for t in texts:
        js = pg.evaluate("async t => (await (await fetch('api/analyze', {method:'POST', body: JSON.stringify({text:t})})).json())", t)
        assert js == engine.analyze(t), t
    for prev, line, theme in [("The waves were crashing at my feet", "My heart was skipping", "love"), ("I walked along the lonely shore", "", None),
                              ("Silver moon and orange sky", "Watch the city lights go", "night")]:
        js = pg.evaluate("async a => (await (await fetch('api/line?' + new URLSearchParams(a))).json())",
                         {k: v for k, v in {"prev": prev, "line": line, "theme": theme or "", "limit": "40"}.items()})
        assert js == engine.line_help(prev, line, theme=theme, limit=40), prev
    js = pg.evaluate("async () => (await (await fetch('api/rhymes?word=night&theme=night&limit=5000')).json())")
    py = engine.rhymes("night", theme="night", limit=5000)
    for t in ("perfect", "near", "slant"): assert [(x["word"], x["themed"]) for x in js[t]] == [(x["word"], x["themed"]) for x in py[t]]
    assert js["themed_total"] == py["themed_total"]
    th = pg.evaluate("async () => (await (await fetch('api/themes')).json()).themes")
    assert [t["id"] for t in th] == list(engine.theme_labels) and all(t["size"] == len(engine.themes[t["id"]]) for t in th)
    for q, code in [("api/analyze", 400), ("api/line?prev=", 400), ("api/rhymes?word=cat&theme=zz", 400)]:
        assert pg.evaluate("async q => (await fetch(q)).status", q) == code
    tagged = "[Chorus]\nlet it go\n\n[Verse 1]\nthrough the snow"
    js = pg.evaluate("async t => (await (await fetch('api/analyze', {method:'POST', body: JSON.stringify({text:t, plan:'ABAB'})})).json())", tagged)
    assert js == engine.analyze(tagged, plan="ABAB")
    js = pg.evaluate("async () => (await (await fetch('api/rhymes?word=nation&min_match=2&limit=30')).json())")
    py = engine.rhymes("nation", min_match=2, limit=30)
    for t in ("perfect", "near", "slant"): assert [x["word"] for x in js[t]] == [x["word"] for x in py[t]]
    pg.close()

def test_static_songwriting_ui_offline(browser, site_url):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}); pg = ctx.new_page(); pg.goto(site_url)
    pg.evaluate("navigator.serviceWorker.ready"); pg.reload(); pg.wait_for_function("navigator.serviceWorker.controller !== null")
    pg.wait_for_timeout(1500); ctx.set_offline(True)
    pg.goto(site_url + "#pad"); pg.fill("#pad", "the cat\nthe hat"); expect(pg.locator("#scheme")).to_contain_text("AA", timeout=30000)
    pg.goto(site_url + "#line"); pg.click("#lineSample"); expect(pg.locator("#lineStatus")).to_contain_text("needs 3 more syllables", timeout=30000)
    ctx.close()


def test_related_and_rank_parity(browser, site_url, engine):
    pg = browser.new_page(); pg.goto(site_url); pg.evaluate("window.RHYME_READY")
    for w in ["snow", "night", "love", "heart", "orange", "glorbify", "rain", "city", "fire", "frozen", "money"]:
        js = pg.evaluate("async w => (await (await fetch('api/related?limit=1000&phrases=300&word=' + w)).json())", w)
        py = engine.related(w, limit=1000, phrases=300)
        assert js["associations"] == py["associations"], w
        assert [x["word"] for x in js["related"]] == [x["word"] for x in py["related"]], w
        assert [(x["tier"], x["group"], x["matched"]) for x in js["related"]] == [(x["tier"], x["group"], x["matched"]) for x in py["related"]]
        assert all(abs(a["score"] - b["score"]) < 1e-3 for a, b in zip(js["related"], py["related"]))
        assert [(p["text"], p["tier"], p["source"]) for p in js["phrases"]] == [(p["text"], p["tier"], p["source"]) for p in py["phrases"]], w
        assert js["groups"] == py["groups"] and js["phrase_total"] == py["phrase_total"]
    items = ["glow", "below zero", "let it go", "frozen", "cold", "banana", "white glow", "overflow", "snow", "go-getter", "moe", "sorrowslow", "o", "bestow", "sloe",
             "gonna be the glow", "gonna be the flow", "gonna be the throw", "let it flow", "let it show", "let it grow"]
    js = pg.evaluate("async a => (await (await fetch('api/verify', {method:'POST', body: JSON.stringify(a)})).json())", {"word": "snow", "items": items})
    assert js == engine.verify("snow", items)
    js = pg.evaluate("async () => (await (await fetch('api/rhymes?word=snow&theme=related&limit=5000')).json())")
    py = engine.rhymes("snow", theme="related", limit=5000)
    for t in ("perfect", "near", "slant"): assert [(x["word"], x["themed"]) for x in js[t]] == [(x["word"], x["themed"]) for x in py[t]]
    lines = ["The city sleeps in frozen light", "Feeling the winter in my bones", "walking through the falling snow", "Our footprints fading as we go", "",
             "under streetlights crawling slow", "as I wander through the night though", "I never let you go", "calling out to the rolling road",
             "stalling in the cold below", "the crawling cold and the stalling flow", "hello"]
    js = pg.evaluate("async a => (await (await fetch('api/rank_lines', {method:'POST', body: JSON.stringify(a)})).json())", {"line": "walking through the falling snow", "lines": lines})
    assert js == engine.rank_lines("walking through the falling snow", lines)
    assert pg.evaluate("async () => (await fetch('api/rank_lines', {method:'POST', body:'{}'})).status") == 400
    for line, cands, sense in [("my heart is beating like a drum", ["got my fingers snapping to the succumb", "the rhythm's calling me back home from", "till the feeling in my chest goes numb",
                                 "hours pass by like beating dough", "counting every second till the morning comes", "the crowd is cheering waiting for some"], [2, 4, 9, 1, 10, 6.5]),
                               ("walking through the falling snow", ["hours pass by like falling dough", "the stars are calling, crawling slow", "I miss you so though"], [2.5, 8, 3.5]),
                               ("I love the night", ["we dance till the morning light", "the city glows so bright", "hold me tight"], None)]:
        a = {"line": line, "lines": cands, **({"sense": sense} if sense else {})}
        js = pg.evaluate("async a => (await (await fetch('api/rank_lines', {method:'POST', body: JSON.stringify(a)})).json())", a)
        assert js == engine.rank_lines(line, cands, sense=sense), line
    assert pg.evaluate("async () => (await fetch('api/rank_lines', {method:'POST', body: JSON.stringify({line:'a b', lines:['x'], sense:[11]})})).status") == 400
    # association shards are lazy: only vocab + one shard fetched
    loaded = pg.evaluate("performance.getEntriesByType('resource').map(e => e.name).filter(n => n.includes('/assoc/'))")
    assert any(n.endswith("vocab.json") for n in loaded) and len([n for n in loaded if ".bin" in n]) <= 40
    pg.close()

def test_core_songwriting_tools_only_request_local_assets(browser, site_url):
    from urllib.parse import urlsplit

    origin = urlsplit(site_url).netloc
    external_requests = []
    local_paths = set()

    def allow_local(route):
        url = urlsplit(route.request.url)
        if url.netloc == origin:
            local_paths.add(url.path)
            route.continue_()
        else:
            external_requests.append(url.netloc)
            route.abort()

    with browser.new_context(viewport={"width": 360, "height": 800},
                             has_touch=True, service_workers="block") as context:
        context.route("**/*", allow_local)
        page = context.new_page()
        page.goto(site_url + "?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        expect(page.locator("#meaningMode")).not_to_be_checked()
        page.tap('[data-w="regret"]')
        expect(page.locator(".senses")).to_contain_text("WordNet")
        page.tap('#results .star[data-save="regret"]')
        expect(page.locator("#bankCount")).to_have_text("1")

        page.select_option("#mode", "Related words only")
        expect(page.locator("#results h2")).to_have_text("Related words")
        page.tap("#t-line")
        page.tap("#lineSample")
        expect(page.locator("#lineStatus")).to_contain_text("needs 3 more syllables")
        page.tap("#t-pad")
        page.fill("#pad", "Carry the light\nFollow the night")
        expect(page.locator("#scheme")).to_contain_text("AA")
        expect(page.locator("#padSaved")).to_have_text("Saved")

    assert not external_requests, external_requests
    assert any(path.endswith("/data/definitions/r.json") for path in local_paths)
    assert any("/data/assoc/" in path and path.endswith(".bin") for path in local_paths)
    assert any(path.endswith("/data/words-7.json") for path in local_paths)


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_submitted_lyrics_stay_out_of_network_navigation(browser, site_url, scope):
    from urllib.parse import parse_qs, urlsplit

    first = "we watched the fires glow"
    second = "these notes are mine alone"
    with browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True,
                             service_workers="block") as context:
        page = context.new_page()
        navigations = []
        page.on("request", lambda request: (
            navigations.append(request.url) if request.is_navigation_request() else None
        ))
        page.goto(site_url + scope + "?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        query = page.locator("#q")
        for lyrics in (first, second):
            query.fill(lyrics)
            query.press("Enter")
            expect(page.locator("#status strong")).to_have_text(lyrics, timeout=30000)
            assert not urlsplit(page.url).query
            assert list(page.evaluate("history.state")) == ["visit"]

        page.reload()
        expect(page.locator("#status strong")).to_have_text(second, timeout=30000)
        assert not urlsplit(navigations[-1]).query
        page.go_back()
        expect(page.locator("#status strong")).to_have_text(first, timeout=30000)
        page.go_back()
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        assert parse_qs(urlsplit(page.url).query) == {"w": ["forget"]}
        page.go_forward()
        expect(page.locator("#status strong")).to_have_text(first, timeout=30000)
        page.go_forward()
        expect(page.locator("#status strong")).to_have_text(second, timeout=30000)

        page.locator("#t-pad").click()
        page.go_back()
        expect(page.locator("#status strong")).to_have_text(second, timeout=30000)
        page.goto(site_url + scope + "?w=never+met")
        expect(page.locator("#status strong")).to_have_text("never met", timeout=30000)
        assert not urlsplit(page.url).query
        page.reload()
        expect(page.locator("#status strong")).to_have_text("never met", timeout=30000)
        assert not urlsplit(navigations[-1]).query


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_static_ai_mocked_worker(browser, site_url, scope):
    import json as J
    from urllib.parse import urlparse, parse_qs
    ctx = browser.new_context(viewport={"width": 390, "height": 844}); pg = ctx.new_page(); seen = []
    def h(route):
        if route.request.method == "OPTIONS":
            return route.fulfill(status=204, headers={"Access-Control-Allow-Origin":"*", "Access-Control-Allow-Methods":"POST", "Access-Control-Allow-Headers":"Content-Type"})
        assert route.request.method == "POST" and not urlparse(route.request.url).query
        body = J.loads(route.request.post_data)
        seen.append(body); route.fulfill(status=200, content_type="application/json",
            headers={"Access-Control-Allow-Origin": "*"}, body=J.dumps({"lines": ["Our footprints fading as we go", "The night is cold", "The city sleeps in frozen light"], "model": "m"}))
    pg.route("https://rhymer-ai.mock.invalid/**", h)
    pg.goto(site_url + scope + "#line"); pg.fill("#prevLine", "walking through the falling snow"); pg.click("#aiGo")
    expect(pg.locator("#aiLine")).to_have_attribute("data-state", "done", timeout=30000)
    assert not pg.evaluate("""Object.keys(localStorage).some(k => k.includes('walking through the falling snow'))""")
    assert [t.lower() for t in pg.locator("#aiLine .ail .tb:not(.tx)").all_inner_texts()] == ["perfect", "vowel"] and seen[0]["end_word"] == "snow"
    expect(pg.locator("#aiLine .aistatus")).to_contain_text("Showing 2 from 3 returned AI candidates · average ranking score")
    pg.unroute("https://rhymer-ai.mock.invalid/**"); pg.route("https://rhymer-ai.mock.invalid/**", lambda r: r.abort())
    pg.select_option("#aiLine .aimood", "dark"); expect(pg.locator("#aiLine")).to_have_attribute("data-state", "fallback", timeout=30000)
    ctx.close()


def test_numbered_verified_rhymes_work_offline(browser, site_url):
    ctx = browser.new_context(viewport={"width": 375, "height": 812})
    pg = ctx.new_page()
    pg.goto(site_url)
    pg.evaluate("navigator.serviceWorker.ready")
    pg.reload()
    pg.wait_for_function("navigator.serviceWorker.controller !== null")
    ctx.set_offline(True)
    pg.goto(site_url + "?w=forget")
    pg.get_by_role("button", name="30 common rhymes").click()
    ranks = pg.locator("#results .rhyme-rank")
    expect(ranks).to_have_count(30, timeout=30000)
    assert list(map(int, ranks.all_text_contents())) == list(range(1, 31))
    expect(pg.locator("#results [data-w=burnett], #results [data-w=tibet]")).to_have_count(0)
    ctx.close()

def test_dictionary_meanings_are_opt_in_multilingual_and_safe(browser, site_url):
    import urllib.parse
    ctx = browser.new_context(viewport={"width": 360, "height": 800})
    page = ctx.new_page()
    calls = []
    def define(route):
        word = urllib.parse.unquote(route.request.url.rsplit("/", 1)[-1])
        calls.append(word)
        code, data = {
            "chat": (200, {
                "en": [{"language": "English", "partOfSpeech": "Noun", "definitions": [
                    {"definition": '<a href="/wiki/conversation">Conversation</a>.'},
                    {"definition": 'Another sense<script>DO NOT DISPLAY</script>'}
                ]}],
                "fr": [{"language": "French", "partOfSpeech": "Noun", "definitions": [{"definition": "Cat"}]}],
            }),
            "mañana": (200, {"es": [{"language": "Spanish", "partOfSpeech": "Adverb",
                                    "definitions": [{"definition": "Tomorrow"}]}]}),
            "犬": (200, {"ja": [{"language": "Japanese", "partOfSpeech": "Noun",
                               "definitions": [{"definition": "Dog"}]}]}),
            "noentry": (404, {}), "fault": (503, {}),
        }[word]
        route.fulfill(status=code, headers={"access-control-allow-origin": "*"}, json=data)
    page.route("https://en.wiktionary.org/api/rest_v1/page/definition/**", define)
    page.goto(site_url + "?w=chat")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=20000)
    expect(page.locator("#meaningPanel")).to_be_hidden()
    assert not calls
    page.locator("#filters summary").click()
    page.check("#meaningMode")
    meaning = page.locator("#meaningPanel")
    expect(meaning).to_contain_text("Conversation.")
    assert meaning.locator("script").count() == 0
    assert "DO NOT DISPLAY" not in meaning.inner_text()
    assert meaning.get_by_role("link", name="Wiktionary").get_attribute("href") == "https://en.wiktionary.org/wiki/chat"
    meaning.get_by_text("Other languages (1)", exact=True).click()
    meaning.get_by_text("French", exact=True).click()
    expect(meaning.get_by_text("Noun: Cat", exact=True)).to_be_visible()
    for word, expected in [("mañana", "Tomorrow"), ("犬", "Dog"), ("noentry", "No dictionary entry found"), ("fault", "Online dictionary unavailable")]:
        page.fill("#q", word)
        page.keyboard.press("Enter")
        expect(meaning).to_contain_text(expected)
    page.fill("#q", "a private lyric stays here")
    page.keyboard.press("Enter")
    expect(meaning).to_be_hidden()
    assert calls == ["chat", "mañana", "犬", "noentry", "fault"]
    assert page.evaluate("document.documentElement.scrollWidth") <= 360
    ctx.close()

@pytest.mark.parametrize("width", [360, 1280])
def test_theme_filter_intersects_sound_and_meaning(browser, site_url, width):
    ctx = browser.new_context(viewport={"width": width, "height": 900})
    pg = ctx.new_page()
    pg.goto(site_url + "?w=night")
    perfect = pg.locator('#results > .tier[data-tier="perfect"]')
    expect(perfect.locator('[data-w="cite"]')).to_be_visible(timeout=30000)
    pg.locator(".switch").click()
    expect(perfect.locator('[data-w="light"].on')).to_be_visible()
    expect(pg.locator('#results [data-w="evening"], #relCard, #bsToggle')).to_have_count(0)
    pg.get_by_role("checkbox", name="Rhymes only").check()
    expect(perfect.locator('[data-w="cite"]')).to_have_count(0)
    expect(perfect.locator('[data-w="light"].on')).to_be_visible()
    expect(pg.locator("#results > .tier .w:not(.on)")).to_have_count(0)
    pg.get_by_role("checkbox", name="Rhymes only").uncheck()
    expect(perfect.locator('[data-w="cite"]')).to_be_visible()
    assert pg.evaluate("document.documentElement.scrollWidth") <= width
    ctx.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_rhymes_only_cannot_admit_association_rows(browser, site_url, scope, record_property):
    base = site_url + scope
    with browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True) as context:
        page = context.new_page()
        page.goto(base + "?w=night")
        page.wait_for_function("script => navigator.serviceWorker.controller?.scriptURL === script",
                               arg=base + "sw.js")
        expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
        counts = page.evaluate(r"""async () => {
          const run = async (query, options) => (await SoundSearch.run(query, options)).rows;
          const fields = id => Array.from(document.querySelector('#' + id).options, opt => opt.value);
          const themeBaseline = await run("night", {mode:"Related words only", kind:"Words", range:0});
          if (!themeBaseline.some(row => row.type === "Related" && !row.strength))
              throw Error("Association-only control has no non-rhyme meaning match");
          const strict = await run("night", {mode:"Rhymes only", kind:"Words", range:0});
          const ref = new Map(strict.map(row => [row.word, row.strength]));
          const themes = ["related", ...Object.keys(soundData().W.tsets)];
          if (themes.length < 2) throw Error("Mood themes did not load");
          let tested = 0, nonempty = 0;
          async function check(query, opts, compare = false) {
              const rows = await run(query, {mode:"Rhymes only", kind:"Words", range:0, ...opts});
              tested++;
              if (rows.length) nonempty++;
              if (rows.some(row => row.type === "Related" || !Number.isFinite(row.strength) || row.strength <= 0))
                  throw Error("Non-phonetic row admitted: " + JSON.stringify(opts));
              if (opts.only && opts.theme && rows.some(row => !row.on))
                  throw Error("Theme intersection bypassed: " + JSON.stringify(opts));
              if (compare && rows.some(row => ref.get(row.word) !== row.strength))
                  throw Error("Theme manufactured a sound match: " + JSON.stringify(opts));
          }
          // Exhaust all shipped themes and both annotation/intersection states.
          for (const theme of themes)
              for (const only of [false,true]) await check("night", {theme, only}, true);
          // Cross every sound focus with every result kind and both theme states.
          // Other filter dimensions are checked individually below, while the
          // unconditional insertion gate covers their full Cartesian product.
          for (const focus of fields("focusSound"))
              for (const kind of ["Words","Phrases","My lyric lines","All"])
                  for (const only of [false,true])
                      await check("night", {theme:"related", only, focus, kind, range:24,
                          lyrics:"evening comes\nI seek the light\nI saw the moon"});
          for (const [id, key] of [["classification","classification"],["endingSize","endingSize"],
              ["accent","accent"],["stress","stress"],["emotion","emotion"],["genre","genre"],
              ["syl","syl"],["pos","pos"],["freq","freq"],["sort","sort"],["match","match"]]) {
              for (const val of fields(id))
                  await check("night", {theme:"related", [key]:val, range:100});
          }
          for (const opts of [{range:100},{range:24},{range:0},{start:"L"},{end:"T"},
              {minl:2,maxl:7},{count:2,kind:"Phrases"},{names:true},{clean:true},{rare:true},
              {cadence:true},{connected:true},{emphasize:true},{names:true,clean:true,rare:true,
              cadence:true,connected:true,emphasize:true,range:100}])
              await check("night", {theme:"related", ...opts});
          for (const pron of ["","0","1"])
              await check("read", {theme:"related", pron, readAs:"red", range:100});
          if (!nonempty) throw Error("All filters accidentally produce empty results");
          return [tested,nonempty,themes.length];
        }""")
        assert counts[0] >= 100 and counts[1] > 10 and counts[2] > 2
        for label, count in zip(("filter_cases", "nonempty_cases", "theme_count"), counts):
            record_property(label, count)
        # Verify the actual mode control after switching away from semantic results.
        page.select_option("#mode", "Related words only")
        expect(page.locator("#results .tier[data-tier='related']")).to_be_visible(timeout=30000)
        page.select_option("#mode", "Rhymes only")
        expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
        expect(page.locator("#results .tier[data-tier='related']")).to_have_count(0)


def test_sound_sheet(browser, site_url, record_property):
    session = browser.new_context(viewport={"width": 360, "height": 800})
    page = session.new_page()
    page.goto(site_url + "?w=forget")
    expect(page.locator('[data-w="regret"]')).to_be_visible(timeout=30000)
    page.click('[data-w="regret"]')
    expect(page.locator('.senses')).to_contain_text("WordNet")
    page.click('[data-w="regret"] + button + .star')
    page.reload()
    expect(page.locator('[data-w="regret"]')).to_have_attribute("aria-expanded", "true", timeout=30000)
    expect(page.locator('#bankCount')).to_have_text("1")
    page.fill("#q", "never met")
    page.click("#go")
    expect(page.locator('#status')).to_contain_text("3 syll.")
    page.go_back()
    expect(page.locator('#q')).to_have_value("forget")
    page.click("#filters summary")
    page.check("#large")
    page.check("#night")
    for width in [320, 360, 375, 412, 768, 1280]:
        page.set_viewport_size({"width": width, "height": 800})
        measured = page.evaluate("document.documentElement.scrollWidth")
        if measured > width:
            record_property("expected_max_width", width)
            record_property("observed_document_width", measured)
            elements = page.evaluate("""() => [...document.querySelectorAll('body *')]
              .filter(node => node.getBoundingClientRect().right > innerWidth + 1)
              .slice(0, 12).map(node => [node.tagName, node.id, node.getAttribute('class')])""")
            pytest.fail(f"{width}px layout expanded to {measured}px with these elements: {elements}")
    session.close()


def test_sound_search(browser, site_url):
    page = browser.new_page()
    page.goto(site_url)
    page.evaluate("window.RHYME_READY")
    page.evaluate("""async () => {
      const run = SoundSearch.run
      const verify = (v,msg) => {if(!v) throw Error(msg)}
      const tests = {
        forget:['regret','upset','cigarette','silhouette','internet','better yet','never met',
                'place your bet','heavy debt','breaking a sweat','something i said'],
        'never met':['regret'],orange:['porridge'], purple:['circle'], silver:['quicksilver'],
        month:['once'],wolf:['werewolf'],rhythm:['prism'],world:['curled'],love:['glove'],
        memory:['emery'],beautiful:['dutiful'],everything:['thing'],yesterday:['day'],
        impossible:['possible'],butterfly:['fly'],underground:['ground'],wind:['mind','pinned'],
        '42':['blue'], 'loooove':['glove']
      }
      for(const [q, expected] of Object.entries(tests)){
        const {rows}=await run(q)
        const words=new Set(rows.map(x=>x.word))
        verify(rows.length===words.size,q+' duplicate')
        for(const w of expected)verify(words.has(w),q+' missing '+w)
        verify(!rows.some(x=>x.word.split(' ').at(-1)===q),q+' repeated')
      }
      const strict=await run('forget',{range:0})
      verify(strict.rows.length>20&&strict.rows.every(x=>x.strength===100),'strict')
      const phrases=await run('forget',{kind:'Phrases',count:'2'})
      verify(phrases.rows.length&&phrases.rows.every(x=>x.word.split(' ').length===2),'length')
      const related=await run('night',{mode:'Related words only'})
      verify(related.rows.length&&related.rows.every(x=>!x.strength),'association leak')
      const mixed=await run('night',{mode:'Rhymes and related words'})
      verify(mixed.rows.some(x=>x.strength)&&mixed.rows.some(x=>!x.strength),'combined')
      verify((await run('fogret')).spelling.includes('forget'),'spelling')
      verify((await run('cat',{focus:'Beginning'})).rows.some(x=>x.word==='king'),'sound')
      verify((await run('caught',{accent:'Merged'})).rows.some(x=>x.word==='cot'),'merger')
    }""")
    page.close()


def test_drafts_and_synonyms(browser, site_url):
    pg = browser.new_page(viewport={"width": 375, "height": 812})
    pg.goto(site_url + "?w=forget")
    expect(pg.locator('#status')).to_have_attribute("data-state", "done", timeout=30000)
    pg.fill('#q', 'unsent phrase')
    pg.reload()
    expect(pg.locator('#status')).to_have_attribute("data-state", "done", timeout=30000)
    expect(pg.locator('#q')).to_have_value('unsent phrase')
    pg.click('#t-pad')
    pg.fill('#pad', 'Love in the night\nLight shines bright')
    pg.click('#swapWords summary')
    expect(pg.locator('#swapResults')).to_contain_text('WordNet', timeout=8000)
    pg.fill('#pad', 'some-\nthing')
    pg.click('#beats summary')
    expect(pg.locator('#beats')).to_contain_text('Broken word')
    pg.get_by_text('Undo edit', exact=True).click()
    expect(pg.locator('#pad')).to_have_value('Love in the night\nLight shines bright')
    pg.click('#t-line')
    pg.fill('#prevLine', 'last line')
    pg.reload()
    expect(pg.locator('#prevLine')).to_have_value('last line')
    pg.close()


def test_offline_pack_and_diagnostics(browser, site_url):
    ctx = browser.new_context(viewport={"width": 375, "height": 812})
    pg = ctx.new_page()
    pg.goto(site_url + "?w=forget")
    pg.evaluate("navigator.serviceWorker.ready")
    pg.wait_for_function("!!navigator.serviceWorker.controller")
    pg.click('#devicePanel summary')
    expect(pg.locator('#packState')).to_contain_text('files left')
    pg.click('#pack')
    expect(pg.locator('#packState')).to_contain_text('Saved for offline', timeout=60000)
    ctx.set_offline(True)
    pg.reload()
    expect(pg.locator('#status')).to_have_attribute("data-state", "done", timeout=30000)
    pg.click('[data-w=regret]')
    expect(pg.locator('.senses')).to_contain_text('WordNet')
    pg.select_option('#mode','Related words only')
    expect(pg.locator('#results h2').first).to_have_text('Related words')
    pg.click('#devicePanel summary')
    pg.click('#diagnose')
    report = pg.locator('#devicePanel pre').inner_text()
    assert 'forget' not in report and not json.loads(report)['online']
    ctx.close()


def test_performance_readings_and_own_lines(browser, site_url):
    pg = browser.new_page()
    pg.goto(site_url)
    pg.evaluate("""async()=>{
      const run=SoundSearch.run
      const cases=[
        ['eye',{readAs:'night'},'light'],
        ['school',{focus:'Alliteration'},'sky'],
        ['pen',{accent:'PinPen'},'pin'],
        ['cat',{range:100,classification:'Additive'},'cats'],
        ['cats',{range:100,classification:'Subtractive'},'cat'],
        ['night',{kind:'My lyric lines',lyrics:'I can see the light\\nThe sky looks bright\\nLove me now'},'I can see the light']
      ]
      for(const [query,options,target] of cases){
        const {rows}=await run(query,options)
        if(!rows.some(x=>x.word===target))throw Error(query+' missing '+target)
        if(options.classification&&rows.some(x=>x.type!==options.classification))throw Error('classification')
        if(options.kind&&rows.length!==2)throw Error('line leak')
      }
      const compressed=await run('I am going to sing',{connected:true})
      if(compressed.reading!=="I'm gonna sing")throw Error("failed compression")
      const longText=Array.from({length:405},()=> 'love').join('\\n')
      const data=await (await fetch('api/analyze',{method:'POST',body:JSON.stringify({text:longText})})).json()
      if(data.lines.length!==405)throw Error('truncated lyric')
    }""")
    pg.close()


def test_mood_and_unusual_phones(browser, site_url):
    pg=browser.new_page()
    pg.goto(site_url)
    pg.evaluate("""async()=>{
      const grief=await SoundSearch.run("forget",{emotion:"Grief"})
      if(!grief.rows.some(x=>x.word==="regret")||grief.rows.some(x=>x.word==="jet"))throw Error("emotion")
      const data=soundData()
      for(const w of ["hm","hmm","shh","ths"]){
        const phones=data.W.info.get(w).prons[0]
        if(!data.W.idx.perfect.get(phones.join(" ")).includes(data.W.words.indexOf(w)))throw Error("vowelless key")
        // Some expressions have both vowelless and vocalized readings.
        // Select the audited vowelless reading explicitly.
        const query=await SoundSearch.run(w,{pron:"0"})
        if(query.rows.some(x=>x.strength===100))throw Error("claimed vowel rhyme without a vowel")
      }
      const vocal=await SoundSearch.run("hmm",{pron:"1",range:0})
      if(!vocal.rows.some(x=>x.word==="hum"&&x.strength===100))throw Error("lost attested vocalized hmm reading")
      const input="the ".repeat(45)+"night light"
      const result=await (await fetch("api/analyze",{method:"POST",body:JSON.stringify({text:input})})).json()
      if(!result.lines[0].internal.some(pair=>pair.left==="night"&&pair.right==="light"))throw Error("late internal rhyme")
    }""")
    pg.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_empty_result_exploration_is_manual(browser, site_url, scope):
    pg=browser.new_page()
    pg.goto(site_url+scope+"?w=wonderful")
    expect(pg.locator("#exploreSounds")).to_be_visible(timeout=30000)
    assert pg.locator("#range").input_value()=="24"
    pg.click("#exploreSounds")
    expect(pg.locator("#status")).to_have_attribute("data-state","done")
    assert pg.locator("#range").input_value()=="100"
    assert pg.locator(".tier[data-tier=perfect]").count()==0
    pg.close()


def test_long_lyrics_and_leading_typo(browser, site_url):
    pg = browser.new_page(viewport={"width": 360, "height": 800})
    pg.goto(site_url + "#pad")
    song = "I keep on looking for the light\nI keep on running through the night\n" * 170
    pg.fill("#pad", song + "motion\nocean")
    expect(pg.locator("#padStats")).to_contain_text("342 lines", timeout=30000)
    expect(pg.locator("#beats .links")).to_contain_text("341, 342")
    expect(pg.locator("#pad")).to_have_value(song + "motion\nocean")
    assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth")
    pg.evaluate("""async () => {
        const result=await SoundSearch.run("xorget")
        if (!result.spelling?.includes("forget")) throw Error("missing leading correction")
        const data = await (await fetch("api/analyze",{method:"POST", body: JSON.stringify({
          text: " ".repeat(10005)+"night light"
        })})).json()
        if (!(data.rhyme_density>0)) throw Error("late density lost")
    }""")
    pg.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_sparse_result_widens_in_steps(browser, site_url, scope):
    pg=browser.new_page()
    pg.goto(site_url+scope+"?w=wolf")
    expect(pg.locator("#exploreSounds")).to_be_visible(timeout=30000)
    expect(pg.locator("[data-w=wool]")).to_have_count(0)
    pg.click("#exploreSounds")
    expect(pg.locator("[data-w=wool]")).to_be_visible()
    expect(pg.locator("#range")).to_have_value("46")
    expect(pg.locator("[data-w=werewolf]")).to_be_visible()
    pg.close()


@pytest.mark.parametrize("fault", ["blocked", "blocked-empty", "full"])
@pytest.mark.parametrize("scope", ["", "phone/"])
def test_storage_failure_preserves_editor(browser, site_url, fault, scope):
    prefix = "phone-" if scope else ""
    page = browser.new_page(viewport={"width": 360, "height": 800})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script("""
        if (FAULT !== 'blocked-empty') localStorage.setItem(PREFIX+'rhymer-pad', 'Original');
        window.realStore = localStorage;
        window.restoreWrites = Storage.prototype.setItem;
        Object.defineProperty(navigator, 'clipboard', {value: undefined});
        document.execCommand = () => false;
    """.replace("FAULT", json.dumps(fault)).replace("PREFIX",json.dumps(prefix)) + ("""
        Object.defineProperty(window, 'localStorage', {configurable:true, get(){
          throw new DOMException('Denied','SecurityError')
        }});
    """ if fault.startswith("blocked") else """
        Storage.prototype.setItem = () => {throw new DOMException('Full','QuotaExceededError')};
    """))
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("[data-w=regret]")).to_be_visible(timeout=30000)
    expect(page.locator("#saveWarning")).to_be_visible()
    page.click('#results .star[data-save=regret]')
    expect(page.locator("#bankCount")).to_have_text("1")
    page.click("#t-pad")
    expect(page.locator("#pad")).to_have_value("" if fault.startswith("blocked") else "Original")
    page.fill("#pad", "night\nlight")
    expect(page.locator("#scheme")).to_contain_text("AA")
    expect(page.locator("#padSaved")).to_contain_text("Not saved")
    expect(page.locator("#saveWarning")).to_be_visible()
    page.click("#padCopy")
    expect(page.locator("#padSaved")).to_contain_text("Not saved")
    expect(page.locator("#padTransferStatus")).to_be_visible()
    expect(page.locator("#padTransferStatus")).to_contain_text("Copy failed")
    with page.expect_download() as item:
        page.click("#padDownload")
    assert item.value.path().read_text() == "night\nlight"
    page.evaluate("""() => {
        Storage.prototype.setItem=window.restoreWrites;
        if (!window.realStore) throw Error('missing test storage');
    }""")
    if fault.startswith("blocked"):
        page.evaluate("Object.defineProperty(window,'localStorage',{value:window.realStore})")
    page.fill("#pad", "new line")
    expected = "Original" if fault == "blocked" else "new line"
    assert page.evaluate("key=>realStore.getItem(key)",prefix+"rhymer-pad") == expected
    expect(page.locator("#padSaved")).to_contain_text("Not saved" if fault == "blocked" else "Saved")
    assert not errors
    page.close()


@pytest.mark.parametrize("fault", ["timeout", "http", "malformed"])
@pytest.mark.parametrize("scope", ["", "phone/"])
def test_phrase_recovery_without_reload(browser, site_url, fault, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, service_workers="block")
    page.add_init_script("""
        const originalFetch = window.fetch.bind(window);
        window.attempts = 0;
        window.fetch = (url, options) => {
          if (String(url).endsWith("data/expressions.json")) {
            if (++window.attempts === 1) {
              if (FAULT === 'timeout') return new Promise((resolve, reject) => {
                options.signal.addEventListener('abort', () => reject(options.signal.reason));
              });
              if (FAULT === 'http') return Promise.resolve(new Response('{}', {status:503}));
              return Promise.resolve(new Response('{"bad":false}'));
            }
            window.retryCache = options.cache;
          }
          return originalFetch(url, options);
        };
    """.replace("FAULT", json.dumps(fault)))
    page.goto(site_url + scope, wait_until="domcontentloaded")
    page.evaluate("""async () => {
      await RHYME_READY;
      const words = await SoundSearch.run('forget', {kind:'Words'});
      if (words.phraseError || !words.rows.some(r=>r.word==='regret'))
        throw Error('Word-only results depend on phrases');
      const initial = await Promise.all([SoundSearch.run('forget'), SoundSearch.run('night')]);
      if (!initial.every(r=>r.phraseError) || attempts!==1 ||
          !initial[0].rows.some(r=>r.word==='regret')) throw Error('No fallback');
      const retry = await Promise.all([SoundSearch.run('forget'), SoundSearch.run('forget',{kind:'Phrases'})]);
      if (!retry.every(r=>!r.phraseError && r.rows.some(x=>x.word==='never met')))
        throw Error('Missing phrases after recovery');
      await SoundSearch.run('forget');
      if (attempts!==2 || retryCache!=='reload') throw Error('Unexpected download behavior');
    }""")
    page.close()


def test_best_match_ending_diversity(browser, site_url):
    page = browser.new_page(viewport={"width": 360, "height": 800})
    page.goto(site_url + "?w=understand")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    first = page.locator("#results .w").evaluate_all(
        "nodes => nodes.slice(0,10).map(n=>n.dataset.w)"
    )
    assert len(first) == 10
    assert len({word.split()[-1] for word in first}) >= 7
    page.evaluate("""async () => {
      const run = async (word, opts) => (await SoundSearch.run(word, opts)).rows;
      const verify = (value, message) => {if (!value) throw Error(message)};
      const love = await run('love', {sort:'score'});
      verify(love.slice(0,6).some(x=>x.word==='above'), 'standalone ending buried');
      verify(love.some(x=>x.word==='rise above'), 'phrase dropped');
      const phrase = await run('never met');
      verify(phrase[0].word==='better yet', 'cadence lost');
      for (const word of ["ain't", "beat"]) {
        const matches = await run(word);
        verify(matches[0].word!=='st' && matches.some(x=>x.word==='st'), 'abbreviation ranking');
      }
      for (const word of ['love','forget','understand','everything']) {
        const best = await run(word);
        const alpha = await run(word, {sort:'alpha'});
        const byStrength = await run(word, {sort:'strength'});
        const inventory = new Map(best.map(x=>[x.word,x.strength]));
        verify(best.length===inventory.size && alpha.length===best.length &&
               alpha.every(x=>inventory.get(x.word)===x.strength), 'changed result set');
        verify(alpha.every((x,i)=>!i||alpha[i-1].word.localeCompare(x.word)<=0), 'alphabetical order');
        verify(byStrength.every((x,i)=>!i||byStrength[i-1].strength>=x.strength), 'strength order');
        const firstLoose = best.findIndex(x=>x.strength<100);
        verify(firstLoose<0 || !best.slice(firstLoose).some(x=>x.strength===100), 'exact order');
      }
    }""")
    page.close()


@pytest.mark.parametrize("clear_first", [True, False])
def test_phone_search_visits(browser, site_url, clear_first):
    page = browser.new_page(viewport={"width":360,"height":800}, is_mobile=True, has_touch=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(site_url + "?w=forget")
    status = page.locator("#status")
    expect(status).to_have_attribute("data-state", "done", timeout=30000)
    page.tap("#filters summary")
    page.select_option("#kind", "Words")
    expect(status).to_have_attribute("data-state", "done")
    page.select_option("#pron", "0")
    expect(status).to_have_attribute("data-state", "done")
    page.tap("#filters summary")
    page.tap("[data-w=regret]")
    expect(page.locator(".senses")).to_contain_text("WordNet")
    page.evaluate("scrollTo({top:600,behavior:'instant'})")
    if clear_first:
        page.fill("#q", "")
    page.fill("#q", "night")
    page.press("#q", "Enter")
    expect(status).to_contain_text("night")
    page.tap("#filters summary")
    page.select_option("#kind", "Phrases")
    expect(status).to_have_attribute("data-state", "done")
    page.tap("#filters summary")
    page.evaluate("""() => {
        const field=document.querySelector('#prevLine');
        field.value='private line';
        field.dispatchEvent(new Event('input'));
    }""")
    page.go_back()
    expect(status).to_contain_text("forget")
    expect(page.locator("#kind")).to_have_value("Words")
    expect(page.locator("#pron")).to_have_value("0")
    expect(page.locator("[data-w=regret]")).to_have_attribute("aria-expanded","true")
    expect(page.locator("#prevLine")).to_have_value("private line")
    assert page.evaluate("Object.keys(history.state)") == ["visit"]
    page.go_forward()
    expect(status).to_contain_text("night")
    expect(page.locator("#kind")).to_have_value("Phrases")
    expect(page.locator("#pron")).to_have_value("")
    page.go_back()
    expect(page.locator("[data-w=regret]")).to_have_attribute("aria-expanded","true")
    assert not errors
    page.close()


def test_back_recovers_deep_result_offline(browser, site_url):
    page = browser.new_page(viewport={"width":375,"height":812})
    page.goto(site_url + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.evaluate("navigator.serviceWorker.ready")
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.evaluate("document.querySelector('#results .next').click()")
    result = page.locator("#results .w").nth(45)
    result.click()
    expect(result).to_have_attribute("aria-expanded", "true")
    word = result.get_attribute("data-w")
    page.evaluate("window.scrollTo({top:2200,behavior:'instant'})")
    page.context.set_offline(True)
    # Submit without moving focus to the top of the list.
    page.evaluate("""() => {
        document.querySelector('#q').value='night';
        document.querySelector('#go').click();
    }""")
    expect(page.locator("#status")).to_contain_text("night")
    page.go_back()
    expect(page.locator("#status")).to_contain_text("forget")
    expect(result).to_have_attribute("data-w", word)
    expect(result).to_have_attribute("aria-expanded", "true")
    page.wait_for_function("Math.abs(scrollY - 2200) < 4", timeout=5000)
    page.close()


def test_full_results_can_reach_every_rank_offline(browser, site_url):
    with browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + "?w=night")
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
        context.set_offline(True)
        page.tap("#filters summary")
        page.select_option("#kind", "Words")
        page.locator("#range").press("End")
        expect(page.locator("#range")).to_have_value("100")
        expected = page.evaluate("""async () => (await SoundSearch.run('night', {
            kind: 'Words', range: 100
        })).rows.map(row => row.word)""")
        assert len(expected) > 1000 and len(set(expected)) == len(expected)
        expect(page.locator("#status")).to_contain_text(f"{len(expected)} results")

        common = page.get_by_role("button", name="30 common rhymes")
        common.tap()
        expect(page.locator("#results .w")).to_have_count(30)
        page.get_by_role("button", name="Full results").tap()
        expect(page.locator("#status")).to_contain_text(f"{len(expected)} results")
        actual = page.evaluate("""async () => {
            const more = () => document.querySelector('#results .next');
            const appendTimes = [];
            while (more()) {
                const before = document.querySelectorAll('#results .rhyme-row').length;
                const start = performance.now();
                more().click();
                appendTimes.push(performance.now() - start);
                if (document.querySelectorAll('#results .rhyme-row').length <= before)
                    throw Error('Show more did not advance the results');
            }
            return {
                rows: [...document.querySelectorAll('#results .rhyme-row')].map(
                    row => [row.value, row.querySelector('[data-w]').dataset.w]),
                batches: appendTimes.length,
                maxMillis: Math.round(Math.max(...appendTimes)),
            };
        }""")
        assert actual["rows"] == [[i, word] for i, word in enumerate(expected, 1)]
        assert actual["batches"] > 20
        print(f"Full results: {len(expected)} rows, {actual['batches']} explicit batches, max {actual['maxMillis']} ms")
        last = page.locator("#results .rhyme-row").last
        last.locator(".w").tap()
        expect(last.locator(".w")).to_have_attribute("aria-expanded", "true")
        offset = page.evaluate("scrollY")
        assert offset > 10000
        page.reload()
        expect(last.locator(".w")).to_have_attribute("data-w", expected[-1], timeout=30000)
        expect(last.locator(".w")).to_have_attribute("aria-expanded", "true")
        page.wait_for_function("offset => Math.abs(scrollY - offset) < 5", arg=offset)


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("action,teardown_clamp", [("restore", False), ("move", False), ("restore", True)])
def test_delayed_offline_definition_at_end_of_results(browser, site_url, action, teardown_clamp, scope):
    site_url += scope
    key = "phone-sound-sheet-1" if scope else "sound-sheet-1"
    with browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + "?w=night")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
        page.tap("#filters summary")
        page.select_option("#kind", "Words")
        page.locator("#range").press("End")
        page.wait_for_function("document.querySelector('#status').dataset.state === 'done' && document.querySelector('[data-w=light]')")
        page.locator('#results [data-w="light"]').tap()
        expect(page.locator(".senses")).to_contain_text("WordNet")
        context.set_offline(True)
        offset = page.evaluate("""() => {
            while (document.querySelector('#results .next')) document.querySelector('#results .next').click();
            if (document.querySelectorAll('.rhyme-row').length < 1000) throw Error('Short result list');
            scrollTo(0, document.scrollingElement.scrollHeight - innerHeight - 10);
            return scrollY;
        }""")
        if teardown_clamp:
            # Chromium sometimes emits a clamped scroll after beforeunload but
            # before pagehide while the departing document is still visible.
            # Force that exact event ordering, not a reduced scroll assertion.
            page.evaluate("""() => addEventListener('beforeunload', () => {
                document.querySelector('.senses').style.display = 'none';
                scrollTo(0, document.scrollingElement.scrollHeight - innerHeight);
                dispatchEvent(new Event('scroll'));
            })""")
        page.add_init_script("""(() => {
            const fetchFile = window.fetch;
            window.fetch = async function (...args) {
                const response = await fetchFile.apply(this, args);
                if (response.ok && response.url.endsWith('/definitions/l.json'))
                    await new Promise(resolve => { window.releaseDefinition = resolve; });
                return response;
            };
        })()""")
        page.reload()
        page.wait_for_function("!!window.releaseDefinition")
        page.wait_for_function("scrollY > 10000")
        state = f"""() => [scrollY, document.scrollingElement.scrollHeight - innerHeight,
            JSON.parse(localStorage.getItem('{key}')).y]"""
        before = page.evaluate(state)
        assert before[1] < offset - 5, (before, offset)
        target = offset
        if action == "move":
            page.mouse.wheel(0, -600)
            page.wait_for_function("y => scrollY < y - 100", arg=before[0])
            target = page.evaluate("scrollY")
        page.evaluate("window.releaseDefinition()")
        expect(page.locator(".senses")).to_contain_text("WordNet")
        page.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done())))")
        after = page.evaluate(state)
        assert abs(after[0] - target) < 5, (offset, before, after, target)
        if action == "restore":
            assert before[2] == after[2] == offset, (before, after, offset)


def test_performed_phrase_echo_is_separate_from_exact_rhymes(browser, site_url):
    with browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + "?w=orange")
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        expect(page.locator("#status strong")).to_have_text("orange", timeout=30000)
        context.set_offline(True)
        page.tap("#filters summary")
        page.select_option("#kind", "Phrases")
        page.locator("#range").press("Home")
        expect(page.locator("#range")).to_have_value("0")
        expect(page.locator("#status")).to_have_attribute("data-state", "empty")
        match = page.locator('#results [data-w="door hinge"]')
        expect(match).to_have_count(0)
        page.get_by_role("button", name="Try vowel echoes").tap()
        expect(page.locator("#focusSound")).to_have_value("Vowel echoes")
        expect(match).to_be_visible()
        expect(match).to_contain_text("Vowel echo")
        match.tap()
        expect(match.locator("..").locator(".info")).to_contain_text("Vowel echo")
        expect(page.locator("#q")).to_have_value("orange")
        page.select_option("#focusSound", "End rhyme")
        expect(page.locator("#status")).to_have_attribute("data-state", "empty")
        expect(match).to_have_count(0)


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_offline_return_after_browser_restart_restores_saved_search(playwright_driver, site_url, tmp_path, scope):
    site_url += scope
    profile = str(tmp_path / "rhyme-profile")
    device = dict(viewport={"width": 360, "height": 800}, has_touch=True, is_mobile=True)
    with playwright_driver.chromium.launch_persistent_context(profile, **device) as first:
        page = first.pages[0]
        page.goto(site_url + "?w=forget")
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        page.tap("#filters summary")
        page.select_option("#sort", "alpha")
        expect(page.locator("#status")).to_have_attribute("data-state", "done")
        page.tap("#filters summary")
        page.locator("#results .next").evaluate("button => button.click()")
        result = page.locator("#results .w").nth(45)
        word = result.get_attribute("data-w")
        result.tap()
        expect(result).to_have_attribute("aria-expanded", "true")
        page.evaluate("scrollTo({top: 2250, behavior: 'instant'})")
        page.wait_for_function("Math.abs(scrollY - 2250) < 4")
        page.goto("about:blank")

    with playwright_driver.chromium.launch_persistent_context(profile, offline=True, **device) as reopened:
        page = reopened.pages[0]
        page.goto(site_url)
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        expect(page.locator("#q")).to_have_value("forget")
        expect(page.locator("#sort")).to_have_value("alpha")
        result = page.locator("#results .w").nth(45)
        expect(result).to_have_attribute("data-w", word)
        expect(result).to_have_attribute("aria-expanded", "true")
        page.wait_for_function("Math.abs(scrollY - 2250) < 4")
        assert page.evaluate("!navigator.onLine && !!navigator.serviceWorker.controller")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_keep_results_when_switching_tabs_and_reopening_offline(browser, site_url, scope):
    site_url += scope
    context = browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True, is_mobile=True)
    page = context.new_page()
    page.goto(site_url + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.tap("#filters summary")
    page.select_option("#sort", "alpha")
    expect(page.locator("#status")).to_have_attribute("data-state", "done")
    page.tap("#filters summary")
    page.evaluate("document.querySelector('#results .next').click()")
    row = page.locator("#results .w").nth(39)
    row.tap()
    word = row.get_attribute("data-w")
    expect(row).to_have_attribute("aria-expanded", "true")
    page.evaluate("""() => {
        const field = document.querySelector('#q');
        field.value = 'unfinished search';
        field.dispatchEvent(new Event('input'));
        window.scrollTo(0, 2250);
    }""")
    page.wait_for_function("Math.abs(scrollY - 2250) < 4")
    context.set_offline(True)
    page.evaluate("document.querySelector('#t-pad').click()")
    expect(page.locator("#t-pad")).to_have_attribute("aria-selected", "true")
    page.fill("#pad", "night\nlight")
    page.go_back()
    expect(page.locator("#t-rhymes")).to_have_attribute("aria-selected", "true")
    page.wait_for_function("Math.abs(scrollY - 2250) < 4")
    page.go_forward()
    expect(page.locator("#t-pad")).to_have_attribute("aria-selected", "true")
    page.reload()
    expect(page.locator("#pad")).to_have_value("night\nlight", timeout=30000)
    page.wait_for_function("document.querySelector('#status').dataset.state === 'done'")
    page.evaluate("document.querySelector('#t-rhymes').click()")
    expect(page.locator("#status")).to_contain_text("forget")
    expect(page.locator("#q")).to_have_value("unfinished search")
    expect(page.locator("#sort")).to_have_value("alpha")
    expect(page.locator(f'[data-w="{word}"]')).to_have_attribute("aria-expanded", "true")
    page.wait_for_function("Math.abs(scrollY - 2250) < 4")
    page.close()
    reopened = context.new_page()
    reopened.goto(site_url)
    expect(reopened.locator("#status strong")).to_have_text("forget", timeout=30000)
    expect(reopened.locator("#q")).to_have_value("unfinished search")
    expect(reopened.locator("#sort")).to_have_value("alpha")
    expect(reopened.locator(f'[data-w="{word}"]')).to_have_attribute("aria-expanded", "true")
    reopened.wait_for_function("Math.abs(scrollY - 2250) < 4")
    context.close()


def test_accent_search_uses_index_and_keeps_variants(browser, site_url):
    page = browser.new_page()
    page.goto(site_url)
    page.evaluate("""async () => {
      await RHYME_READY;
      const { W } = soundData();
      const cases = [
        ["Merged", "thought", "cot"],
        ["North", "luck", "book"],
        ["Flap", "writer", "rider"],
        ["PinPen", "pen", "pin"],
        ["Nonrhotic", "car", "la"],
        ["Cluster", "cold", "goal"],
        ["Sung", "singing", "bring in"],
      ];
      // Count dictionary lookups instead of enforcing a machine-specific timer.
      await SoundSearch.run("love");
      const get = W.info.get;
      let reads = 0;
      W.info.get = function(key) { reads++; return get.call(this, key); };
      try {
        for (const [accent, query, word] of cases) {
          reads = 0;
          const {rows} = await SoundSearch.run(query, {accent});
          if (!rows.some(r => r.word === word && r.regional))
            throw Error(accent + " lost " + word);
          if (reads >= W.words.length) throw Error(accent + " scanned entire dictionary");
        }
        const {rows} = await SoundSearch.run("singing", {accent:"Sung",kind:"Phrases"});
        if (!rows.some(r => r.word==="bring in") || rows.some(r=>r.record.conf!=="phrase"))
          throw Error("Phrase-only accent search");
      } finally {
        W.info.get = get;
      }
    }""")
    page.close()


def test_slider_thresholds_and_phrase_recall(browser, site_url):
    page = browser.new_page(viewport={"width":360, "height":800})
    page.goto(site_url)
    page.evaluate("""async () => {
      const cases = [
        ['cat','cut',52,'Half rhyme'],
        ['forget','break the internet',18,'Stress shift'],
        ['river','privy',16,'Weak vowel shift'],
        ['sun','close season',45,'Stress shift'],
        ['sun','baton',45,'Stress shift'],
      ];
      for (const [word, expected, boundary, type] of cases) {
        const results = async range => (await SoundSearch.run(word,{range})).rows;
        const all = await results(100);
        for (const range of [boundary-1, boundary]) {
          const rows = await results(range);
          const found = new Map(rows.map(x=>[x.word,x.strength]));
          const eligible = all.filter(x=>x.strength >= 100-range);
          if (rows.length!==eligible.length || eligible.some(x=>found.get(x.word)!==x.strength))
            throw Error(word+' inconsistent cutoff at '+range);
          const hit=rows.find(x=>x.word===expected);
          if (range===boundary ? hit?.type!==type : !!hit)
            throw Error(word+' / '+expected+' at '+range);
        }
      }
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_phone_lyric_punctuation(browser, site_url, engine, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "#pad")
    page.evaluate("window.RHYME_READY")
    song = "I’m sure we can’t\nI'm sure we can't\nDon’t say don’t\nDonʼt say donʼt"
    page.context.set_offline(True)
    page.fill("#pad", song)
    expect(page.locator("#scheme")).to_have_text("Scheme AABB", timeout=15000)
    expect(page.locator("#padLines .syl")).to_have_text(["4", "4", "3", "3"])
    expect(page.locator("#pad")).to_have_value(song)
    assert page.evaluate("deviceStore.getItem(padKey)") == song

    text = song + "\nWell‑known light—bright night\nWe‘ll sing rock’n’roll"
    result = page.evaluate("""async text => {
      const post = async (path, body) => (await fetch('api/'+path,
        {method:'POST', body:JSON.stringify(body)})).json()
      const prev = text.split('\\n')[0]
      const line = await (await fetch('api/line?'+new URLSearchParams({prev}))).json()
      const query = s => SoundSearch.resolve(s, soundData().W)
      return [await post('analyze', {text}), line,
              query('weʼll sing well‑known'), query("we'll sing well-known")]
    }""", text)
    analysis, line, smart, plain = result
    assert analysis == engine.analyze(text)
    assert analysis["lines"][0]["words"][0]["word"] == "I’m"
    assert analysis["lines"][4]["words"][0]["norm"] == "well-known"
    assert analysis["lines"][4]["internal"]
    assert line["end_word"] == "can't" and line["target_syllables"] == 4
    assert smart == plain and smart["variants"]
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_phone_contraction_lookup(browser, site_url, engine, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    for smart, plain in [("can’t", "can't"), ("weʼll", "we'll"), ("well‑known", "well-known")]:
        assert engine.rhymes(smart) == engine.rhymes(plain)
        page.evaluate("""async ([smart,plain]) => {
          for (const api of ['rhymes','related','verify']) {
            async function lookup(word) {
              const response = api === 'verify'
                ? await fetch('api/verify',{method:'POST',body:JSON.stringify({word,items:['chant','plant']})})
                : await fetch('api/'+api+'?limit=10&word='+encodeURIComponent(word))
              if(!response.ok) throw Error(api+' rejected '+word)
              const data=await response.json()
              delete data.elapsed_ms
              return JSON.stringify(data)
            }
            if(await lookup(smart)!==await lookup(plain)) throw Error(api+' mismatch for '+smart)
          }
        }""", [smart, plain])
    page.context.set_offline(True)
    for prefix, expected in [("don’", "don't"), ("weʼ", "we'll"), ("they‘", "they're"),
                             ("well‑k", "well-known"), ("y'", "y'all")]:
        items = page.evaluate("""async q => (await (await fetch(
            'api/suggest?verified_words=1&q='+encodeURIComponent(q))).json()).suggestions""", prefix)
        assert expected in items and items == engine.suggest(prefix, verified_words=True)
    assert "dogs'" not in engine.suggest("dogs’", verified_words=True)
    page.fill("#q", "don’")
    # Both don't and the attested conversational don'tcha now match
    # this prefix; choose the exact requested contraction, not a substring.
    expect(page.locator("#sug [role=option]", has_text=re.compile(r"^don'tcha$"))).to_have_count(1)
    page.locator("#sug [role=option]", has_text=re.compile(r"^don't$")).tap(timeout=5000)
    expect(page.locator("#q")).to_have_value("don't")
    expect(page.locator("#q")).to_have_attribute("aria-expanded", "false")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=15000)
    page.fill("#q", "can’")
    expect(page.locator("#q")).to_have_attribute("aria-expanded", "true")
    page.press("#q", "ArrowDown")
    page.press("#q", "Enter")
    expect(page.locator("#q")).to_have_value("can't")
    page.close()


def test_long_search_preserves_readings_and_bounds_phone_work(browser, site_url):
    page = browser.new_page(viewport={"width": 360, "height": 800})
    page.goto(site_url)
    page.evaluate("""async () => {
      await RHYME_READY
      const data = soundData()
      const prefix = "walking through the falling snow "
      const resolve = text => SoundSearch.resolve(text, data.W)
      const base = resolve(prefix).variants[0]
      const readings = resolve("read").variants
      const long = prefix.repeat(600)
      const full = resolve(long + "read")
      const expected = Array(600).fill(base).flat()
      if (readings.length < 2 || full.variants.length !== readings.length ||
          readings.some((ending, i) =>
            expected.concat(ending).join(" ") !== full.variants[i].join(" ")))
        throw Error("Lost part of a long verse or alternate ending")
      if (resolve(long + "xyzzyzzq").variants.length)
        throw Error("Unknown last word inherited a previous reading")

      // Count actual work instead of setting a machine-dependent timing threshold.
      const suffix = new Proxy(["K","AE1","T"], {
        get(array,key) {
          if (key === "0") throw Error("Compared beyond the candidate")
          return array[key]
        }
      })
      if (data.matched(suffix, ["AE0","T"]) !== 1) throw Error("Suffix count")
      const summary = result => result.rows.map(x =>
        [x.word, x.m, x.strength, x.type, x.score, x.regional])
      const reference = summary(await SoundSearch.run(prefix.repeat(10) + "forget"))
      const original = window.soundData
      let visits = 0
      try {
        window.soundData = () => ({...data, strip: p => { visits++; return data.strip(p) }})
        const results = summary(await SoundSearch.run(long + "forget"))
        if (!results.length || JSON.stringify(results) !== JSON.stringify(reference))
          throw Error("Ranking changed with a distant repeated prefix")
        if (visits > expected.length * 10)
          throw Error("Repeated full-query scans: " + visits)
      } finally {
        window.soundData = original
      }
    }""")
    page.close()


def test_quoted_rhymes_and_lyric_elisions_offline(browser, site_url):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.fill("#q", "‘forget’")
    page.press("#q", "Enter")
    expect(page.locator("#status")).to_contain_text("‘forget’")
    expect(page.locator('[data-w="regret"]')).to_be_visible()
    expect(page.locator("#q")).to_have_value("‘forget’")
    page.evaluate("""async () => {
      const {W} = soundData()
      const read = s => SoundSearch.resolve(s, W)
      const summary = r => JSON.stringify(r.rows.map(x => [x.word, x.type, x.strength, x.score]))
      const words = "orange purple silver month wolf rhythm world love forget memory beautiful everything yesterday impossible butterfly underground"
      for (const word of [...words.split(" "), "don't", "read", "my friends", "cause and effect", "all in"]) {
        const quoted = "‘" + word + "’"
        if (JSON.stringify(read(quoted)) !== JSON.stringify(read(word)))
          throw Error("Changed pronunciation for " + quoted)
        if (summary(await SoundSearch.run(quoted)) !== summary(await SoundSearch.run(word)))
          throw Error("Changed ranking for " + quoted)
      }
      for (const [input, token] of [["'night'", "night"], ["he said ‘don’t’", "don't"],
          ["’cause", "'cause"], ["tell ’em", "'em"], ["’til", "'til"],
          ["walkin’", "walkin'"], ["‘singin’", "singin'"], ["dogs’", "dogs'"]]) {
        const r = read(input)
        if (r.last !== token || r.missing.length || !r.variants.length)
          throw Error("Lost lyric pronunciation for " + input)
      }
      const rock = read("rock ’n’ roll")
      if (rock.missing.length || rock.tokens[1] !== "'n") throw Error("Missing middle syllable")
      const lines = await SoundSearch.run("night", {kind:"My lyric lines", lyrics:"I said ‘light’"})
      if (!lines.rows.some(x => x.word === "I said ‘light’")) throw Error("Lost original line")
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_spoken_numbers_in_lyrics_offline(browser, site_url, engine, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.context.set_offline(True)
    page.click("#t-pad")
    song = "[Verse 2]\nWait till 8\nI am late\n21\nThe sun\n007\nHeaven"
    page.fill("#pad", song)
    expect(page.locator("#scheme")).to_have_text("Scheme AABBCC", timeout=10000)
    expect(page.locator("#padLines .syl")).to_have_text(["3", "3", "3", "2", "6", "2"])
    expect(page.locator("#pad")).to_have_value(song)
    assert page.evaluate("key=>localStorage.getItem(key)", "phone-rhymer-pad" if scope else "rhymer-pad") == song

    examples = {
        "3.14": "three point one four", "2026": "two thousand twenty six",
        "1,234": "one thousand two hundred thirty four",
        "Wait for 3.14": "Wait for three point one four",
        "0": "zero", "007": "zero zero seven", "21": "twenty one",
        "1,008": "one thousand eight", "3.05": "three point zero five",
        "1,200.50": "one thousand two hundred point five zero",
        "1002003004": "one billion two million three thousand four",
        "1234567890123": "one two three four five six seven eight nine zero one two three",
    }
    result = page.evaluate("""async ([song, examples]) => {
      const analyze = async text => (await fetch('api/analyze',
        {method:'POST', body:JSON.stringify({text})})).json()
      const {W} = soundData()
      const resolve = s => SoundSearch.resolve(s, W)
      for (const [input, spoken] of Object.entries(examples)) {
        const line = (await analyze(input)).lines[0]
        const reference = (await analyze(spoken)).lines[0]
        if (line.text !== input || JSON.stringify({...line, text: spoken}) !== JSON.stringify(reference)
            || JSON.stringify(resolve(input)) !== JSON.stringify(resolve(spoken)))
          throw Error('Reading mismatch for ' + input)
      }
      const found = await SoundSearch.run("3.14")
      const normal = await SoundSearch.run("three point one four")
      if (!found.rows.length || JSON.stringify(found.rows) !== JSON.stringify(normal.rows))
        throw Error("Numeric search did not match spoken form")
      const helper = await (await fetch('api/line?prev=Wait+till+8')).json()
      return [await analyze(song), helper.end_word, helper.target_syllables]
    }""", [song, examples])
    assert result == [engine.analyze(song), "eight", 3]
    for digits, spoken in examples.items():
        line = engine.analyze(digits)["lines"][0]
        assert line["text"] == digits
        assert dict(line, text=spoken) == engine.analyze(spoken)["lines"][0]
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_held_notes_and_alternate_words_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True, is_mobile=True)
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.fill("#q", "goooo")
    page.press("#q", "Enter")
    expect(page.locator("#status")).to_contain_text("Read as go")
    page.get_by_role("button", name="Read as goo", exact=True).tap(timeout=5000)
    expect(page.locator("#readAs")).to_have_value("goo")
    expect(page.locator("#q")).to_have_value("goooo")
    page.get_by_role("button", name="Read as go", exact=True).tap(timeout=5000)
    expect(page.locator("#readAs")).to_have_value("go")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("""async () => {
      const read = s => SoundSearch.resolve(s, soundData().W)
      const rows = async (s,o) => JSON.stringify((await SoundSearch.run(s,o)).rows.map(
        x => [x.word, x.type, x.strength, x.score]))
      for (const [held, plain] of Object.entries({
        goooo:"go", soooo:"so", kiiiiss:"kiss", stiiiill:"still", baaaack:"back",
        faaaall:"fall", freedoooom:"freedom", goooodbyeee:"goodbye", feeeel:"feel",
        "I will faaaall":"I will fall", "kiiiiss meeee":"kiss me"
      })) {
        const r = read(held)
        if (!r.informal || r.reading !== plain || !r.variants.length ||
            JSON.stringify(r.variants) !== JSON.stringify(read(plain).variants) ||
            await rows(held) !== await rows(plain)) throw Error("Held note: "+held)
      }
      for (const [held, choice] of [["goooo","goo"], ["meeeet","met"], ["looose","loose"]]) {
        if (!read(held).heldChoices?.includes(choice) ||
            await rows(held,{readAs:choice}) !== await rows(choice)) throw Error("Choice: "+held)
      }
      if (read("aaa").last !== "aaa" || read("loooove zzzxxzz").variants.length)
        throw Error("Changed dictionary spelling or invented a reading")
      if (read("aaabbb".repeat(5000)).variants.length) throw Error("Unknown long word")
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_held_notes_in_lyrics_offline(browser, site_url, engine, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    song = "I will faaaall\nDown the wall\nSay goooodbyeee\nTouch the sky\nLet it goooo\nFalling snow"
    page.click("#t-pad")
    page.fill("#pad", song)
    expect(page.locator("#scheme")).to_have_text("Scheme AABBCC", timeout=10000)
    expect(page.locator("#padLines .syl")).to_have_text(["3"] * 6)
    expect(page.locator("#padLines .endw")).to_have_text(["fall", "wall", "goodbye", "sky", "go", "snow"])
    expect(page.locator("#pad")).to_have_value(song)
    assert page.evaluate("key=>localStorage.getItem(key)", "phone-rhymer-pad" if scope else "rhymer-pad") == song

    text = song + "\n\nStill stiiiill, kiiiiss this\nI’m freeeedoooom\nAAA\nzzzzxyq"
    analysis, helper = page.evaluate("""async text => {
      const post = async (path, body) => (await fetch('api/'+path, {
        method:'POST', body:JSON.stringify(body)
      })).json()
      const result = await post('analyze', {text})
      const helper = await (await fetch('api/line?prev=Say+goooodbyeee')).json()
      const rank = (line, lines) => post('rank_lines', {line, lines})
      const held = await rank('Say goooodbyeee', ['Touch the skyyyy', 'I wonder why'])
      const plain = await rank('Say goodbye', ['Touch the sky', 'I wonder why'])
      const scores = r => r.lines.map(x => [x.end, x.score, x.tier])
      if (!held.lines.length || JSON.stringify(scores(held)) !== JSON.stringify(scores(plain)))
        throw Error("Ranked endings differ")
      return [result, helper]
    }""", text)
    assert analysis == engine.analyze(text)
    assert analysis["lines"][2]["words"][-1]["word"] == "goooodbyeee"
    assert analysis["lines"][-1]["words"][0]["known"] is False
    assert helper["target_syllables"] == 3 and helper["end_word"] == "goodbye"
    assert helper["prev"]["text"] == "Say goooodbyeee"
    page.close()


def test_repeated_endings_beyond_first_window(browser, site_url):
    page = browser.new_page(viewport={"width": 360, "height": 800})
    page.goto(site_url + "?w=underground")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    first = page.locator("#results .w").evaluate_all(
        "nodes => nodes.slice(0,10).map(n=>n.dataset.w)"
    )
    assert first[0] == "come around"
    assert {"common ground", "safe and sound"} <= set(first)
    assert len({word.split()[-1] for word in first}) >= 7
    page.evaluate("""async () => {
      const run = async sort => (await SoundSearch.run('underground', {sort})).rows;
      const best = await run('score'), ranked = await run('strength');
      const inventory = new Map(best.map(x => [x.word, x.strength]));
      if (inventory.size !== best.length || best.length !== ranked.length ||
          ranked.some(x => inventory.get(x.word) !== x.strength))
        throw Error('Lost, duplicated or rescored a match');
      if (ranked[1].word !== best[10].word || ranked[2].word !== best[11].word)
        throw Error('Displaced phrases lost their relative order');
      if (best.slice(0,10).some(x => x.strength !== ranked[0].strength || x.m < ranked[0].m))
        throw Error('Promoted a weaker rhyme');
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_offline_copy_retries_and_denial(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(site_url + scope + "?w=forget")
    button = page.locator('#results .w[data-w="regret"] + .duplicate')
    expect(button).to_be_visible(timeout=30000)
    page.context.set_offline(True)
    page.evaluate("""() => {
      window.copies = [];
      Object.defineProperty(navigator, 'clipboard', {configurable:true, value:{
        writeText: async text => window.copies.push(text)
      }});
    }""")
    button.tap()
    button.tap()
    notice = page.locator("#copyStatus")
    expect(notice).to_have_attribute("role", "status")
    expect(notice).to_have_text("Copied")
    expect(notice).to_be_empty()
    expect(button.locator("svg")).to_be_visible()
    assert page.evaluate("copies") == ["regret", "regret"]

    page.evaluate("""() => {
      navigator.clipboard.writeText = async () => {throw new DOMException('Denied','NotAllowedError')};
      document.execCommand = cmd => {
        if (cmd !== 'copy') return false;
        copies.push(getSelection().toString());
        return true;
      };
    }""")
    button.tap()
    expect(notice).to_have_text("Copied")
    assert page.evaluate("copies.at(2)") == "regret"
    assert page.evaluate("getSelection().toString()") == ""

    page.locator('#results .star[data-save="regret"]').tap()
    page.locator("#t-pad").tap()
    page.fill("#pad", "Original lyrics")
    page.locator("#padBankBox summary").tap()
    page.evaluate("() => {Object.defineProperty(navigator,'clipboard',{value:undefined}); document.execCommand = () => false}")
    page.locator("#padBank .bcopy").tap()
    expect(notice).to_contain_text("Copy blocked")
    assert page.evaluate("getSelection().toString()") == "regret"
    expect(page.locator("#pad")).to_have_value("Original lyrics")
    assert not errors
    page.close()


def test_offline_pad_edit_history(browser, site_url):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.locator("#t-pad").tap()
    pad = page.locator("#pad")
    undo = page.get_by_role("button", name="Undo edit", exact=True)
    redo = page.get_by_role("button", name="Redo edit", exact=True)
    expect(undo).to_be_disabled()
    expect(redo).to_be_disabled()
    original = "Original night\nMorning light"
    pad.fill(original)
    pad.evaluate("p => p.setSelectionRange(0,8)")
    page.keyboard.insert_text("Another")
    changed = "Another night\nMorning light"
    expect(pad).to_have_value(changed)
    page.keyboard.type(" new")
    undo.tap()
    expect(pad).to_have_value(changed)
    undo.tap()
    expect(pad).to_have_value(original)
    assert pad.evaluate("p => [p.selectionStart,p.selectionEnd]") == [0, 8]
    assert page.evaluate("localStorage.getItem('rhymer-pad')") == original
    expect(page.locator("#scheme")).to_contain_text("AA")
    redo.tap()
    expect(pad).to_have_value(changed)
    redo.tap()
    expect(pad).to_have_value("Another new night\nMorning light")
    expect(redo).to_be_disabled()
    undo.tap()
    page.locator("#tagRow button").first.tap()
    expect(redo).to_be_disabled()
    undo.tap()
    expect(pad).to_have_value(changed)
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator("#padClear").tap()
    expect(pad).to_have_value("")
    undo.tap()
    expect(pad).to_have_value(changed)
    assert page.evaluate("localStorage.getItem('rhymer-pad')") == changed
    for width in (320, 360, 640, 768):
        page.set_viewport_size({"width": width, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_indexed_initial_sounds_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800})
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.evaluate("""async () => {
      const run = async (q, accent = "", focus = "Beginning") =>
        (await SoundSearch.run(q, {accent, focus})).rows;
      for (const [q, accent, word] of [
        ["in", "PinPen", "end"], ["art", "Merged", "all"], ["up", "North", "usher"]
      ]) {
        const rows = await run(q, accent);
        if (!rows.some(x => x.word === word && x.regional))
          throw Error("Missing adjusted initial: " + word);
        if ((await run(q)).some(x => x.word === word) !== (accent === "North"))
          throw Error("Accent leaked into default results: " + word);
        if (rows.some(x => x.word === "egg" && accent === "PinPen"))
          throw Error("Applied nasal merger outside its context");
      }
      const data = soundData(), original = window.soundData;
      let visits = 0;
      try {
        window.soundData = () => ({...data, strip(p) { visits++; return data.strip(p) }});
        const words = await run("street", "", "Alliteration");
        if (!words.some(x => x.word === "strong") || words.some(x => x.word === "sing"))
          throw Error("Lost the initial consonant cluster");
        if (visits >= data.W.words.length / 2) throw Error("Repeated full dictionary scan");
      } finally {
        window.soundData = original;
      }
    }""")
    page.close()


def test_sound_filter_and_sort_matrix(browser, site_url):
    page = browser.new_page(viewport={"width": 360, "height": 800})
    page.goto(site_url + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    checks = page.evaluate("""
      async () => {
        const { strip, tail, isV } = soundData();
        const status = {};
        const meter = (x) => SoundSearch.stress(x.raw).replaceAll("2", "1");
        for (const [opt, check] of [
          [{ syl: "2" }, (x) => x.syl === 2],
          [{ start: "S" }, (x) => strip(x.raw[0]) === "S"],
          [{ end: "T" }, (x) => strip(x.raw.at(-1)) === "T"],
          [{ stress: "1" }, (x) => meter(x).endsWith("1")],
          [{ cadence: true }, (x) => meter(x) === "01"],
          [{ freq: 3 }, (x) => x.record.freq >= 3],
          [{ rare: true }, (x) => x.record.freq < 3],
          [{ kind: "Words" }, (x) => !x.word.includes(" ")],
          [{ pos: "n" }, (x) => x.record.pos.includes("n")],
          [{ match: 2 }, (x) => x.m >= 2],
          ...["1", "2", "3"].map((n) => [
            { endingSize: n },
            (x) => tail(x.raw).filter(isV).length === +n,
          ]),
          ...["Assonance", "Consonance", "Embedded"].map((focus) => [
            { focus },
            (x) => x.type === focus,
          ]),
          ...["alpha", "syllables", "freq", "strength"].map((sort) => [
            { sort },
            (x, i, a) =>
              !i ||
              {
                alpha: a[i - 1].word.localeCompare(x.word) <= 0,
                syllables: a[i - 1].syl <= x.syl,
                freq: a[i - 1].record.freq >= x.record.freq,
                strength: a[i - 1].strength >= x.strength,
              }[sort],
          ]),
        ]) {
          let q =
            opt.endingSize === "2"
              ? "river"
              : opt.endingSize === "3"
                ? "beautiful"
                : opt.focus === "Embedded"
                  ? "cat"
                  : opt.match
                    ? "river"
                    : "forget";
          let rows = (await SoundSearch.run(q, opt)).rows;
          status[JSON.stringify(opt)] = [rows.length, rows.every(check)];
        }
        return status;
      }
    """)
    for option, (count, valid) in checks.items():
        assert count > 0, option
        assert valid, option
    page.close()


def test_directive_syllables_and_rhyme_classes(browser, site_url):
    page = browser.new_page(viewport={"width": 360, "height": 800})
    page.goto(site_url + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.evaluate("""async () => {
      const rows = (await SoundSearch.run("forget")).rows;
      for (const [word, count] of Object.entries({
        regret: 2, upset: 2, debt: 1, cigarette: 3, silhouette: 3, "better yet": 3
      })) {
        if (!rows.some(x => x.word === word && x.syl === count))
          throw Error("Missing word or wrong syllable count for " + word);
      }
      for (const [query, classification, expected] of [
        ["night", "Identical", "knight"],
        ["light", "Family", "type"],
        ["river", "Slant", "fisher"],
        ["forget", "Perfect", "regret"]
      ]) {
        const result = await SoundSearch.run(query, { range: 100, classification });
        if (!result.rows.some(x => x.word === expected) ||
            result.rows.some(x => x.type !== classification))
          throw Error("Unexpected classification for " + query + " / " + expected);
      }
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_multisyllable_phrase_vowels_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=never%20met")
    status = page.locator("#status")
    expect(status).to_have_attribute("data-state", "done", timeout=30000)
    page.evaluate("navigator.serviceWorker.ready")
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.context.set_offline(True)
    page.locator("#filters summary").tap()
    page.select_option("#match", "2")
    expect(status).to_have_attribute("data-state", "empty")
    page.select_option("#match", "v3")
    expect(status).to_contain_text("Last 3 vowels match")
    word = page.locator('#results .w[data-w="better yet"]')
    word.tap()
    expect(page.locator("#results .info").first).to_contain_text(
        "3 matching ending vowels (EH ER EH)"
    )
    page.reload()
    expect(status).to_contain_text("Last 3 vowels match", timeout=30000)
    expect(page.locator("#match")).to_have_value("v3")
    expect(word).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("""async () => {
      const vowels = phones => phones.filter(p => /[012]$/.test(p)).map(p => p.slice(0,-1));
      for (const [q, expected] of [
        ["never met", "better yet"], ["better yet", "never met"],
        ["light blue", "shine through"], ["my mind", "fly blind"],
        ["in sight", "delight"], ["walking through the falling snow", "below"],
        ["never forget", "better yet"], ["over time", "overtime"],
        ["out of sight", "tonight"], ["hold me tight", "green light"],
        ["broken heart", "grow apart"], ["on my own", "twilight zone"]
      ]) {
        const run = async match => (await SoundSearch.run(q, {match})).rows;
        const pairs = await run("v2"), triples = await run("v3");
        if (!pairs.some(x => x.word === expected)) throw Error(q + " missing " + expected);
        for (const x of [...pairs, ...triples]) {
          const a = vowels(x.adjustedQuery), b = vowels(x.adjustedWord);
          const n = triples.includes(x) ? 3 : 2;
          if (Math.min(a.length,b.length) < n ||
              a.slice(-n).join(" ") !== b.slice(-n).join(" "))
            throw Error(q + " wrong vowel sequence for " + x.word);
        }
        for (const n of [2,3]) {
          const strict = await run(String(n));
          if (strict.some(x => x.m < n)) throw Error(q + " weakened strict threshold");
        }
      }
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_multisyllable_personal_lines_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800})
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.evaluate(r"""async () => {
      const lyrics = "I need a pin\nWe need a pin\nThe night is gold\nMy love is true";
      const run = (q, accent = "", match = "v2") =>
        SoundSearch.run(q, {accent, match, kind: "My lyric lines", lyrics});
      for (const q of ["never fogret", "a promise I fogret"]) {
        const typo = await run(q);
        if (typo.rows.length || !typo.spelling?.includes("forget"))
          throw Error("Expected correction without an invented ending for " + q);
      }
      if ((await run("I need a pen")).rows.length)
        throw Error("Unrequested accent adjustment");
      const adjusted = await run("I need a pen", "PinPen", "v3");
      if (adjusted.rows.length !== 2 || adjusted.rows.some(x => !x.regional) ||
          !adjusted.rows.some(x => x.word === "We need a pin" && x.shared === 3))
        throw Error("Incorrect nasal vowel merger across a lyric");
      for (const [query, expected, n] of [
        ["the night is cold", "The night is gold", 4],
        ["the sky is blue", "My love is true", 2]
      ]) {
        const {rows} = await run(query);
        if (rows.length !== 1 || rows[0].word !== expected || rows[0].shared !== n)
          throw Error("Unexpected personal line for " + query);
      }
      if ((await run("the sky is blue", "", "v3")).rows.length)
        throw Error("Two ending vowels passed a three-vowel minimum");
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_stress_and_vowelless_details_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=the")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)

    def search(word):
        page.fill("#q", word)
        page.press("#q", "Enter")
        expect(page.locator("#status strong")).to_have_text(word)

    def details(word):
        page.locator(f'#results .w[data-w="{word}"]').tap(timeout=5000)
        return page.locator("#results .info").first.inner_text()

    weak = details("be")
    assert "Unstressed ending" in weak and "masculine" not in weak
    assert weak.index("IY0") < weak.index("Other readings") < weak.index("IY1")
    search("river")
    assert "strong · weak · feminine · double" in details("liver")
    search("night")
    assert "strong · masculine" in details("light")
    search("hm")
    page.locator("#filters summary").tap()
    page.select_option("#focusSound", "Assonance")
    expect(page.locator("#status")).to_contain_text("Assonance needs a vowel")
    expect(page.locator("#empty")).to_contain_text("Consonance")
    search("fs")
    expect(page.locator("#status")).not_to_contain_text("No vowel")
    page.select_option("#pron", "0")
    expect(page.locator("#status")).to_contain_text("Assonance needs a vowel")
    page.select_option("#pron", "1")
    expect(page.locator("#status")).not_to_contain_text("No vowel")
    page.evaluate("""async () => {
      const run = async (q, opts) => (await SoundSearch.run(q, opts)).rows;
      const { W } = soundData();
      const count = [];
      for (const word of W.words) {
        for (const [i, ph] of W.info.get(word).prons.entries()) {
          if (ph.some(x => /[012]$/.test(x))) continue;
          count.push(word);
          const opts = {pron: String(i)};
          if ((await run(word, {...opts, focus: "Assonance"})).length)
            throw Error("False assonance for " + word);
          if ((await run(word, opts)).some(x => x.strength === 100))
            throw Error("False perfect rhyme for " + word);
        }
      }
      if (count.length < 14) throw Error("Missing consonant-only fixtures");
      const weak = {classification: "Unstressed ending"};
      for (const range of [15, 16, 100]) {
        const rows = await run("the", {...weak, range});
        if (rows.some(x => x.type !== weak.classification || x.strength === 100) ||
            rows.some(x => x.word === "be") !== (range >= 16))
          throw Error("Reduced reading threshold " + range);
      }
      for (const stress of ["1", "10", "0"]) {
        const rows = await run(stress === "1" ? "night" : "river", {stress});
        if (!rows.length || rows.some(x =>
          !SoundSearch.stress(x.raw).replaceAll("2","1").endsWith(stress)))
          throw Error("Incorrect ending stress " + stress);
      }
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_compound_rhyme_boundaries_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=a%20loan")
    status = page.locator("#status")
    expect(status).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.locator("#filters summary").tap()
    page.select_option("#classification", "Cross-word")
    expect(status).to_contain_text("span words in your search")
    page.locator('#results .w[data-w="alone"]').tap(timeout=5000)
    expect(page.locator("#results .info").first).to_contain_text(
        "2 syllables match across words in your search"
    )
    page.select_option("#classification", "Compound")
    expect(status).to_contain_text("span words in either reading")
    expect(page.locator('#results .w[data-w="alone"]')).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("""async () => {
      const run = async (query, opts) => (await SoundSearch.run(query, opts)).rows;
      const cases = [
        ["ice cream", "I scream", true, true],
        ["great ape", "gray tape", true, true],
        ["a board", "aboard", true, false],
        ["all ready", "already", true, false],
        ["a part", "apart", true, false],
        ["apart", "a part", false, true],
        ["alone", "a loan", false, true],
        ["mistake", "miss take", false, true],
        ["night", "knight", false, false],
        ["river", "liver", false, false],
        ["never met", "better yet", false, false],
        ["a notion", "an ocean", false, false],
        ["my prayer", "the player", false, false],
        ["the player", "my prayer", false, false],
      ];
      for (const [q, lyrics, cross, mosaic] of cases) {
        const opts = {kind: "My lyric lines", lyrics};
        const [base] = await run(q, opts);
        if (!base || base.crossWord !== cross || base.mosaic !== mosaic)
          throw Error("Incorrect span for " + q);
        for (const [classification, expected] of [
          ["Compound", cross || mosaic], ["Mosaic", mosaic], ["Cross-word", cross],
          ["Identical", base.type === "Identical"]
        ]) {
          const rows = await run(q, {...opts, classification});
          if (rows.length !== Number(expected) || rows.some(x =>
              x.type !== classification || x.score !== base.score || x.word !== lyrics))
            throw Error(q + " / " + lyrics + " under " + classification);
        }
      }
      const phrases = await run("away", {kind:"Phrases", classification:"Mosaic"});
      if (!phrases.some(x => x.word === "by the way")) throw Error("Expression boundary");
      const opts = {kind:"My lyric lines", lyrics:"alone", classification:"Cross-word"};
      if (!(await run("sound", {...opts, readAs:"a loan"})).length ||
          (await run("a sound", {...opts, readAs:"alone"})).length)
        throw Error("Used spelling instead of performed boundary");
    }""")
    page.close()


def test_search_profanity_preference_offline(browser, site_url):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + "?w=grass")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.locator("#filters summary").tap()
    query = page.locator("#q")
    for clean in (False, True, False):
        page.locator("#clean").set_checked(clean)
        query.fill("dic")
        expect(page.locator('#sug [data-w="dictionary"]')).to_be_visible()
        expect(page.locator('#sug [data-w="dick"]')).to_have_count(int(not clean))
        query.fill("fuk")
        query.press("Enter")
        expect(page.locator('#results [data-search="fun"]')).to_be_visible()
        expect(page.locator('#results [data-search="fuck"]')).to_have_count(int(not clean))
        expect(query).to_have_value("fuk")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("""async () => {
      const cases = [
        ["grass", ["ass", "hard-ass", "no-good ass"], ["class", "glass", "first-class"]],
        ["hit", ["horseshit"], ["cockpit"]],
        ["head", ["dickhead"], ["bed"]],
        ["luck", ["fuck"], ["duck"]]
      ];
      for (const [q, hidden, kept] of cases) {
        const run = async clean => (await SoundSearch.run(q, {range:50, clean})).rows.map(r=>r.word);
        const all = await run(false), filtered = await run(true);
        for (const word of hidden)
          if (!all.includes(word) || filtered.includes(word)) throw Error("Leak or missing control " + word);
        for (const word of kept)
          if (!filtered.includes(word)) throw Error("Overfiltered " + word);
      }
      for (const word of ["DICKHEADS", "horseshit!", "wankers", "ass's", "motherfucker"])
        if (!SoundSearch.hasProfanity(word)) throw Error(word);
      for (const word of ["cocktails", "swank", "Dickens", "assume", "pussycat", "grass"])
        if (SoundSearch.hasProfanity(word)) throw Error(word);
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_partial_vowel_echoes_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=warmongering")
    expect(page.locator("#exploreSounds")).to_be_visible(timeout=30000)
    page.context.set_offline(True)
    page.locator("#exploreSounds").tap()
    button = page.get_by_role("button", name="Try vowel echoes")
    expect(button).to_be_visible()
    expect(page.locator("#results .w")).to_have_count(0)
    button.tap()
    expect(page.locator("#status")).to_contain_text("Stress can differ")
    expect(page.locator("#focusSound")).to_have_value("Vowel echoes")
    expect(page.locator('#results [data-tier="perfect"]')).to_have_count(0)
    page.locator('#results .w[data-w="lingering"]').tap(timeout=5000)
    expect(page.locator("#results .info").first).to_contain_text("matching ending vowels")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("""async () => {
      const echoes = async (q, opts={}) =>
        (await SoundSearch.run(q, {focus:"Vowel echoes", ...opts})).rows;
      const signature = phones => {
        const vowels = phones.filter(x => /[012]$/.test(x));
        return vowels.slice(-2).map(x=>x.slice(0,-1)).join("/") + ":" +
          phones.slice(phones.lastIndexOf(vowels.at(-1))+1).join("/");
      };
      for (const q of ["unwaveringly", "sorrowfully", "mushrooming", "intuitively",
                       "cumulatively", "warmongering", "caterwauling", "porterages"]) {
        if ((await SoundSearch.run(q, {range:100})).rows.length) throw Error("Recheck baseline " + q);
        const rows = await echoes(q);
        if (!rows.length || new Set(rows.map(x=>x.word)).size !== rows.length ||
            rows.some(x=>x.type !== "Vowel echo" || x.strength >= 100 || x.shared < 2 ||
              signature(x.adjustedQuery) !== signature(x.adjustedWord))) throw Error(q);
      }
      for (const q of ["hm","love"])
        if ((await echoes(q)).length) throw Error("Insufficient vowels " + q);
      const own = await echoes("warmongering", {
        kind:"My lyric lines", lyrics:"still lingering\\nperfect\\nservice"
      });
      if (own.length !== 1 || own[0].word !== "still lingering") throw Error("Lyric endings");
      for (const accent of ["", "Nonrhotic", ""]) {
        const rows = await echoes("warmongering", {accent, kind:"Words"});
        if (!rows.some(x=>x.word === "lingering") || rows.some(x=>
            signature(x.adjustedQuery) !== signature(x.adjustedWord))) throw Error("Accent index");
      }
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_echo_accent_switching_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=running")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.evaluate("""async () => {
      const run = async (q, accent, kind) =>
        (await SoundSearch.run(q, {focus:"Vowel echoes", accent, kind})).rows.map(x=>x.word);
      for (const [accent, q, expected] of [
        ["Nonrhotic", "warmongering", "make interesting"],
        ["North", "running", "looking"],
        ["PinPen", "ending", "has left the building"],
        ["Merged", "falling", "calling"],
        ["Sung", "running", "run in"],
        ["Cluster", "behind", "design"],
      ]) {
        const kind = expected.includes(" ") ? "Phrases" : "Words";
        const plain = await run(q, "", kind);
        const adjusted = await run(q, accent, kind);
        const restored = await run(q, "", kind);
        if (plain.includes(expected) || !adjusted.includes(expected) ||
            adjusted.length !== new Set(adjusted).size ||
            JSON.stringify(plain) !== JSON.stringify(restored))
          throw Error("Vowel echo accent switch " + accent);
      }
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_collection_recovery_offline(browser, site_url, scope):
    key = "phone-song-collections" if scope else "song-collections"
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.locator("#results .star").first.tap()
    page.locator("#bankBox summary").tap()
    name = "A" * 64
    page.fill("#collection", name)
    store = page.locator("#store")
    undo = page.locator("#undoCollection")
    saved = page.locator("#collections button")
    store.tap()
    expect(undo).to_have_text("Undo collection save")
    expect(saved).to_contain_text("(1)")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    undo.tap()
    expect(saved).to_have_count(0)
    expect(undo).to_have_text("Redo collection save")
    undo.tap()
    page.locator("#bankList .star").tap()
    expect(page.locator("#bankCount")).to_have_text("0")
    page.once("dialog", lambda dialog: dialog.dismiss())
    store.tap()
    expect(saved).to_contain_text("(1)")
    page.once("dialog", lambda dialog: dialog.accept())
    store.tap()
    expect(saved).to_contain_text("(0)")
    undo.tap()
    expect(saved).to_contain_text("(1)")
    expect(page.locator("#bankCount")).to_have_text("0")
    saved.tap()
    expect(page.locator("#bankCount")).to_have_text("1")
    page.locator("#undoSave").tap()
    expect(page.locator("#bankCount")).to_have_text("0")
    page.locator("#undoSave").tap()
    expect(page.locator("#bankCount")).to_have_text("1")
    page.evaluate("""key => {
      const lists = JSON.parse(localStorage.getItem(key));
      lists.push(['Other', []]);
      localStorage.setItem(key, JSON.stringify(lists));
    }""", key)
    undo.tap()
    expect(saved).to_have_count(2)
    expect(saved.last).to_contain_text("Other")
    page.evaluate("""key => {
      const lists = JSON.parse(localStorage.getItem(key));
      lists[0][1] = [{text:'updated'}];
      localStorage.setItem(key, JSON.stringify(lists));
    }""", key)
    undo.tap()
    expect(page.locator("#collectionStatus")).to_contain_text("changed elsewhere")
    saved.first.tap()
    expect(page.locator("#bankList .banktxt")).to_have_text("updated")
    page.evaluate("key=>localStorage.setItem(key, '[null]')",key)
    store.tap()
    expect(page.locator("#collectionStatus")).to_contain_text("left untouched")
    assert page.evaluate("key=>localStorage.getItem(key)",key) == "[null]"
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_common_sort_and_ranking_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.get_by_role("button", name="30 common rhymes").tap()
    words = page.locator("#results .w")
    expect(words).to_have_count(30)
    page.locator("#filters summary").tap()
    selection = None
    for order in ["alpha", "syllables", "freq", "strength", "length", "score"]:
        page.select_option("#sort", order)
        expect(words).to_have_count(30)
        visible = words.evaluate_all("els => els.map(el => el.dataset.w)")
        if selection is None:
            selection = sorted(visible)
        assert sorted(visible) == selection
        assert page.evaluate("""async ([words, sort]) => {
          const all = (await SoundSearch.run("forget", {kind:"Words", sort})).rows;
          return JSON.stringify(all.map(x=>x.word).filter(w=>words.includes(w))) ===
            JSON.stringify(words);
        }""", [visible, order]), order
        assert list(map(int, page.locator("#results .rhyme-rank").all_text_contents())) == list(range(1, 31))
    page.locator('#results .w[data-w="regret"]').tap()
    info = page.locator("#results .info")
    expect(info.locator("details").filter(has_text="How this ranks")).to_have_attribute("open", "")
    expect(info.get_by_text("Best match points", exact=False)).to_be_visible()
    expect(info).to_contain_text("Same stress pattern +3")
    expect(info).to_contain_text("Sound strength +100")
    expect(info).to_contain_text("Best match points")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("""async () => {
      const run = async (q, opts) => (await SoundSearch.run(q, opts)).rows;
      const targets = ["regret","upset","cigarette","silhouette","internet","better yet",
        "never met","place your bet","heavy debt","breaking a sweat","something i said"];
      const rows = await run("forget", {range:100});
      const hits = rows.filter(x=>targets.includes(x.word));
      if (hits.length !== 11 || hits.slice(0,9).some(x=>x.strength !== 100) ||
          hits.slice(9).some(x=>x.strength === 100)) throw Error("Ending strength");
      const base = (await run("light", {})).find(x=>x.word==="night");
      const rock = (await run("light", {genre:"Rock"})).find(x=>x.word==="night");
      if (rock.score !== base.score + 3 || rock.strength !== base.strength)
        throw Error("Vocabulary changed sound strength or lost bonus");
      for (const x of [...rows, rock, ...await run("warmongering",
          {focus:"Vowel echoes", accent:"Nonrhotic"})]) {
        const total = SoundSearch.ranking(x).reduce((sum,[,n])=>sum+n,0);
        if (Math.abs(total-x.score)>1e-8) throw Error("Point mismatch " + x.word);
      }
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_genre_ranking_preserves_rhyme_inventory_offline(browser, site_url, scope):
    with browser.new_context(viewport={"width": 320, "height": 780}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + scope + "?w=rain")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status strong")).to_have_text("rain", timeout=30000)
        context.set_offline(True)
        page.tap("#filters summary")
        genre = page.get_by_role("combobox", name="Musical genre", exact=True)
        genre.select_option("Bluegrass")
        expect(page.locator("#status")).to_contain_text("Bluegrass vocabulary favored")
        page.locator('#results [data-w="train"]').tap()
        expect(page.locator("#results .info")).to_contain_text("Bluegrass vocabulary · train (+3 points)")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.reload()
        expect(page.locator("#results .info")).to_contain_text("Bluegrass vocabulary · train", timeout=30000)
        expect(genre).to_have_value("Bluegrass")
        page.evaluate("""async () => {
            const fixtures = {
                Rap: ["snow", "flow"], Country: ["load", "road"], Rock: ["light", "night"],
                Folk: ["soon", "moon"], Bluegrass: ["rain", "train"], Blues: ["train", "pain"],
                Metal: ["feel", "steel"], Pop: ["dove", "love"], Reggae: ["fun", "sun"],
                Soul: ["part", "heart"]
            };
            const choices = Array.from(document.querySelector('#genre').options, o => o.value);
            if (choices.join() !== ["Any", ...Object.keys(fixtures)].join()) throw Error("Genre list");
            for (const [genre, [query, target]] of Object.entries(fixtures)) {
                const search = async genre => (await SoundSearch.run(query, {genre, kind:"Words", range:0})).rows;
                const base = new Map((await search("Any")).map(x => [x.word, x]));
                const ranked = await search(genre);
                if (base.size !== ranked.length || !ranked.some(x => x.genreWord === target))
                    throw Error(genre + " missing " + target);
                for (const row of ranked) {
                    const old = base.get(row.word);
                    if (!old || old.genreWord || old.type !== row.type || old.strength !== row.strength ||
                        Math.abs(row.score - old.score - (row.genreWord ? 3 : 0)) > 1e-8)
                        throw Error(genre + " changed " + row.word);
                }
            }
        }""")
        page.locator("#resetSound").tap()
        expect(genre).to_have_value("Any")
        expect(page.locator("#status")).not_to_contain_text("vocabulary favored")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reduced_stress_shift_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=can")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.locator("#filters summary").tap()
    page.select_option("#pron", "1")
    page.select_option("#classification", "Stress shift")
    page.locator('#results .w[data-w="fun"]').tap(timeout=5000)
    info = page.locator("#results .info").first
    expect(info).to_contain_text("55/100")
    expect(info).to_contain_text("extra stress on a weak vowel")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("""async () => {
      const find = async (q, word, range, opts={}) =>
        (await SoundSearch.run(q, {range, ...opts})).rows.find(x => x.word === word);
      for (const [a,b] of [["can","fun"],["and","fund"],["will","skull"],["amateur","leer"]]) {
        for (const [q,word] of [[a,b],[b,a]]) {
          if (await find(q,word,44)) throw Error("Early shift " + q + "/" + word);
          for (const range of [45,100]) {
            const hit = await find(q,word,range);
            if (!hit?.reducedShift || hit.type !== "Stress shift" || hit.strength !== 55)
              throw Error("Reduced shift missing " + q + "/" + word);
          }
        }
      }
      for (const [q,word] of [["forget","internet"],["internet","forget"],
                              ["amphorae","inquiry"],["inquiry","amphorae"]]) {
        const hit = await find(q,word,18);
        if (!hit || hit.strength !== 82 || hit.reducedShift ||
            ![hit.original,hit.raw].every(p=>/[12]/.test(SoundSearch.stress(p))) ||
            await find(q,word,17)) throw Error("Secondary stress " + q + "/" + word);
      }
      const said = await find("forget","something i said",24);
      if (said?.strength !== 89 || said.type !== "Close") throw Error("Coda change");
    }""")
    page.close()


def test_sound_components_contribute_to_strength_and_ranking(browser, site_url):
    with browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + "?w=cat")
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        expect(page.locator("#status strong")).to_have_text("cat", timeout=30000)
        context.set_offline(True)
        report = page.evaluate("""async () => {
            const run = async (term, settings = {}) => (await SoundSearch.run(term, {
                kind: 'Words', range: 100, ...settings
            })).rows;
            const get = (rows, word) => rows.find(row => row.word === word);
            const ending = await run('cat');
            const vowels = await run('cat', {focus: 'Assonance'});
            const consonants = await run('cat', {focus: 'Consonance'});
            const weak = get(await run('can'), 'fun');
            const secondary = get(await run('forget'), 'internet');
            const landing = get(await run('internet'), 'forget');
            const wide = await run('forget', {range: 0});
            const same = get(await run('forget', {range: 0, cadence: true}), 'regret');
            const echoes = get(await run('never met', {focus: 'Vowel echoes', kind: 'Phrases'}), 'better yet');
            const factors = row => Object.fromEntries(SoundSearch.ranking(row));
            return {
                distance: ['hat', 'cap', 'cot'].map(word => get(ending, word)?.strength),
                vowels: ['hat', 'cap', 'cot'].map(word => get(vowels, word)?.strength ?? 0),
                consonants: ['hat', 'cap', 'cot'].map(word => get(consonants, word)?.strength ?? 0),
                weak: [weak.type, weak.strength, factors(weak)['Sound strength']],
                secondary: [secondary.type, secondary.strength, factors(secondary)['Sound strength']],
                landing: [landing.type, landing.strength, factors(landing)['Sound strength']],
                rhythm: [same.strength, factors(same)['Same stress pattern'],
                         get(wide, 'debt').strength, factors(get(wide, 'debt'))['Same stress pattern'] ?? 0,
                         !!get(await run('forget', {range: 0, cadence: true}), 'debt')],
                shared: [echoes.shared, factors(echoes)['Extra matching vowels']],
            };
        }""")
        exact, close, half = report["distance"]
        assert exact == 100 and 48 < close < 100 and half == 48
        assert report["vowels"] == [100, 70, 0]
        assert report["consonants"] == [100, 0, 64]
        assert report["weak"] == ["Stress shift", 55, 55]
        assert report["secondary"] == ["Stress shift", 82, 82]
        assert report["landing"] == ["Secondary stress", 82, 82]
        assert report["rhythm"] == [100, 3, 100, 0, False]
        assert report["shared"][0] >= 2 and report["shared"][1] > 0
        print(f"Component checks: {report}")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_optional_final_emphasis_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=internet")
    status = page.locator("#status")
    expect(status).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.locator("#filters summary").tap()
    toggle = page.locator("#emphasize")
    expect(toggle).not_to_be_checked()
    toggle.tap()
    expect(status).to_contain_text("Final secondary beats favored")
    row = page.locator('#results .w[data-w="cigarette"]')
    expect(row).to_contain_text("Extra emphasis")
    row.tap()
    expect(page.locator("#results .info").first).to_contain_text(
        "Stress the last syllable of your search"
    )
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    toggle.tap()
    expect(status).not_to_contain_text("Final secondary beats favored")
    expect(row).not_to_contain_text("Extra emphasis")
    page.evaluate("""async () => {
      const run = async (q, opts) => (await SoundSearch.run(q, opts)).rows;
      const get = (rows,w) => rows.find(x=>x.word===w);
      for (const [q,w] of [["forget","internet"],["internet","forget"],
                           ["forget","break the internet"],["yesterday","day"]]) {
        const base = get(await run(q,{}), w);
        const hit = get(await run(q,{emphasize:true,range:6}), w);
        if (base?.strength !== 82 || base.emphasized || hit?.strength !== 94 ||
            !hit.emphasized || get(await run(q,{emphasize:true,range:5}), w))
          throw Error("Emphasis threshold " + q + "/" + w);
      }
      const boosted = await run("forget",{emphasize:true});
      const pos = word => boosted.findIndex(x=>x.word===word);
      if (pos("regret") < 0 || pos("regret") >= pos("internet") ||
          pos("internet") >= pos("something i said") ||
          get(boosted,"something i said").strength !== 89)
        throw Error("Performance order");
      const opts = {kind:"My lyric lines", lyrics:"break the internet", emphasize:true};
      if (!(await run("forget",opts))[0]?.emphasized) throw Error("Lyric emphasis");
      for (const [q,w] of [["can","fun"],["amateur","leer"]])
        if (get(await run(q,{emphasize:true,range:45}),w)?.strength !== 55)
          throw Error("Promoted weak vowel");
      const ordinary = await run("forget",{});
      if (get(ordinary,"internet").strength !== 82 ||
          ordinary.indexOf(get(ordinary,"something i said")) >= ordinary.indexOf(get(ordinary,"internet")))
        throw Error("Default order changed");
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_song_boundaries_and_recovery_offline(browser, site_url, scope):
    key = "phone-rhymer-pad" if scope else "rhymer-pad"
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.locator("#t-pad").tap()
    pad = page.locator("#pad")
    stats = page.locator("#padStats")
    song = ("the night is still and bright".ljust(29) + "\n") * 1999
    song += "the light is still and bright".ljust(30)
    assert len(song) == 60000 and len(song.split("\n")) == 2000
    pad.fill(song)
    expect(stats).to_contain_text("2000 lines · 12000 words · 12000 syllables", timeout=30000)
    expect(page.locator("#padLines li")).to_have_count(2000)
    expect(page.locator("#beats")).to_contain_text("night ×1999")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for oversized in [song + "x", "a\n" * 2000]:
        if oversized == song + "x":
            # A writer exceeding the boundary by one character types that
            # character. Do not repeatedly replace sixty thousand identical
            # characters via Playwright's native insertion implementation.
            pad.press("Control+End")
            pad.press("x")
        else:
            pad.fill(oversized)
        expect(stats.get_by_role("alert")).to_contain_text("60,000 characters and 2,000 lines")
        expect(pad).to_have_value(oversized)
        assert page.evaluate("key=>localStorage.getItem(key)",key) == oversized
        expect(page.locator("#padLines li, #internalList li, #swapPick option, #beats .links")).to_have_count(0)
        expect(page.locator("#beats div")).to_be_empty()
        expect(page.locator("#internalCount")).to_have_text("0")
        pad.fill("motion\nocean")
        expect(page.locator("#beats .links")).to_contain_text("2 matching syllables")
        expect(page.locator("#scheme")).to_have_text("Scheme AA")
    pad.fill("never met zzzqx\nnever met")
    expect(stats).to_contain_text("Estimated readings for 1 word")
    expect(page.locator("#beats .links")).to_be_empty()
    pad.fill("zzzqx motion\nocean")
    expect(page.locator("#beats .links")).to_contain_text("2 matching syllables")
    expect(pad).to_have_value("zzzqx motion\nocean")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_estimated_cadence_and_density_offline(browser, site_url, engine, scope):
    page = browser.new_page(viewport={"width": 360, "height": 740}, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    for text, scheme, density, match in [
        ("zzqxnight\nlight", "AB", 0, None),
        ("vlog\nfog", "AB", 0, None),
        ("light\nzzqxnight", "AB", 0, None),
        ("zzqxnight\nzzzqbright", "AB", 0, None),
        ("zzzqwalking\ntalking", "AB", 0, None),
        ("zzqxnight\nzzqxnight", "AA", 0, "repeat"),
        ("night\nlight", "AA", 1, "perfect"),
        ("blue night true zzqxnight light", "A", 0.5, None),
    ]:
        result = page.evaluate("""async text => (await fetch('api/analyze', {
            method:'POST', body:JSON.stringify({text})})).json()""", text)
        assert result == engine.analyze(text), text
        assert (result["scheme"], result["rhyme_density"], result["lines"][-1]["match"]) == (
            scheme, density, match), text
        for line in result["lines"]:
            for word in line["words"]:
                if word["norm"].startswith("zz") or word["norm"]=="vlog":
                    assert not word["known"]
                    assert word["stress"] == "?" * word["syllables"]
                    assert word["syllables"] >= 1
    page.locator("#t-pad").tap()
    page.fill("#pad", "zzqxnight\nlight")
    expect(page.locator("#scheme")).to_have_text("Scheme AB")
    expect(page.locator("#beats")).to_contain_text("? Unknown stress")
    expect(page.locator("#padStats")).to_contain_text("Unknown sounds do not count toward rhyme matches")
    expect(page.locator("#padLines li").first.locator(".let")).to_have_attribute("title","Unverified ending; not grouped by sound")
    expect(page.locator("#density")).to_contain_text("0.00")
    expect(page.locator("#pad")).to_have_value("zzqxnight\nlight")
    page.fill("#pad", "night\nlight")
    expect(page.locator("#scheme")).to_have_text("Scheme AA")
    expect(page.locator("#beats")).not_to_contain_text("Unknown stress")
    expect(page.locator("#density")).to_contain_text("1.00")
    page.close()


@pytest.mark.parametrize("width", [320, 360, 412])
def test_multisyllable_suffix_with_same_last_word_offline(browser, site_url, width):
    with browser.new_context(viewport={"width": width, "height": 780}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + "#pad")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        pad = page.locator("#pad")
        notes = page.locator("#beats .links")
        page.locator("#beats summary").tap()

        verse = "[Verse]\nTake it back\nMake it back\nWe take it back"
        pad.fill(verse)
        expect(notes).to_have_text("Lines 2, 3, 4 · 3 matching syllables")
        expect(pad).to_have_value(verse)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        expect(page.locator("#padLines [data-n='2'] .syl")).to_have_text("3")
        expect(page.locator("#padLines [data-n='4'] .syl")).to_have_text("4")
        expect(page.locator("#beats div")).to_contain_text("back ×3")
        expect(page.locator("#beats div")).to_contain_text("4 · ● ● ● ●")

        for verse, analysis in [
            ("Just take it back\nPlease take it back", "2 lines · 8 words"),
            ("Take it back\n\nMake it back", "Scheme A A"),
            ("Take zzqx back\nMake zzqx back", "Estimated readings for 2 words"),
        ]:
            pad.fill(verse)
            expect(page.locator("#padStats")).to_contain_text(analysis)
            expect(notes).to_be_empty()
            expect(pad).to_have_value(verse)


def test_consistent_stanza_readings_offline(browser, site_url, engine):
    page = browser.new_page()
    page.goto(site_url + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    distinct = ["zzqx" + chr(97 + i) for i in range(26)] + ["zzqxzz"]
    for text, scheme in [
        ("seed\nread\nred", "AAB"),
        ("read\nred\nseed", "AAB"),
        ("wind\nmind\nsinned", "AAB"),
        ("bow\nnow\nshow", "AAB"),
        ("seed\nread\nneed\nred\nbed", "AAABB"),
        ("read\nseed\nread\nred", "AAAB"),
        ("read\nseed\n\nread\nred", "AA AA"),
        ("\n".join(distinct + distinct[-2:]), "·".join(list("ABCDEFGHIJKLMNOPQRSTUVWXYZ") + ["AA", "Z", "AA"])),
    ]:
        result = page.evaluate("""async text => (await fetch('api/analyze', {
            method:'POST', body:JSON.stringify({text,plan:'AABB'})})).json()""", text)
        assert result == engine.analyze(text, plan="AABB"), text
        assert result["scheme"] == scheme, text
    page.close()


def test_long_plan_and_internal_parity_offline(browser, site_url, engine):
    page = browser.new_page()
    page.goto(site_url + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    for text in [
        ("night\ncat\nlight\nhat\n" * 500).rstrip().ljust(60000),
        "the " * 41 + "night light sight bright flight right",
        "night\nlight\nsight\nbright\n\n" + "zx" * 5001 + "\nlight",
        "night\nlight\n[Chorus]\ncat\nhat\n\nlight\ncat\nhat\nnight",
    ]:
        result = page.evaluate("""async text => (await fetch('api/analyze', {
            method:'POST', body:JSON.stringify({text,plan:'ABAB'})})).json()""", text)
        expected = engine.analyze(text, plan="ABAB")
        assert len(result["lines"]) == len(text.split("\n"))
        for actual, wanted in zip(result["lines"], expected["lines"]):
            assert actual == wanted
        assert result["plan_notes"] == expected["plan_notes"]
        assert result["rhyme_density"] == expected["rhyme_density"]
        assert result["scheme"] == expected["scheme"]
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_offline_internal_phrase_rhymes(browser, site_url, engine, scope):
    context = browser.new_context(viewport={"width": 320, "height": 780}, has_touch=True)
    page = context.new_page()
    page.goto(site_url + scope + "#pad")
    page.wait_for_function("!!navigator.serviceWorker.controller")
    context.set_offline(True)
    verse = ("[Verse 1]\nWe said ‘aight’ when we left at night\n"
             "Cold ice cream melts while I scream in the gloom\n"
             "That vibration sounds like ‘vie bray shun’ in the room\n"
             "They can't tell who's bussin' in the light\n\n"
             "I read while an eye red with dust looks on\n"
             "The band was 'bout to play a song")
    cases = [verse, "motion mow shun", "ice qzx cream I scream", "I aye eye", "I scream I scream",
             "ice cream\nI scream", "ice cream " + "the " * 15 + "I scream"]
    for i, text in enumerate(cases):
        offline = page.evaluate("""async text => (await fetch('api/analyze', {
            method:'POST', body:JSON.stringify({text})})).json()""", text)
        assert offline == engine.analyze(text)
        pairs = [pair for line in offline["lines"] for pair in line.get("internal", [])
                 if "matched_syllables" in pair]
        if i == 0:
            assert {(p["left"], p["right"], p["matched_syllables"]) for p in pairs} >= {
                ("ice cream", "i scream", 2), ("vibration", "vie bray shun", 3), ("i read", "eye red", 2)}
            assert all(p["start"] <= p["left_end"] < p["right_start"] <= p["end"] for p in pairs)
        elif i == 1:
            assert [(p["left"], p["right"], p["matched_syllables"]) for p in pairs] == [("motion", "mow shun", 2)]
        else:
            assert pairs == [], text

    page.locator("#pad").fill(verse)
    page.locator("#internalBox summary").tap()
    expect(page.locator("#internalList")).to_contain_text("ice cream / i scream")
    expect(page.locator("#internalList")).to_contain_text("3 matching syllables")
    expect(page.locator("#internalList")).to_contain_text("i read / eye red")
    page.locator("#padReadings summary").tap()
    page.locator("#readingLine").select_option("6")
    page.locator("#readingWord").select_option("1")
    page.locator("#readingSound").select_option(value='{"norm":"read","phones":"R IY1 D"}')
    expect(page.locator("#internalList")).not_to_contain_text("i read / eye red")
    expect(page.locator("#internalList")).to_contain_text("ice cream / i scream")
    expect(page.locator("#pad")).to_have_value(verse)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    context.close()


def test_offline_scheme_guide(browser, site_url):
    page = browser.new_page(viewport={"width": 320, "height": 720}, has_touch=True)
    page.goto(site_url + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.locator("#t-pad").tap()
    summary = page.locator("#padGuide summary")
    # The tab becomes visible on hashchange, after the touch event returns.
    expect(summary).to_be_visible()
    assert summary.bounding_box()["height"] >= 48
    summary.tap()
    example = page.locator("#padGuide p").filter(has_text="Rhyme density measures vowel echoes.")
    expect(example).to_be_visible()
    for phrase, score in [("night light", "1.00"), ("walking talking", "2.00")]:
        page.fill("#pad", phrase)
        expect(page.locator("#density")).to_contain_text(score)
        expect(example).to_contain_text(f"“{phrase}” scores {score}")
        expect(page.locator("#pad")).to_have_value(phrase)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    summary.press("Enter")
    expect(example).to_be_hidden()
    page.close()


def test_missing_apostrophes_offline(browser, site_url, engine):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.fill("#q", "shouldve")
    page.press("#q", "Enter")
    expect(page.locator("#status")).to_contain_text("Read as should've", timeout=10000)
    expect(page.locator("#q")).to_have_value("shouldve")
    expect(page.locator("#results [data-w=\"could've\"]").first).to_be_visible()
    page.evaluate("""async aliases => {
      const {W} = soundData();
      for (const [raw, target] of Object.entries(aliases)) {
        const a = SoundSearch.resolve(raw, W), b = SoundSearch.resolve(target, W);
        if (!a.informal || a.estimated || a.reading !== target ||
            JSON.stringify(a.variants) !== JSON.stringify(b.variants))
          throw Error("Wrong reading for " + raw);
      }
      for (const w of ["well", "ill", "were", "cant", "its", "talkin", "zzqxwalkin"]) {
        if (SoundSearch.resolve(w, W).last !== w) throw Error("Changed " + w);
      }
      const song = SoundSearch.resolve("I dont know why youre walkin", W);
      if (song.reading !== "i don't know why you're walkin'") throw Error("Phrase");
    }""", engine.lyric_aliases)
    for word in ["dont", "shouldve", "walkin", "yall"]:
        js = page.evaluate("""async w => (await fetch('api/rhymes?limit=5000&verified_words=1&word='+w)).json()""", word)
        py = engine.rhymes(word, limit=5000, verified_words=True)
        for key in ["word", "reading", "pronunciations", "perfect", "near"]:
            assert js[key] == py[key], (word, key)
    text = "shouldve\ncouldve\nwalkin’\ntalkin’\nyall\nfall"
    page.locator("#t-pad").tap()
    page.fill("#pad", text)
    expect(page.locator("#scheme")).to_have_text("Scheme AABBCC")
    expect(page.locator("#padStats")).to_contain_text("Read with apostrophes")
    expect(page.locator("#pad")).to_have_value(text)
    assert page.evaluate("localStorage.getItem('rhymer-pad')") == text
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    result = page.evaluate("""async text => (await fetch('api/analyze', {
        method:'POST', body:JSON.stringify({text})})).json()""", text)
    assert result == engine.analyze(text)
    page.fill("#pad", "night\nlight")
    expect(page.locator("#scheme")).to_have_text("Scheme AA")
    expect(page.locator("#padStats")).not_to_contain_text("Read with apostrophes")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_final_consonant_reading_priority_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=dont")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    expect(page.locator("#results .w").first).to_have_attribute("data-w", "won't")
    known = page.locator('#results .w[data-w="known"]')
    expect(known).to_contain_text("Drop final T")
    known.tap()
    expect(page.locator("#results .info").first).to_contain_text("without the final T sound")
    page.evaluate("""async () => {
      for (const [q, full, short] of [["don't","won't","known"],["next","text","sex"],
                                      ["last","fast","class"]]) {
        const {rows,variants} = await SoundSearch.run(q);
        const complete = rows.find(x => x.word === full);
        const clipped = rows.find(x => x.word === short);
        if (complete.strength !== 100 || clipped.strength !== 100 || complete.dropped ||
            clipped.dropped !== "T" || rows.indexOf(complete) >= rows.indexOf(clipped))
          throw Error("Ending order: " + q);
        const selected = await SoundSearch.run(q,{pron:String(variants.indexOf(clipped.original))});
        const explicit = selected.rows.find(x => x.word === short);
        if (explicit.dropped || Math.abs(explicit.score - clipped.score - 3) > 1e-6)
          throw Error("Explicit pronunciation: " + q);
        for (const x of [complete, clipped, explicit]) {
          const total = SoundSearch.ranking(x).reduce((sum,[,v]) => sum + v,0);
          if (Math.abs(total - x.score) > 1e-6) throw Error("Explanation: " + q);
        }
      }
    }""")
    page.close()


def test_ambiguous_reading_switch_offline(browser, site_url):
    page = browser.new_page(viewport={"width": 320, "height": 720}, has_touch=True)
    page.goto(site_url + "?w=ill")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.reload()
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.context.set_offline(True)
    choose = page.get_by_role("button", name="Read as i'll", exact=True)
    expect(choose).to_be_visible(timeout=30000)
    assert choose.bounding_box()["height"] >= 48
    first = page.locator("#results .w").first
    expect(first).to_have_attribute("data-w", "bill")
    choose.tap()
    expect(first).to_have_attribute("data-w", "style")
    expect(page.locator("#q")).to_have_value("ill")
    expect(page.locator("#readAs")).to_have_value("i'll")
    page.reload()
    reset = page.get_by_role("button", name="Use original reading", exact=True)
    expect(reset).to_be_visible(timeout=30000)
    expect(first).to_have_attribute("data-w", "style")
    reset.tap()
    expect(first).to_have_attribute("data-w", "bill")
    expect(page.locator("#readAs")).to_have_value("")
    page.fill("#q", "Im still talkin")
    page.press("#q", "Enter")
    page.get_by_role("button", name="Read as i'm still talkin", exact=True).tap()
    page.get_by_role("button", name="Read as i'm still talkin'", exact=True).tap()
    expect(page.locator("#readAs")).to_have_value("i'm still talkin'")
    expect(page.locator("#q")).to_have_value("Im still talkin")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("""async()=>{
      const run = SoundSearch.run;
      for (const word of "cant wont ill im id well were wed shell hell shed talkin whats".split(" ")) {
        const base = await run(word);
        if(base.last !== word || base.spellingChoices?.length !== 1) throw Error(word);
        const readAs = base.spellingChoices[0].value;
        const alt = await run(word,{readAs}), direct = await run(readAs);
        if (alt.last !== readAs || !alt.spellingChoices[0].reset ||
            JSON.stringify(alt.variants) !== JSON.stringify(direct.variants)) throw Error(readAs);
        if (alt.rows.some(x=>[word,readAs].includes(x.word.split(" ").at(-1)))) throw Error("Self: "+word);
      }
      const mine = await run("ill",{readAs:"i'll",kind:"My lyric lines",lyrics:"still ill\\nyes i'll\\nmy style"});
      if (mine.rows.length !== 1 || mine.rows[0].word !== "my style") throw Error("Line leak");
      const custom = await run("eye",{readAs:"night"});
      if(custom.rows.some(x=>x.word==="night") || !custom.rows.some(x=>x.word==="light"))
        throw Error("Manual reading");
      const long = await run("well ".repeat(30)+"ill");
      if(long.spellingChoices.length!==1 || long.spellingChoices[0].label!=="i'll")
        throw Error("Long label");
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_pad_occurrence_readings_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 320, "height": 720}, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.reload()
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.context.set_offline(True)
    page.locator("#t-pad").tap()
    pad = page.locator("#pad")
    song = "read\nseed\nread\nred"
    pad.fill(song)
    scheme = page.locator("#scheme")
    expect(scheme).to_have_text("Scheme AAAB", timeout=30000)
    summary = page.locator("#padReadings summary")
    summary.tap()
    sound = page.locator("#readingSound")
    expect(sound.locator("option")).to_have_count(3)
    expect(sound.locator("option").nth(2)).to_contain_text("vowel in see")
    assert sound.bounding_box()["height"] >= 48
    sound.select_option(index=2)
    expect(page.locator("#readingCount")).to_contain_text("1 chosen")
    page.select_option("#readingLine", "2")
    sound.select_option(index=1)
    expect(scheme).to_have_text("Scheme AABB")
    expect(page.locator("#density")).to_contain_text("0.67")
    expect(pad).to_have_value(song)
    page.reload()
    expect(scheme).to_have_text("Scheme AABB", timeout=30000)
    expect(pad).to_have_value(song)
    summary.tap()
    page.select_option("#readingLine", "2")
    sound.select_option(index=0)
    expect(scheme).to_have_text("Scheme AAAB")
    pad.fill("fire fire night\nill\nstyle")
    expect(page.locator("#padStats")).to_contain_text("7 syllables")
    page.select_option("#readingLine", "0")
    page.select_option("#readingWord", "1")
    sound.select_option(index=2)
    expect(page.locator("#padStats")).to_contain_text("6 syllables")
    expect(page.locator("#beats div")).to_contain_text("●○ ●")
    page.select_option("#readingLine", "1")
    sound.select_option(index=2)
    expect(scheme).to_have_text("Scheme ABB")
    expect(page.locator("#padLines .endw").nth(1)).to_have_text("i'll")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    pad.fill("fire fire night\nill again\nstyle")
    expect(page.locator("#readingCount")).to_contain_text("1 chosen")
    expect(page.locator("#padStats")).to_contain_text("8 syllables")
    pad.fill("read red seed")
    expect(page.locator("#internalCount")).to_have_text("2")
    sound.select_option(index=2)
    expect(page.locator("#internalCount")).to_have_text("1")
    expect(page.locator("#internalList")).to_contain_text("read / seed")
    expect(pad).to_have_value("read red seed")
    pad.fill("")
    expect(summary).to_be_hidden()
    assert page.evaluate("key=>localStorage.getItem(key)", "phone-rhymer-pad-readings" if scope else "rhymer-pad-readings") is None
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_pad_reading_history_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 320, "height": 720}, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.reload()
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.context.set_offline(True)
    page.locator("#t-pad").tap()
    pad = page.locator("#pad")
    song = "read\nred\nseed"
    pad.fill(song)
    page.locator("#padReadings summary").tap(timeout=30000)
    page.select_option("#readingLine", "0")
    page.select_option("#readingSound", index=2)
    scheme = page.locator("#scheme")
    count = page.locator("#readingCount")
    expect(count).to_contain_text("1 chosen")
    expect(scheme).to_have_text("Scheme ABA")
    moved = "red\nseed\nread"
    pad.fill(moved)
    expect(scheme).to_have_text("Scheme ABB")
    expect(count).to_contain_text("1 chosen")
    undo = page.get_by_role("button", name="Undo edit", exact=True)
    redo = page.get_by_role("button", name="Redo edit", exact=True)
    pad.fill("red\nseed\nI read")
    expect(count).to_have_text("")
    undo.tap()
    expect(scheme).to_have_text("Scheme ABB")
    undo.tap()
    expect(pad).to_have_value(song)
    expect(scheme).to_have_text("Scheme ABA")
    redo.tap()
    expect(pad).to_have_value(moved)
    expect(scheme).to_have_text("Scheme ABB")
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator("#padClear").tap()
    expect(pad).to_have_value("")
    undo.tap()
    expect(pad).to_have_value(moved)
    expect(count).to_contain_text("1 chosen")
    expect(scheme).to_have_text("Scheme ABB")
    page.reload()
    expect(scheme).to_have_text("Scheme ABB", timeout=30000)
    expect(count).to_contain_text("1 chosen")
    pad.fill("read\nread\nred\nseed")
    expect(count).to_have_text("")
    undo.tap()
    expect(scheme).to_have_text("Scheme ABB")
    expect(count).to_contain_text("1 chosen")
    # Edit a different line, change the sound, then walk both snapshots.
    pad.fill("red\nweed\nread")
    expect(page.locator("#padLines")).to_contain_text("weed")
    page.locator("#padReadings summary").tap()
    page.select_option("#readingLine", "2")
    page.select_option("#readingSound", index=1)
    expect(scheme).to_have_text("Scheme ABA")
    undo.tap()
    expect(pad).to_have_value(moved)
    expect(scheme).to_have_text("Scheme ABB")
    redo.tap()
    expect(pad).to_have_value("red\nweed\nread")
    expect(scheme).to_have_text("Scheme ABA")
    expect(count).to_contain_text("1 chosen")
    page.close()


def test_performed_lyric_search_offline(browser, site_url):
    page = browser.new_page(viewport={"width": 320, "height": 720}, has_touch=True)
    page.goto(site_url + "?w=forget")
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.reload()
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.context.set_offline(True)
    page.tap("#t-pad")
    pad = page.locator("#pad")
    pad.fill("I read\nI need\nI said")
    page.locator("#padReadings summary").tap(timeout=30000)
    page.select_option("#readingLine", "0")
    page.select_option("#readingSound", index=2)
    expect(page.locator("#readingCount")).to_contain_text("1 chosen")
    page.tap("#t-rhymes")
    page.tap("#filters summary")
    page.select_option("#kind", "My lyric lines")
    page.locator("#range").press("Home")
    page.tap("#filters summary")
    for query, positive, negative in [("red", "I said", "I read"), ("seed", "I read", "I said")]:
        page.fill("#q", query)
        page.press("#q", "Enter")
        expect(page.locator("#status")).to_contain_text(query)
        expect(page.locator("#results")).to_contain_text(positive, ignore_case=True)
        expect(page.locator("#results")).not_to_contain_text(negative, ignore_case=True)
    expect(pad).to_have_value("I read\nI need\nI said")
    page.evaluate(r"""async () => {
      const {W} = soundData();
      const pick = (norm, i) => ({norm, phones:W.info.get(norm).prons[i].join(" ")});
      const long = pick("read", 1), short = pick("read", 0);
      const run = async (q, lyrics, lyricReadings, connected=false) =>
        (await SoundSearch.run(q, {kind:"My lyric lines", lyrics, lyricReadings, connected, range:0})).rows;
      const choices = {1:{1:long}, 3:{1:short}, 4:{1:short}};
      for (const [q, line] of [["seed",2],["red",4]]) {
        const rows = await run(q, "[Verse]\nI read\n\nI read\nI read", choices);
        if (rows.length !== 1 || rows[0].record.lineNumber !== line)
          throw Error("Wrong repeated line for " + q);
      }
      const words = "I want to read 21 read";
      const selected = {0:{3:long,6:short}};
      const [row] = await run("red", words, selected, true);
      if (!row || !row.record.tokens.includes("wanna") || !row.raw.join(" ").includes(long.phones)
          || !row.raw.join(" ").endsWith(short.phones) || (await run("seed", words, selected, true)).length)
        throw Error("Selected sounds shifted after compression or number expansion");
      const alt = {0:{1:pick("i'll",0)}};
      if (!(await run("style","yes ill",alt)).length || (await run("still","yes ill",alt)).length)
        throw Error("Wrong apostrophe reading");
      for (const bad of [pick("red",0), {norm:"need",phones:short.phones}])
        if ((await run("red","I need",{0:{1:bad}})).length)
          throw Error("Accepted a stale or invalid sound");
    }""")
    page.close()


def test_alternate_endings_offline(browser, site_url, engine):
    page = browser.new_page(viewport={"width": 320, "height": 720}, has_touch=True)
    page.goto(site_url + "?w=house")
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.reload()
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.context.set_offline(True)
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.tap("#filters summary")
    page.select_option("#kind", "Words")
    page.locator("#range").press("Home")
    page.select_option("#pron", "1")
    expect(page.locator("#results")).to_contain_text("browse", ignore_case=True)
    # Mouse now has an independently documented voiced verb reading.
    expect(page.locator('#results [data-w="mouse"]')).to_be_visible()
    expect(page.locator("#results")).not_to_contain_text("grouse", ignore_case=True)
    page.select_option("#pron", "0")
    expect(page.locator("#results")).to_contain_text("mouse", ignore_case=True)
    expect(page.locator("#results")).not_to_contain_text("browse", ignore_case=True)
    for word in ("house", "mouth", "refuse", "entrance", "row", "does"):
        readings = page.evaluate("w=>soundData().W.info.get(w).prons.map(p=>p.join(' '))", word)
        assert readings == engine.info[word]["prons"], word
        result = page.evaluate("async w=>(await fetch('api/rhymes?limit=5000&word='+w)).json()", word)
        expected = engine.rhymes(word, limit=5000)
        for tier in ("perfect", "near", "slant"):
            assert result[tier] == expected[tier], (word, tier)
    page.evaluate("""async () => {
      for (const [query, alternate, hit, miss] of [
          ["row","1","cow","show"], ["does","2","rose","buzz"],
          ["entrance","1","dance","cow"], ["mouth","1",null,"south"],
          ["refuse","3",null,"choose"]]) {
        const result = await SoundSearch.run(query,{kind:"Words",pron:alternate,range:0});
        const exact = result.rows.map(r=>r.word);
        if ((hit && !exact.includes(hit)) || exact.includes(miss))
          throw Error(query+" selected reading gave wrong exact set "+exact.join(", "));
      }
    }""")
    notice = page.locator("footer a[href='data/CMUdict-LICENSE.txt']")
    expect(notice).to_be_visible()
    assert "Carnegie Mellon University" in page.evaluate("async ()=>(await fetch('data/CMUdict-LICENSE.txt')).text()")
    page.close()


def test_reading_examples_offline(browser, site_url):
    page = browser.new_page(viewport={"width": 320, "height": 720}, has_touch=True)
    page.goto(site_url + "?w=browse")
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.reload()
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.context.set_offline(True)
    page.locator("[data-w=house]").tap(timeout=30000)
    info = page.locator(".rhyme-row .info").first
    expect(info).to_contain_text("house the band")
    expect(info).to_contain_text("Supplemental reading")
    expect(info).to_contain_text("a brick house")
    if page.evaluate("'speechSynthesis' in window"):
        expect(info).to_contain_text("may pronounce this differently")
    expect(info).to_contain_text("HH AW1 Z · Supplemental reading")
    expect(info).to_contain_text("HH AW1 S · CMUdict")
    page.evaluate("""async () => {
      const {W} = soundData();
      for (const [word, examples] of Object.entries(W.lex.examples)) {
        const data = await SoundSearch.run("we " + word, {kind:"My lyric lines", lyrics:""});
        for (const variant of data.variants) {
          const phones = variant.slice(data.finalStart).join(" ");
          const label=examples[phones];
          const writtenAbbreviation=W.lex.reviewedWords.get(word)?.register==="Written abbreviation";
          if (!label || !(writtenAbbreviation ? label.toLowerCase().replaceAll(".","").split(/\\s+/).includes(word) : label.split(" ").includes(word))) throw Error(word + " " + phones);
        }
      }
      const changed = await SoundSearch.run("live", {readAs:"we read",kind:"My lyric lines"});
      if (changed.performedLast !== "read") throw Error("Example follows written spelling");
    }""")
    page.tap("#filters summary")
    page.select_option("#kind", "Words")
    page.locator("#range").press("Home")
    page.fill("#q", "a house")
    page.press("#q", "Enter")
    expect(page.locator("#pron option").nth(2)).to_contain_text("house the band")
    page.select_option("#pron", "1")
    page.tap("#filters summary")
    page.tap("[data-w=browse]")
    expect(info).to_contain_text("Search as in “house the band”")
    expect(info).to_contain_text("CMUdict")
    page.tap("#t-pad")
    page.fill("#pad", "does\nrow")
    page.locator("#padReadings summary").tap()
    page.select_option("#readingLine", "0")
    expect(page.locator("#readingSound")).to_contain_text("bucks and does")
    page.select_option("#readingLine", "1")
    expect(page.locator("#readingSound")).to_contain_text("a noisy row")
    expect(page.locator("#pad")).to_have_value("does\nrow")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_context_examples_for_stress_pairs_offline(browser, site_url, scope):
    with browser.new_context(viewport={"width": 320, "height": 800}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + scope + "?w=project")
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        expect(page.locator("#status strong")).to_have_text("project", timeout=30000)
        context.set_offline(True)
        page.tap("#filters summary")
        page.select_option("#kind", "Words")
        page.locator("#range").press("Home")
        readings = page.locator("#pron")
        expect(readings.locator('option[value="0"]')).to_contain_text("a new project")
        expect(readings.locator('option[value="1"]')).to_contain_text("project your voice")
        match = page.locator('#results [data-w="reject"]')
        page.select_option("#pron", "0")
        expect(match).to_have_count(0)
        page.select_option("#pron", "1")
        expect(match).to_be_visible()
        match.tap()
        expect(page.locator(".info")).to_contain_text("Search as in “project your voice”")
        page.tap("#t-pad")

        cases = [
            ("conduct", "professional conduct", "conduct the choir"),
            ("content", "song content", "content with the take"),
            ("contest", "a singing contest", "contest the result"),
            ("contract", "sign a contract", "contract the muscles"),
            ("digest", "a weekly digest", "digest the notes"),
            ("permit", "a work permit", "permit a change"),
            ("project", "a new project", "project your voice"),
            ("subject", "the subject of the song", "subject it to a test"),
        ]
        lyrics = "\n".join(word for word, _, _ in cases)
        page.fill("#pad", lyrics)
        page.tap("#padReadings summary")
        for index, (_, first, second) in enumerate(cases):
            page.select_option("#readingLine", str(index))
            options = page.locator("#readingSound")
            expect(options).to_contain_text(first)
            expect(options).to_contain_text(second)
        expect(page.locator("#pad")).to_have_value(lyrics)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_personal_line_voice_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 320, "height": 720}, has_touch=True)
    page.add_init_script("""
      window.spoken = [];
      window.voices = [
        {lang:"en-US",localService:false},
        {lang:"fr-FR",localService:true}
      ];
      Object.defineProperty(window, "speechSynthesis", {value:{
        getVoices:()=>voices, cancel:()=>{}, speak:u=>spoken.push([u.text,u.voice?.lang])
      }});
      window.SpeechSynthesisUtterance = class {constructor(text){this.text=text}};
    """)
    page.goto(site_url + scope + "?w=night")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.tap("#t-pad")
    page.fill("#pad", "my light")
    page.tap("#t-rhymes")
    page.tap("#filters summary")
    page.select_option("#kind", "My lyric lines")
    page.tap("#filters summary")
    page.tap("[data-w='my light']")
    button = page.get_by_role("button", name="Hear line")
    button.tap()
    assert page.evaluate("spoken") == []
    expect(page.locator(".info [role=status]")).to_contain_text("local English voice")
    for width in (320, 360, 412):
        page.set_viewport_size({"width": width, "height": 720})
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        assert page.locator(".info [role=status]").evaluate("el => el.scrollWidth <= el.clientWidth")
    page.evaluate("voices.push({lang:'en-GB',localService:true})")
    button.tap()
    assert page.evaluate("spoken") == [["my light", "en-GB"]]
    expect(page.locator(".info [role=status]")).to_be_empty()
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_personal_results_refresh_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 320, "height": 740}, has_touch=True)
    page.goto(site_url + scope + "?w=seed")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.tap("#t-pad")
    page.fill("#pad", "I need\nI read")
    page.tap("#t-rhymes")
    page.tap("#filters summary")
    page.select_option("#kind", "My lyric lines")
    page.locator("#range").press("Home")
    page.tap("#filters summary")
    rows = page.locator("#results")
    expect(rows).to_contain_text("I read")
    page.tap("#historyBox summary")
    page.tap("#historyClear")
    expect(page.locator("#historyCount")).to_have_text("0")
    page.fill("#q", "private draft")
    page.tap("#t-pad")
    page.locator("#padReadings summary").tap()
    page.select_option("#readingLine", "1")
    page.select_option("#readingSound", index=1)
    expect(page.locator("#readingCount")).to_contain_text("1 chosen")
    page.tap("#t-rhymes")
    expect(rows).not_to_contain_text("I read")
    expect(rows).to_contain_text("I need")
    expect(page.locator("#q")).to_have_value("private draft")
    assert "?w=seed" in page.url
    page.tap("#t-pad")
    page.fill("#pad", "we agreed")
    page.go_back()
    expect(rows).to_contain_text("we agreed")
    expect(rows).not_to_contain_text("I need")
    page.tap("#t-pad")
    page.once("dialog", lambda dialog: dialog.accept())
    page.tap("#padClear")
    page.tap("#t-rhymes")
    expect(rows).not_to_contain_text("we agreed")
    page.tap("#t-pad")
    page.get_by_role("button", name="Undo edit", exact=True).tap()
    page.tap("#t-rhymes")
    expect(rows).to_contain_text("we agreed")
    expect(page.locator("#q")).to_have_value("private draft")
    expect(page.locator("#historyCount")).to_have_text("0")
    page.close()


@pytest.mark.parametrize("scope",["","phone/"])
def test_overlapping_personal_refresh_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 320, "height": 740}, has_touch=True)
    page.goto(site_url + scope + "?w=night")
    state_key="phone-sound-sheet-1" if scope else "sound-sheet-1"
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    lyrics = "\n".join(f"line {i} light" for i in range(120))
    page.tap("#t-pad")
    page.fill("#pad", lyrics)
    page.tap("#t-rhymes")
    page.tap("#filters summary")
    page.select_option("#kind", "My lyric lines")
    page.select_option("#sort", "alpha")
    page.tap("#filters summary")
    rows = page.locator("#results .w")
    expect(rows.first).to_be_visible()
    page.evaluate("document.querySelector('#results .next').click()")
    selected = []
    for i in (1, 12, 48):
        row = rows.nth(i)
        selected.append(row.get_attribute("data-w"))
        row.tap()
        expect(row).to_have_attribute("aria-expanded", "true")
    page.evaluate("""() => {
      const run = SoundSearch.run;
      window.waiting = [];
      SoundSearch.run = async (...args) => {
        const result = await run(...args);
        await new Promise(resolve => waiting.push(resolve));
        return result;
      };
    }""")
    for i in range(2):
        page.tap("#t-pad")
        page.fill("#pad", lyrics.replace(selected[1]+"\n", "") + ("\nold light" if not i else "\nnew light"))
        page.tap("#t-rhymes")
        page.wait_for_function("n => waiting.length === n", arg=i+1)
    page.evaluate("waiting[1]()")
    expect(page.locator("#status")).to_have_attribute("data-state", "done")
    page.evaluate("waiting[0]()")
    for word in (selected[0], selected[2]):
        expect(page.locator(f'[data-w="{word}"]')).to_have_attribute("aria-expanded", "true")
    for _ in range(4):
        page.evaluate("document.querySelector('#results .next')?.click()")
    expect(rows).to_have_count(120)
    expect(page.locator('[data-w="new light"]')).to_have_count(1)
    expect(page.locator('[data-w="old light"]')).to_have_count(0)
    page.evaluate("window.dispatchEvent(new Event('pagehide'))")
    saved = page.evaluate("key=>JSON.parse(localStorage.getItem(key))",state_key)
    assert sorted(saved["expanded"]) == sorted([selected[0], selected[2]])
    # A third delayed result must also be harmless while still on the pad.
    page.tap("#t-pad")
    page.fill("#pad", lyrics + "\nlast light")
    page.tap("#t-rhymes")
    page.wait_for_function("waiting.length === 3")
    page.tap("#t-pad")
    page.once("dialog", lambda dialog: dialog.accept())
    page.tap("#padClear")
    assert page.evaluate("key=>JSON.parse(localStorage.getItem(key)).expanded",state_key) == []
    page.evaluate("waiting[2]()")
    expect(rows).to_have_count(0)
    page.evaluate("window.dispatchEvent(new Event('pagehide'))")
    assert page.evaluate("key=>JSON.parse(localStorage.getItem(key)).expanded",state_key) == []
    page.close()


def test_informal_verb_readings_offline(browser, site_url, engine):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    pairs = ["drivin strivin", "ridin hidin", "cryin flyin", "dreamin screamin",
             "missin kissin", "turnin burnin", "breakin shakin", "leavin believin",
             "prayin stayin", "chasin racin", "lovin shovin"]
    page.evaluate("""async pairs => {
      const {W} = soundData();
      for (const pair of pairs) {
        const [a, b] = pair.split(" ");
        const q = SoundSearch.resolve(a + "’", W);
        if (!q.informal || q.estimated || q.variants[0].at(-1) !== "N") throw Error(a);
        const {rows} = await SoundSearch.run(a + "’", {kind:"Words"});
        if (!rows.some(x => x.word === b + "'" && x.record.conf === "derived" &&
            x.type === "Perfect") || rows.some(x => x.word === b + "g" && x.type === "Perfect"))
          throw Error(pair + " " + JSON.stringify(rows.slice(0, 2)));
      }
    }""", pairs)
    text = "\n".join(w + "’" for pair in pairs for w in pair.split())
    result = page.evaluate("""async text => (await fetch('api/analyze', {
        method:'POST', body:JSON.stringify({text})})).json()""", text)
    assert result == engine.analyze(text)
    page.locator("#t-pad").tap()
    page.fill("#pad", "ridin’\nhidin’")
    expect(page.locator("#scheme")).to_have_text("Scheme AA")
    expect(page.locator("#pad")).to_have_value("ridin’\nhidin’")
    page.close()


def test_bare_performances_offline(browser, site_url, engine):
    page = browser.new_page(viewport={"width": 320, "height": 740}, has_touch=True)
    page.goto(site_url + "?w=ridin")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.reload()
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.context.set_offline(True)
    expect(page.locator("#status")).to_contain_text("Read as ridin'", timeout=30000)
    expect(page.locator("#q")).to_have_value("ridin")
    expect(page.locator("#results [data-w=\"hidin'\"]").first).to_be_visible()
    forms = sorted(w for w in engine.lookup_aliases.keys() - engine.lyric_aliases.keys() if w.endswith("in"))
    # P195 admitted 27 additional strictly reviewed absent/estimated aliases.
    # Test every old and new alias; name collisions remain explicit choices.
    assert len(forms) == 48
    assert {"losin","dyin","breathin"} <= set(forms)
    assert not {"lovin","chasin","talkin","statin","fuckin"} & set(forms)
    page.evaluate("""async forms => {
      const {W} = soundData();
      for (const word of forms) {
        const q = SoundSearch.resolve(word, W);
        if (!q.informal || q.estimated || q.last !== word + "'" ||
            q.variants[0].at(-1) !== "N") throw Error(word);
      }
      for (const word of ["lovin", "chasin"]) {
        const original = await SoundSearch.run(word);
        const readAs = original.spellingChoices[0].value;
        const chosen = await SoundSearch.run(word, {readAs});
        if (original.last !== word || readAs !== word + "'" ||
            chosen.last !== readAs || !chosen.spellingChoices[0].reset) throw Error(word);
      }
    }""", forms)
    text = "\n".join(forms + ["lovin", "chasin"])
    assert page.evaluate("""async text => (await fetch('api/analyze', {
        method:'POST', body:JSON.stringify({text})})).json()""", text) == engine.analyze(text)
    page.locator("#t-pad").tap()
    pad = page.locator("#pad")
    pad.fill("ridin\nhidin")
    expect(page.locator("#scheme")).to_have_text("Scheme AA")
    expect(page.locator("#padStats")).to_contain_text("Read with apostrophes")
    pad.fill("lovin\nshovin")
    expect(page.locator("#scheme")).to_have_text("Scheme AB")
    page.locator("#padReadings summary").tap()
    sound = page.locator("#readingSound")
    expect(sound.locator("option").last).to_contain_text("lovin'")
    sound.select_option(index=sound.locator("option").count() - 1)
    expect(page.locator("#scheme")).to_have_text("Scheme AA")
    page.reload()
    expect(page.locator("#scheme")).to_have_text("Scheme AA", timeout=30000)
    expect(pad).to_have_value("lovin\nshovin")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()


def test_negative_perfect_offline(browser, site_url, engine):
    page = browser.new_page(viewport={"width": 320, "height": 740}, has_touch=True)
    page.goto(site_url + "?w=shouldntve")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.reload()
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.context.set_offline(True)
    expect(page.locator("#status")).to_contain_text("Read as shouldn't've", timeout=30000)
    expect(page.locator("#q")).to_have_value("shouldntve")
    for partner in ["couldn't've", "wouldn't've"]:
        expect(page.locator(f'#results [data-w="{partner}"]').first).to_be_visible()
    page.evaluate("""async () => {
      const roots = ["should", "would", "could"];
      for (const root of roots) {
        const target = root + "n't've";
        for (const ending of ["n’t’ve", "ntve", "n'tve", "nt've", "nʼtve"]) {
          const input = root + ending;
          const q = SoundSearch.resolve(input, soundData().W);
          if (q.last !== target || !q.informal || q.estimated || q.variants.length !== 2)
            throw Error(input);
          const {rows} = await SoundSearch.run(input, {kind:"Words"});
          const hits = rows.filter(x => x.type === "Perfect").map(x => x.word).sort();
          const expected = roots.map(x=>x+"n't've").filter(x=>x!==target).sort();
          if (JSON.stringify(hits) !== JSON.stringify(expected)) throw Error(input+" "+hits);
        }
      }
    }""")
    page.locator("#t-pad").tap()
    text = "shouldn’tve\ncouldnt've\nwouldnt’ve"
    pad = page.locator("#pad")
    pad.fill(text)
    expect(page.locator("#scheme")).to_have_text("Scheme AAA")
    expect(page.locator("#padStats")).to_contain_text("Read with apostrophes")
    for root in ["should", "could", "would"]:
        expect(page.locator("#padStats")).to_contain_text(root + "n't've")
    assert page.evaluate("""async text => (await fetch('api/analyze', {
        method:'POST', body:JSON.stringify({text})})).json()""", text) == engine.analyze(text)
    page.locator("#padReadings summary").tap()
    page.select_option("#readingSound", index=2)
    expect(page.locator("#readingCount")).to_contain_text("1 chosen")
    page.reload()
    expect(page.locator("#readingCount")).to_contain_text("1 chosen", timeout=30000)
    expect(pad).to_have_value(text)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    pad.fill("shouldn’t’ve\ncouldn’t’ve")
    expect(page.locator("#scheme")).to_have_text("Scheme AA")
    expect(page.locator("#padStats")).not_to_contain_text("Read with apostrophes")
    page.close()


def test_compound_elisions_offline(browser, site_url, engine):
    page = browser.new_page(viewport={"width": 320, "height": 740}, has_touch=True)
    page.goto(site_url + "?w=rocknroll")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.reload()
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.context.set_offline(True)
    expect(page.locator("#status")).to_contain_text("Read as rock'n'roll", timeout=30000)
    expect(page.locator("#q")).to_have_value("rocknroll")
    expect(page.locator('#results [data-w="soul"]').first).to_be_visible()
    page.evaluate("""async () => {
      const {W} = soundData();
      const read = w => SoundSearch.resolve(w, W);
      const sig = async w => JSON.stringify((await SoundSearch.run(w)).rows.map(
        x => [x.word, x.type, x.strength, x.score]));
      const canonical = "rock'n'roll", expected = await sig(canonical);
      for (const word of ["rocknroll","rock’nroll","rockn'roll","rock-n-roll","rock‑’n’‑roll"]) {
        if (read(word).last !== canonical || await sig(word) !== expected) throw Error(word);
      }
      for (const word of ["’em","’cause","’til","’tis","’twas","'cause'","‘cause’","‘n’"]) {
        const result = await (await fetch("api/analyze", {
          method:"POST", body:JSON.stringify({text:word})})).json();
        if (result.lines[0].words[0].norm !== read(word).last) throw Error(word);
      }
    }""")
    page.locator("#t-pad").tap()
    pad = page.locator("#pad")
    text = "rock‑n‑roll\nrocknroll\nsoul"
    pad.fill(text)
    expect(page.locator("#scheme")).to_have_text("Scheme AAA")
    expect(page.locator("#padStats")).to_contain_text("Read with apostrophes")
    text = "rock ’n’ roll\nsoul\ntell ’em\n’cause"
    pad.fill(text)
    expect(page.locator("#scheme")).to_have_text("Scheme AABC")
    expect(page.locator("#padStats")).not_to_contain_text("Read with apostrophes")
    assert page.evaluate("""async text => (await fetch('api/analyze', {
        method:'POST', body:JSON.stringify({text})})).json()""", text) == engine.analyze(text)
    page.reload()
    expect(page.locator("#scheme")).to_have_text("Scheme AABC", timeout=30000)
    expect(pad).to_have_value(text)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()


def test_spaced_music_connector_offline(browser, site_url, engine):
    page = browser.new_page(viewport={"width": 320, "height": 740}, has_touch=True)
    page.goto(site_url + "?w=rock%20n%20roll")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.reload()
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.context.set_offline(True)
    expect(page.locator("#status")).to_contain_text("Read as rock 'n' roll", timeout=30000)
    expect(page.locator("#q")).to_have_value("rock n roll")
    page.evaluate("""async () => {
      const {W,chosenSpans} = soundData();
      const read = s => SoundSearch.resolve(s,W);
      for(const input of ["rock n roll","Rhythm n Blues","‘rock n roll’","I play rhythm n blues"]) {
        const alt = input.replace(" n ", " ’n’ ");
        const sig = async w => JSON.stringify((await SoundSearch.run(w)).rows.map(
          x=>[x.word,x.type,x.strength,x.score]));
        if(JSON.stringify(read(input).variants)!==JSON.stringify(read(alt).variants)
           || await sig(input)!==await sig(alt))throw Error(input);
      }
      for(const raw of ["rock N roll","rock, n roll","A N Smith","rock n roll-call","R n B"])
        if(!read(raw).tokens.includes("n")) throw Error(raw);
      const pick = (norm,i=0) => ({norm,phones:W.info.get(norm).prons[i].join(" ")});
      const lyric="rock n roll I read";
      const spans=chosenSpans(lyric,{4:pick("read",1)});
      if(spans.length!==2 || spans[0].norm!=="'n" || spans[1].start!==14)throw Error("Shifted readings");
      for(const letter of [true,false]) {
        const choice={4:pick("read",1)};
        if(letter)choice[1]=pick("n");
        const [row]=(await SoundSearch.run("seed",{kind:"My lyric lines",lyrics:lyric,
          lyricReadings:{0:choice},range:0})).rows;
        if(!row || row.record.tokens[1] !== (letter?"n":"'n"))throw Error("Wrong connector");
      }
    }""")
    text = "rock n roll\nrhythm n blues\n‘cause and effect’\n’cause I can"
    assert page.evaluate("""async text => (await fetch('api/analyze', {
        method:'POST', body:JSON.stringify({text})})).json()""", text) == engine.analyze(text)
    page.locator("#t-pad").tap()
    pad = page.locator("#pad")
    pad.fill("rock n roll")
    page.locator("#padReadings summary").tap()
    page.select_option("#readingWord", "1")
    sound = page.locator("#readingSound")
    expect(sound.locator("option").last).to_contain_text("EH1 N")
    sound.select_option(index=2)
    expect(page.locator("#readingCount")).to_contain_text("1 chosen")
    page.reload()
    expect(page.locator("#readingCount")).to_contain_text("1 chosen", timeout=30000)
    expect(pad).to_have_value("rock n roll")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_offline_suffix_winners(browser, site_url, engine, scope):
    page = browser.new_page(viewport={"width": 360, "height": 780})
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    text = "rock n roll-call\nzzqxnight\nlight\nrhythm n blues"
    assert page.evaluate("""async text => (await fetch('api/analyze', {
        method:'POST', body:JSON.stringify({text})})).json()""", text) == engine.analyze(text)
    # Use one serialized argument so the browser driver needn't encode every key.
    page.evaluate("""payload => {
      const {W} = soundData();
      for (const [ending, word] of Object.entries(JSON.parse(payload))) {
        const actual = W.suffix.get(ending);
        if (actual !== word || W.suffix.get(ending) !== word)
          throw Error(ending + " expected " + word + " got " + actual);
      }
      if (W.suffix.get("9x") !== undefined) throw Error("Unrecognized suffix matched");
    }""", json.dumps(engine.suffix))
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_explicit_reading_density_offline(browser, site_url, scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url + scope + "?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        context.set_offline(True)
        for reading,density,scheme in [("R IY1 D",1,"AA"),("R EH1 D",0,"AB")]:
            result=page.evaluate("""async ([phones,text])=>(await fetch('api/analyze',{
                method:'POST',body:JSON.stringify({text,
                readings:{0:{0:{norm:'read',phones}}}})})).json()""",[reading,"read\nseed"])
            assert result["rhyme_density"]==density and result["scheme"]==scheme, result
            assert result["lines"][0]["words"][0]["selected"] is not None


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_varied_suffix_typing_offline(browser, site_url, engine, scope):
    from tools.audit_suffix_profiles import PROBES
    with browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + scope + "?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.locator("#t-pad").tap()
        pad = page.locator("#pad")
        raw = ""
        for token in PROBES[1:]:
            addition = ("\n" if raw else "") + token
            raw += addition
            # Incremental input events; avoid synthetic keyboard focus races on tab entry.
            pad.fill(raw)
            expect(pad).to_have_value(raw)
            expect(page.locator("#padLines li")).to_have_count(len(raw.splitlines()), timeout=30000)
            result = page.evaluate("""async text => (await fetch('api/analyze', {
                method:'POST', body:JSON.stringify({text})})).json()""",raw)
            assert result == engine.analyze(raw)
        key = "phone-rhymer-pad" if scope else "rhymer-pad"
        assert page.evaluate("key=>localStorage.getItem(key)", key) == raw
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_offline_spelling_in_context(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 320, "height": 740}, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.reload()
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.context.set_offline(True)
    query = page.locator("#q")
    panel = page.locator(".spelling-options")
    for original, typo, suggestion in [
        ("I can’t fogret!", "fogret", "forget"),
        ("I remebmer you", "remebmer", "remember"),
        ("21 beatiful days", "beatiful", "beautiful"),
        ("I said ‘wrold’", "wrold", "world"),
        ("I still beutiful now", "beutiful", "beautiful"),
    ]:
        query.fill(original)
        query.press("Enter")
        fix = panel.get_by_role("button", name=f"Replace {typo} with {suggestion} in search", exact=True)
        expect(fix).to_be_visible(timeout=30000)
        assert fix.bounding_box()["height"] >= 48
        expect(query).to_have_value(original)
        fix.tap()
        corrected = original.replace(typo, suggestion)
        expect(query).to_have_value(corrected)
        expect(page.locator("#status strong")).to_have_text(corrected)
        page.go_back()
        expect(query).to_have_value(original)
        expect(fix).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    query.fill("xat")
    query.press("Enter")
    expect(panel.locator("summary")).to_be_visible()
    panel.locator("summary").tap()
    expect(panel.locator('[data-search="rat"]')).to_be_visible()
    query.fill("my unfinished verse")
    expect(panel).to_be_hidden()
    page.reload()
    expect(page.locator("#status strong")).to_have_text("xat", timeout=30000)
    expect(query).to_have_value("my unfinished verse")
    expect(panel).to_be_hidden()
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_multiple_spelling_errors_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 780}, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    query = page.locator("#q")
    panel = page.locator(".spelling-options")
    assert page.evaluate("async () => (await SoundSearch.run('ddable')).spelling") == ["doable", "dabble"]
    for original, corrected, label in [
        ("FOGRET zqx", "FORGET zqx", "FORGET"),
        ("Beatiful zz", "Beautiful zz", "Beautiful"),
        ("Tommorow!", "Tomorrow!", "Tomorrow"),
        ("So succesfull", "So successful", "successful"),
        ("The FoGrEt", "The FoRgEt", "FoRgEt"),
        ("BeatIful", "BeautIful", "BeautIful"),
        ("Fogret fogret", "Fogret forget", "forget"),
    ]:
        query.fill(original)
        query.press("Enter")
        expect(panel).to_contain_text(label)
        expect(query).to_have_value(original)
        panel.get_by_text(label, exact=True).tap()
        expect(query).to_have_value(corrected)
        expect(page.locator("#status strong")).to_have_text(corrected)
    panel.get_by_text("Forget", exact=True).tap()
    expect(query).to_have_value("Forget forget")
    expect(panel).to_have_count(0)
    page.go_back()
    expect(query).to_have_value("Fogret forget")
    page.go_back()
    expect(query).to_have_value("Fogret fogret")
    page.close()


def test_offline_echo_index_coverage(browser, site_url):
    page = browser.new_page(viewport={"width": 360, "height": 780}, has_touch=True)
    page.goto(site_url + "?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.context.set_offline(True)
    page.evaluate("""async () => {
      const {info, idx} = soundData().W;
      const expected = new Map();
      for (const [word, record] of info) {
        if (record.conf === "g2p") continue;
        for (const phones of record.prons) {
          const vowels = phones.filter(p => /[012]$/.test(p));
          if (vowels.length < 2) continue;
          const key = vowels.slice(-2).map(p => p.slice(0, -1)).join(" ");
          if (!expected.has(key)) expected.set(key, new Set());
          expected.get(key).add(word);
        }
      }
      if (!expected.size || expected.size !== idx.echo.size) throw Error("Echo pair count");
      for (const [pair, words] of expected)
        if (JSON.stringify([...words]) !== JSON.stringify(idx.echo.get(pair)))
          throw Error("Echo membership or order changed for " + pair);

      // The first request must not walk the dictionary again.
      info[Symbol.iterator] = info.entries = info.keys = info.values = info.forEach =
        () => { throw Error("Unexpected full dictionary scan") };
      for (const accent of ["", "North", "Sung", "Merged", "PinPen", "Nonrhotic"]) {
        const result = await SoundSearch.run("running", {focus:"Vowel echoes", accent});
        if (!result.rows.length) throw Error("No echoes for running under " + accent);
      }
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_search_during_dictionary_startup(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 780}, has_touch=True)
    # Pause the first cooperative yield so this does not depend on host timing.
    page.add_init_script("""
      Object.defineProperty(window, "scheduler", {configurable:true, value:{
        yield() {
          delete window.scheduler;
          return new Promise(resolve => { window.resumeIndex = resolve });
        }
      }});
    """)
    page.goto(site_url + scope + "?w=forget", wait_until="domcontentloaded")
    page.wait_for_function("typeof window.resumeIndex === 'function'")
    assert page.evaluate("soundData().W === null")
    q = page.locator("#q")
    q.fill("morning")
    q.press("Enter")
    q.fill("still writing")
    expect(page.locator("#status")).to_have_attribute("data-state", "loading")
    page.evaluate("window.resumeIndex()")
    expect(page.locator("#status strong")).to_have_text("morning", timeout=30000)
    expect(q).to_have_value("still writing")
    assert page.evaluate("soundData().W.words.length === soundData().W.info.size")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_dictionary_startup_without_scheduler(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 320, "height": 740}, has_touch=True)
    page.add_init_script("""
      Object.defineProperty(window, "scheduler", {value:undefined});
      window.ticks = 0;
      document.addEventListener("DOMContentLoaded", () => {
        const timer = setInterval(() => window.ticks++, 16);
        window.RHYME_READY.then(() => clearInterval(timer));
      });
    """)
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
    assert page.evaluate("window.ticks") > 0
    page.context.set_offline(True)
    assert page.evaluate("""async () => {
      const {W} = soundData();
      const result = await SoundSearch.run("forget");
      return W.info.size === W.words.length && result.rows.some(row => row.word === "regret");
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_dictionary_shard_recovery(browser, site_url, scope):
    page = browser.new_page(service_workers="block")
    attempts = []

    def transient(route):
        attempts.append(route.request.url)
        if len(attempts) == 1:
            route.abort()
        else:
            route.continue_()

    page.route("**/data/words-2.json", transient)
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
    assert len(attempts) == 2
    assert page.evaluate("soundData().W.info.size") > 200000
    page.close()


def test_dictionary_cache_repair(browser, site_url):
    page = browser.new_page(viewport={"width": 360, "height": 780})
    page.goto(site_url + "?w=forget")
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
    # Change one spelling without changing the size, JSON syntax or record count.
    original = page.evaluate("""async () => {
      const url = "data/words-2.json";
      const name = (await caches.keys()).find(k => /^rhymer-[0-9a-f]{12}$/.test(k));
      const cache = await caches.open(name);
      const text = await (await cache.match(url)).text();
      const word = JSON.parse(text)[0][0];
      const changed = "~" + word.slice(1);
      await cache.put(url, new Response(text.replace(word, changed)));
      return word;
    }""")
    page.context.set_offline(True)
    page.reload()
    expect(page.locator(".err").first).to_contain_text("words-2.json", timeout=30000)
    assert page.evaluate("soundData().W === null")
    page.context.set_offline(False)
    page.reload()
    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
    assert page.evaluate("word=>soundData().W.info.has(word)", original)
    page.context.set_offline(True)
    page.reload()
    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
    assert page.evaluate("word=>soundData().W.info.has(word)", original)
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_dictionary_retry_keeps_draft_and_files(browser, site_url, scope):
    page = browser.new_page(service_workers="block", viewport={"width": 320, "height": 740}, has_touch=True)
    requests = []
    page.on("request", lambda r: requests.append(r.url.split("/")[-1]))
    page.route("**/data/manifest.json", lambda r: r.abort())
    page.route("**/data/words-2.json", lambda r: r.abort())
    page.goto(site_url + scope + "?w=forget")
    retry = page.get_by_role("button", name="Retry search")
    expect(retry).to_be_visible(timeout=30000)
    expect(page.locator("#status")).to_contain_text("words-2.json")
    assert page.evaluate("soundData().W === null")
    page.evaluate("window.samePage = true")
    page.locator("#q").fill("my next line")
    page.unroute("**/data/words-2.json")
    retry.tap()
    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
    expect(page.locator("#q")).to_have_value("my next line")
    expect(retry).to_have_count(0)
    assert requests.count("manifest.json") == 0
    assert requests.count("words-2.json") == 3, requests
    assert requests.count("words-0.json") == requests.count("lex.json") == 1
    assert page.evaluate("window.samePage")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_dictionary_retry_rejects_altered_lexicon(browser, site_url, scope):
    page = browser.new_page(service_workers="block")
    page.route("**/data/lex.json", lambda route: route.fulfill(json={"stop": []}))
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status")).to_contain_text("lex.json", timeout=30000)
    assert page.evaluate("soundData().W === null")
    page.unroute("**/data/lex.json")
    page.evaluate("""async () => {
      const first = window.ensureDictionary();
      const second = window.ensureDictionary();
      if (first !== second || second !== window.RHYME_READY) throw Error("Duplicate dictionary build");
      await Promise.all([first, second]);
    }""")
    page.context.set_offline(True)
    page.locator("#q").fill("morning")
    page.locator("#q").press("Enter")
    expect(page.locator("#status strong")).to_have_text("morning")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_pad_only_dictionary_retry(browser, site_url, scope):
    page = browser.new_page(service_workers="block", viewport={"width": 320, "height": 740}, has_touch=True)
    attempts = []
    def unavailable(route):
        attempts.append(route.request.url)
        route.abort()
    page.route("**/data/words-2.json", unavailable)
    page.goto(site_url + scope + "#pad")
    page.locator("#padPlan").fill("AA")
    draft = "Walk at night\nSee the light"
    page.locator("#pad").fill(draft)
    retry = page.get_by_role("button", name="Retry analysis")
    expect(retry).to_be_visible()
    assert retry.bounding_box()["height"] >= 48
    expect(page.locator("#padStats")).to_contain_text("words-2.json")
    assert page.evaluate("key=>localStorage.getItem(key)", "phone-rhymer-pad" if scope else "rhymer-pad") == draft
    assert len(attempts) == 2
    page.unroute("**/data/words-2.json")
    retry.tap()
    expect(page.locator("#scheme b")).to_have_text("AA", timeout=30000)
    expect(retry).to_have_count(0)
    expect(page.locator("#padPlan")).to_have_value("AA")
    expect(page.locator("#pad")).to_have_value(draft)
    expect(page.locator("#padStats")).to_contain_text("6 syllables")
    page.context.set_offline(True)
    page.locator("#pad").fill(draft + " tonight")
    expect(page.locator("#padStats")).to_contain_text("8 syllables")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_retry_mood_themes(browser, site_url, scope):
    page = browser.new_page(service_workers="block", viewport={"width": 320, "height": 740}, has_touch=True)
    page.route("**/data/themes.json", lambda route: route.abort())
    page.goto(site_url + scope + "?w=night")
    expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
    page.locator("#themebar .switch").tap()
    retry = page.get_by_role("button", name="Retry mood themes")
    expect(retry).to_be_visible()
    assert retry.bounding_box()["height"] >= 48
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    expect(page.locator("#theme option")).to_have_count(1)
    page.locator("#q").fill("draft, not submitted")
    page.unroute("**/data/themes.json")
    retry.tap()
    expect(page.locator('#theme option[value="love"]')).to_have_count(1)
    expect(retry).to_be_hidden()
    expect(page.locator("#q")).to_have_value("draft, not submitted")
    expect(page.locator("#status strong")).to_have_text("night")
    assert "w=night" in page.url
    page.locator("#q").fill("night")
    page.context.set_offline(True)
    page.locator("#theme").select_option("love")
    assert page.evaluate("""async () => {
      const {W} = soundData();
      const results = await SoundSearch.run("night", {theme:"love", only:true});
      return W.tsets.love.has("love") && results.rows.length > 0 &&
        results.rows.every(row => row.on);
    }""")
    expect(page.locator("#q")).to_have_value("night")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_stalled_mood_download(browser, site_url, scope):
    page = browser.new_page(service_workers="block", viewport={"width": 360, "height": 780}, has_touch=True)
    page.add_init_script("""const wait = window.setTimeout;
        window.setTimeout = (fn, ms, ...args) => wait(fn, ms === 4000 ? 25000 : ms, ...args);""")
    held = []
    page.route("**/data/themes.json", lambda route: held.append(route))
    page.goto(site_url + scope + "?w=forget", wait_until="domcontentloaded")
    expect(page.locator("#status strong")).to_have_text("forget", timeout=12000)
    assert len(held) == 1
    assert page.evaluate("Object.keys(soundData().W.themes).length === 0")
    page.evaluate("document.querySelector('#t-pad').click()")
    page.fill("#pad", "night\nlight")
    expect(page.locator("#scheme b")).to_have_text("AA")
    assert len(held) == 1
    held[0].continue_()
    page.unroute("**/data/themes.json")
    page.evaluate("document.querySelector('#t-rhymes').click()")
    page.locator("#themebar .switch").tap()
    expect(page.locator('#theme option[value="love"]')).to_have_count(1)
    expect(page.locator("#status strong")).to_have_text("forget")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_repeated_shard_stalls(browser, site_url, scope):
    page = browser.new_page(service_workers="block", viewport={"width": 320, "height": 740}, has_touch=True)
    held = []
    requests = []
    page.on("request", lambda request: requests.append(request.url.split("/")[-1]))
    page.route("**/data/words-2.json", lambda route: held.append(route))
    page.goto(site_url + scope + "?w=night", wait_until="domcontentloaded")
    retry = page.get_by_role("button", name="Retry search")
    for attempt in range(1, 3):
        expect(retry).to_be_visible(timeout=45000)
        expect(page.locator("#status")).to_contain_text("words-2.json")
        assert len(held) == attempt
        held[-1].abort()
        assert page.evaluate("soundData().W === null")
        if attempt == 1:
            page.locator("#q").fill("still writing")
        else:
            page.unroute("**/data/words-2.json")
        retry.tap()
    expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
    expect(page.locator("#q")).to_have_value("still writing")
    assert requests.count("words-0.json") == requests.count("lex.json") == 1
    assert requests.count("words-2.json") == 3
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_offline_cache_loss_reconnect(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 780}, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.wait_for_function("script => navigator.serviceWorker.controller?.scriptURL === script",
                           arg=site_url + scope + "sw.js")
    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
    # Apply a Chromium pressure notification and deterministically model
    # eviction. Clear the separate HTTP cache too; a successful HTTP-cache
    # fallback is not evidence that the app's Cache Storage entry survived.
    session = page.context.new_cdp_session(page)
    session.send("Network.enable")
    for name in ("words-2.json", "lex.json"):
        session.send("Memory.simulatePressureNotification", {"level": "critical"})
        assert page.evaluate("""async ([file,prefix]) => {
          const key = (await caches.keys()).find(k => new RegExp("^"+prefix+"[0-9a-f]{12}$").test(k));
          return (await caches.open(key)).delete("data/" + file);
        }""", [name,"phone-rhymer-" if scope else "rhymer-"])
        session.send("Network.clearBrowserCache")
        assert page.evaluate("""async ([file,prefix]) => {
          const key = (await caches.keys()).find(k => new RegExp("^"+prefix+"[0-9a-f]{12}$").test(k));
          return !(await (await caches.open(key)).match("data/" + file));
        }""", [name,"phone-rhymer-" if scope else "rhymer-"])
        page.context.set_offline(True)
        page.reload()
        expect(page.locator("#status")).to_contain_text(name, timeout=30000)
        assert page.evaluate("soundData().W === null")
        page.context.set_offline(False)
        page.get_by_role("button", name="Retry search").tap()
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        page.context.set_offline(True)
        page.reload()
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        assert page.evaluate("soundData().W.info.has('regret')")
        page.context.set_offline(False)
    session.detach()
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_stalled_related_search_retry(browser, site_url, scope):
    page = browser.new_page(service_workers="block", viewport={"width": 320, "height": 740}, has_touch=True)
    held = []
    page.route("**/assoc/vocab.json", lambda route: held.append(route))
    page.goto(site_url + scope + "?w=night")
    expect(page.locator('#results [data-w="light"]').first).to_be_visible(timeout=30000)
    page.locator("#themebar .switch").tap()
    retry = page.get_by_role("button", name="Retry search")
    expect(retry).to_be_visible(timeout=12000)
    assert len(held) == 1
    held.pop().abort()
    expect(page.locator('#results [data-w="light"]').first).to_be_visible()
    expect(page.locator("#status")).to_contain_text("Related data unavailable")
    assert retry.bounding_box()["height"] >= 48
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#q").fill("unfinished verse")
    page.unroute("**/assoc/vocab.json")
    retry.tap()
    expect(page.locator('#results [data-w="light"].on').first).to_be_visible()
    expect(page.locator("#q")).to_have_value("unfinished verse")
    expect(page.locator("#status strong")).to_have_text("night")
    expect(retry).to_have_count(0)
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_related_only_shard_retry(browser, site_url, scope):
    page = browser.new_page(service_workers="block")
    page.route("**/assoc/q-*.bin", lambda route: route.abort())
    page.goto(site_url + scope + "?w=night")
    expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
    page.select_option("#mode", "Related words only")
    expect(page.locator("#empty")).to_contain_text("could not load")
    expect(page.locator("#results .w")).to_have_count(0)
    page.unroute("**/assoc/q-*.bin")
    page.get_by_role("button", name="Retry search").click()
    expect(page.locator("#results h2").first).to_have_text("Related words")
    expect(page.locator("#status")).not_to_contain_text("unavailable")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_stalled_emotion_filter_retry(browser, site_url, scope):
    page = browser.new_page(service_workers="block", viewport={"width": 360, "height": 800}, has_touch=True)
    held = []
    page.route("**/data/feelings.json", lambda route: held.append(route))
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
    page.locator("#filters summary").first.tap()
    page.select_option("#emotion", "Grief")
    expect(page.locator("#status")).to_contain_text("Emotion vocabulary unavailable", timeout=12000)
    assert len(held) == 1
    held.pop().abort()
    expect(page.locator("#results .w")).to_have_count(0)
    page.unroute("**/data/feelings.json")
    page.get_by_role("button", name="Retry search").tap()
    expect(page.locator('#results [data-w="regret"]').first).to_be_visible()
    expect(page.locator('#results [data-w="jet"]')).to_have_count(0)
    expect(page.locator("#emotion")).to_have_value("Grief")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_corrupt_related_vectors_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=night")
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.reload()
    expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
    page.select_option("#mode", "Related words only")
    words = page.locator("#results .w")
    expect(words.first).to_be_visible(timeout=15000)
    original = words.all_inner_texts()
    # Correct size and readable as vectors, but unrelated to this dictionary.
    page.evaluate("""async prefix => {
      const name = (await caches.keys()).find(k => new RegExp("^"+prefix+"[0-9a-f]{12}$").test(k));
      const cache = await caches.open(name);
      const key = (await cache.keys()).find(r => r.url.includes('/assoc/q-'));
      const bytes = await (await cache.match(key)).arrayBuffer();
      await cache.put(key, new Response(new Uint8Array(bytes.byteLength)));
    }""", "phone-rhymer-" if scope else "rhymer-")
    page.context.set_offline(True)
    page.reload()
    expect(page.locator("#empty")).to_contain_text("could not load", timeout=30000)
    expect(words).to_have_count(0)
    page.context.set_offline(False)
    page.get_by_role("button", name="Retry search").tap()
    expect(words.first).to_be_visible(timeout=15000)
    assert words.all_inner_texts() == original
    page.context.set_offline(True)
    page.reload()
    expect(words.first).to_be_visible(timeout=30000)
    assert words.all_inner_texts() == original
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_wrong_emotion_and_phrase_content(browser, site_url, scope):
    page = browser.new_page(service_workers="block")
    page.route("**/data/feelings.json", lambda r: r.fulfill(json={"Grief": ["jet"]}))
    page.route("**/data/expressions.json", lambda r: r.fulfill(json={"never met": "IH1 T"}))
    page.goto(site_url + scope + "?w=forget")
    retry = page.get_by_role("button", name="Retry search")
    expect(retry).to_be_visible(timeout=30000)
    expect(page.locator("#status")).to_contain_text("Phrases unavailable")
    page.unroute("**/data/expressions.json")
    retry.click()
    expect(retry).to_have_count(0)
    assert page.evaluate("""async () => (await SoundSearch.run('forget', {kind:'Phrases'}))
        .rows.some(row => row.word === 'never met')""")
    page.locator("#filters summary").first.click()
    page.select_option("#emotion", "Grief")
    expect(page.locator("#status")).to_contain_text("Emotion vocabulary unavailable")
    page.unroute("**/data/feelings.json")
    retry.click()
    expect(page.locator('#results [data-w="regret"]').first).to_be_visible()
    expect(page.locator('#results [data-w="jet"]')).to_have_count(0)
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_definition_integrity_retry(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 320, "height": 740}, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.reload()
    row = page.locator('[data-w="regret"]').first
    expect(row).to_be_visible(timeout=30000)
    # A valid JSON response with the expected size and a changed gloss.
    page.evaluate("""async prefix => {
      const name = (await caches.keys()).find(k => new RegExp("^"+prefix+"[0-9a-f]{12}$").test(k));
      const cache = await caches.open(name);
      const url = 'data/definitions/r.json';
      const text = await (await fetch(url, {cache:"no-store"})).text();
      const altered = text.replace('sadness associated with some wrong', 'WRONG!! associated with some wrong');
      if (text === altered || text.length !== altered.length) throw Error('fixture');
      await cache.put(url, new Response(altered));
    }""", "phone-rhymer-" if scope else "rhymer-")
    page.context.set_offline(True)
    page.locator("#q").fill("unsent verse")
    row.tap()
    retry = page.get_by_role("button", name="Retry definition")
    expect(retry).to_be_visible()
    expect(page.locator(".senses")).to_have_attribute("aria-live", "polite")
    ax=page.context.new_cdp_session(page)
    ax.send("Accessibility.enable")
    root=ax.send("DOM.getDocument")["root"]["nodeId"]
    node=ax.send("DOM.querySelector",{"nodeId":root,"selector":".senses"})["nodeId"]
    ax_nodes=ax.send("Accessibility.getPartialAXTree",{"nodeId":node,"fetchRelatives":False})["nodes"]
    assert any(prop["name"]=="live" and prop["value"]["value"]=="polite"
               for n in ax_nodes for prop in n.get("properties",[])),ax_nodes
    ax.detach()
    expect(page.locator(".senses")).not_to_contain_text("WRONG!!")
    assert retry.bounding_box()["height"] >= 48
    options=page.get_by_role("button",name="Offline data options",exact=True)
    expect(options).to_be_visible()
    assert options.bounding_box()["height"]>=48
    page.evaluate("""()=>{window.packClicks=0;document.querySelector('#pack').addEventListener('click',()=>window.packClicks++,{capture:true})}""")
    options.tap()
    assert page.locator("#devicePanel").evaluate("el=>el.open")
    expect(page.locator("#devicePanel summary")).to_be_focused()
    assert page.evaluate("window.packClicks===0")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.context.set_offline(False)
    retry.press("Enter")
    expect(page.locator(".senses")).to_contain_text("sadness associated")
    expect(page.locator(".senses")).to_be_focused()
    expect(row).to_have_attribute("aria-expanded", "true")
    expect(page.locator("#q")).to_have_value("unsent verse")
    page.context.set_offline(True)
    page.reload()
    expect(page.locator(".senses")).to_contain_text("sadness associated", timeout=30000)
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_synonym_stall_retry(browser, site_url, scope):
    page = browser.new_page(service_workers="block", viewport={"width": 360, "height": 800}, has_touch=True)
    held = []
    page.route("**/definitions/l.json", lambda route: held.append(route))
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
    page.locator("#t-pad").tap()
    original = "Love in the night\nLight shines bright"
    page.fill("#pad", original)
    page.locator("#swapWords summary").first.tap()
    retry = page.get_by_role("button", name="Retry synonyms")
    expect(retry).to_be_visible(timeout=12000)
    assert len(held) == 1
    held[0].abort()
    page.unroute("**/definitions/l.json")
    assert retry.bounding_box()["height"] >= 48
    retry.tap()
    expect(page.locator("#swapResults")).to_contain_text("WordNet")
    expect(page.locator("#pad")).to_have_value(original)
    expect(page.locator("#swapPick")).to_have_value("love")
    page.close()


def test_shared_pending_definition(browser, site_url):
    page = browser.new_page(service_workers="block")
    held = []
    page.route("**/definitions/r.json", lambda route: held.append(route))
    page.goto(site_url + "?w=forget")
    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
    # Start four letters in one event loop turn and request R again before
    # any request finishes. The three-entry memory cache must not evict it.
    page.evaluate("""() => {
      for (const word of ['regret', 'upset', 'offset', 'quartet', 'reset'])
        document.querySelector('[data-w="'+word+'"]').click();
    }""")
    expect(page.locator(".senses details").first).to_be_attached()
    assert len(held) == 1
    held[0].continue_()
    expect(page.locator(".senses")).to_have_count(5)
    expect(page.locator(".senses")).to_contain_text(["WordNet"] * 5)
    assert len(held) == 1
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_offline_pack_repairs_existing_entries(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    page.evaluate("navigator.serviceWorker.ready")
    page.wait_for_function("!!navigator.serviceWorker.controller")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.locator("#devicePanel summary").tap()
    button = page.locator("#pack")
    state = page.locator("#packState")
    expect(state).to_contain_text("files left")
    saved_message = "Saved for offline"
    # Set up the complete pack before testing repair with touch.
    expect(button).to_be_enabled()
    button.click()
    expect(state).to_contain_text(re.compile(r"Checking offline files|Verified \d+ of|Saved for offline"))
    expect(state).to_contain_text(saved_message, timeout=60000)
    repair_label = "Check and repair offline data"
    expect(button).to_have_text(repair_label)
    damage_cache = """async prefix => {
      const name = (await caches.keys()).find(k => new RegExp("^"+prefix+"[0-9a-f]{12}$").test(k));
      const cache = await caches.open(name);
      const key = 'data/definitions/r.json';
      const bytes = new Uint8Array(await (await cache.match(key)).arrayBuffer());
      bytes[0] ^= 1;
      await cache.put(key, new Response(bytes));
    }"""
    page.evaluate(damage_cache,"phone-rhymer-" if scope else "rhymer-")
    page.context.set_offline(True)
    button.tap()
    expect(state).to_contain_text("incomplete", timeout=30000)
    page.context.set_offline(False)
    fetched = []
    page.on("request", lambda req: fetched.append(req.url) if "/data/" in req.url else None)
    button.tap()
    expect(state).to_contain_text(saved_message, timeout=30000)
    assert fetched == [site_url + scope + "data/definitions/r.json"], fetched
    page.context.set_offline(True)
    page.locator('[data-w="regret"]').first.tap()
    expect(page.locator(".senses")).to_contain_text("sadness associated")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_rare_endings_offline(browser, site_url, engine, scope):
    page = browser.new_page(viewport={"width": 320, "height": 780}, has_touch=True)
    page.goto(site_url + scope + "?w=purple")
    expect(page.locator("#status strong")).to_have_text("purple", timeout=30000)
    page.context.set_offline(True)
    for query, word, tag, count, gloss, source in [
        ("purple", "curple", "n", 2, "Scottish · The rear of a horse", "Wiktionary"),
        ("purple", "empurple", "v", 3, "purple hue", "Merriam-Webster"),
        ("silver", "chilver", "n", 2, "Dialect in England · A young female sheep", "Wiktionary"),
    ]:
        python_rows = engine.rhymes(query, verified_words=True, limit=5000)["perfect"]
        assert any(row["word"] == word for row in python_rows), word
        page.evaluate("""async ([query, word, pos, count]) => {
          const run = SoundSearch.run;
          const exact = {range:0, classification:'Perfect'};
          const rare = await run(query, {...exact, pos, rare:true});
          const matches = rare.rows.filter(row => row.word === word);
          if (matches.length !== 1 || matches[0].syl !== count ||
              matches[0].strength !== 100 || matches[0].m !== 2)
            throw Error('Wrong strict reading for ' + word);
          if (!(await run(word, exact)).rows.some(row => row.word === query))
            throw Error('Missing reverse match for ' + word);
          if ((await run(query, {...exact, freq:3})).rows.some(row => row.word === word))
            throw Error('Rare entry in common results for ' + word);
        }""", [query, word, tag, count])
        if query == "silver":
            page.fill("#q", query)
            page.locator("#go").tap()
        row = page.locator(f'#results [data-w="{word}"]')
        expect(row).to_contain_text("Rare")
        row.tap()
        info = row.locator("..").locator(".info")
        expect(info).to_contain_text(gloss)
        expect(info).to_contain_text(source)
        expect(info).not_to_contain_text("CMUdict")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        row.tap()
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_embedded_adjustments_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800})
    page.goto(site_url + scope + "?w=book")
    expect(page.locator("#status strong")).to_have_text("book", timeout=30000)
    page.context.set_offline(True)
    page.evaluate("""async () => {
      const run = async (q, accent) =>
        (await SoundSearch.run(q, {accent, focus:"Embedded", kind:"Words"})).rows;
      for (const [q, accent, word] of [
        ["pin", "PinPen", "pencil"], ["book", "North", "lucky"],
        ["cot", "Merged", "thoughtful"], ["good", "North", "bloodhound"],
        ["odd", "Nonrhotic", "hardly"],
        ["bid", "Flap", "bitter"],
      ]) {
        const plain = await run(q, "");
        const adjusted = await run(q, accent);
        const match = adjusted.find(x => x.word === word);
        if (plain.some(x => x.word === word) || !match?.regional ||
            match.type !== "Embedded") throw Error(accent + " lost " + word);
        const {strip,tail} = soundData();
        for (const row of adjusted) {
          const key = tail(row.adjustedQuery).map(strip).join(" ");
          const candidate = row.adjustedWord.map(strip);
          if (!(" "+candidate.join(" ")+" ").includes(" "+key+" ") ||
              tail(row.adjustedWord).map(strip).join(" ") === key)
            throw Error("False embedded match " + row.word);
        }
      }
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_northern_secondary_stress_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 320, "height": 780}, has_touch=True)
    page.goto(site_url + scope + "?w=potluck")
    expect(page.locator("#status strong")).to_have_text("potluck", timeout=30000)
    page.context.set_offline(True)
    page.locator("#filters summary").first.tap()
    page.select_option("#accent", "North")
    page.locator('#results [data-w="book"]').first.tap()
    info = page.locator("#results .info").first
    expect(info).to_contain_text("Adjusted search")
    expect(info).not_to_contain_text("Adjusted result")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("""async () => {
      const lookup = async (q, w, accent, range=24) =>
        (await SoundSearch.run(q, {accent, range, kind:"Words"})).rows.find(x=>x.word===w);
      for (const [a,b] of [["book","potluck"], ["book","moonstruck"],
                           ["good","lifeblood"], ["look","starstruck"],
                           ["childhood","lifeblood"], ["book","woodchuck"]]) {
        for (const [q,w] of [[a,b],[b,a]]) {
          const row = await lookup(q,w,"North");
          if (!row?.regional || row.strength !== 82 ||
              await lookup(q,w,"North",0) || await lookup(q,w,""))
            throw Error("Secondary mismatch " + q + " / " + w);
          const original = q===b ? row.original : row.raw;
          const adjusted = q===b ? row.adjustedQuery : row.adjustedWord;
          if (!original.includes("AH2") || !adjusted.includes("UH2"))
            throw Error("Lost stress " + b);
        }
      }
      const weak = await lookup("above","love","North");
      if (!weak || weak.adjustedQuery[0] !== "AH0") throw Error("Changed schwa");
    }""")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_embedded_explanation_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 320, "height": 780}, has_touch=True)
    page.goto(site_url + scope + "?w=book")
    expect(page.locator("#status strong")).to_have_text("book", timeout=30000)
    page.context.set_offline(True)
    page.locator("#filters summary").first.tap()
    page.evaluate("""() => {
      document.querySelector("#start").value = "L";
      document.querySelector("#end").value = "IY";
      document.querySelector("#accent").value = "North";
    }""")
    page.select_option("#focusSound", "Embedded")
    page.locator('#results [data-w="lucky"]').tap(timeout=10000)
    info = page.locator("#results .info").first
    expect(info).to_contain_text("UH K within L UH K IY")
    expect(info).to_contain_text("Adjusted result")
    expect(info).not_to_contain_text("Adjusted search")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()


def test_embedded_index_offline(browser, site_url):
    page = browser.new_page(viewport={"width": 320, "height": 780}, has_touch=True)
    page.goto(site_url + "?w=book")
    page.wait_for_selector("#status[data-state=done]", timeout=30000)
    page.context.set_offline(True)
    page.evaluate("""async () => {
      const {W,isV} = soundData();
      const expected = new Map();
      for (const [id,word] of W.words.entries()) {
        const record = W.info.get(word);
        if (record.conf === "g2p") continue;
        for (const ph of record.prons) {
          ph.forEach((p,i) => {
            if (!isV(p)) return;
            const key = p + " " + (ph[i+1] || "");
            if (!expected.has(key)) expected.set(key,new Set());
            expected.get(key).add(id);
          });
        }
      }
      if (!expected.size) throw Error("Missing embedded reference data");
      for (const [vowel,next] of W.idx.embedded) {
        for (const [phone,ids] of next) {
          const key = vowel + " " + (phone || "");
          if (!expected.has(key) || JSON.stringify([...expected.get(key)]) !== JSON.stringify(ids))
            throw Error("Incorrect embedded bucket " + key);
          expected.delete(key);
        }
      }
      if (expected.size) throw Error("Missing embedded bucket " + expected.keys().next().value);
      const fail = () => { throw Error("Embedded search scanned dictionary"); };
      W.info[Symbol.iterator] = W.words[Symbol.iterator] = fail;
      for (const [q,word] of [["cat","cattle"], ["see","season"]]) {
        const {rows} = await SoundSearch.run(q,{focus:"Embedded",kind:"Words"});
        if (!rows.some(row => row.word === word)) throw Error("Missing " + word);
      }
    }""")
    page.close()


@pytest.mark.parametrize("width", [320, 360, 412])
@pytest.mark.parametrize("scope", ["", "phone/"])
def test_opening_vowel_and_first_syllable_offline(browser, site_url, scope, width):
    context = browser.new_context(viewport={"width": width, "height": 800}, has_touch=True)
    page = context.new_page()
    page.goto(site_url + scope + "?w=cat")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.wait_for_function("!!navigator.serviceWorker.controller")
    context.set_offline(True)
    page.tap("#filters summary")
    page.select_option("#focusSound", "Opening vowel")
    expect(page.locator('[data-w="cab"]')).to_be_visible()
    page.select_option("#focusSound", "First syllable")
    row = page.locator('[data-w="cattle"]')
    row.tap()
    expect(row.locator("..").locator(".info")).to_contain_text("K AE T · estimated boundary")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate(r"""async () => {
        const list = async (word, focus, settings) => (await SoundSearch.run(word,
           {focus, kind:"Words", ...settings})).rows;
        const check = (rows, include, exclude, label) => {
            const words = new Set(rows.map(row => row.word));
            if (!include.every(w=>words.has(w)) || exclude.some(w=>words.has(w)))
                throw Error("Unexpected opening matches for " + label);
        };
        check(await list("cat", "Opening vowel"), ["cab","catnip"], ["kit"], "cat/vowel");
        check(await list("cat", "First syllable"), ["catnip","cattle"], ["cab","cater"], "cat/syllable");
        check(await list("pack", "First syllable"), ["packet"], ["path"], "lax vowel");
        check(await list("read", "First syllable", {pron:"0"}), ["red"], ["reed"], "chosen reading");
        check(await list("read", "First syllable"), ["red","reed"], [], "alternate readings");
        check(await list("pin", "Opening vowel", {accent:"PinPen"}), ["pen"], [], "merger");
        check(await list("pin", "Opening vowel"), ["pink"], ["pen"], "separate vowels");
        check(await list("cats cry", "First syllable", {kind:"My lyric lines",
              lyrics:"cats sleep\ncat sleeps\ncab parked"}), ["cats sleep"],
              ["cat sleeps","cab parked"], "first word boundary");
        check(await list("cat", "Opening vowel", {mode:"Related words only"}),
              [], ["cab"], "related only");
        const restricted = await list("cat", "First syllable", {kind:"Words", syl:"2"});
        if (!restricted.length || restricted.some(row => row.syl !== 2 || row.type !== "First syllable"))
            throw Error("Syllable filter or result label failed");
    }""")
    context.close()


@pytest.mark.parametrize("width", [320, 360, 412])
@pytest.mark.parametrize("scope", ["", "phone/"])
def test_opening_matches_require_first_word_reading(browser, site_url, scope, width):
    with browser.new_context(viewport={"width": width, "height": 800}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + scope + "?w=night")
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
        context.set_offline(True)
        page.tap("#filters summary")
        page.select_option("#focusSound", "First syllable")
        page.fill("#q", "qxzqzq cat")
        page.press("#q", "Enter")
        expect(page.locator("#status strong")).to_have_text("qxzqzq cat")
        expect(page.locator("#status")).to_have_attribute("data-state", "empty")
        expect(page.locator("#empty")).to_contain_text("first word")
        expect(page.locator("#status")).to_contain_text("Unknown words: qxzqzq")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.evaluate("""async () => {
            const search = (query, focus, readAs) => SoundSearch.run(query, {
                focus, readAs, kind: 'Words', range: 100
            });
            for (const focus of ['Beginning', 'Alliteration', 'Opening vowel', 'First syllable']) {
                const missing = await search('qxzqzq cat', focus);
                if (missing.rows.length || !missing.missing.includes('qxzqzq'))
                    throw Error('Used a later word as the opening: ' + focus);
                const fixed = await search('qxzqzq cat', focus, 'cat night');
                if (!fixed.rows.some(r => r.word === 'catnip'))
                    throw Error('Explicit reading did not recover the opening: ' + focus);
            }
            const end = await search('qxzqzq cat', 'End rhyme');
            if (!end.rows.some(r => r.word === 'hat' && r.strength === 100))
                throw Error('The valid ending was lost');
            for (const [readAs, match, other, opening] of [
                ['red night', 'red', 'reed', 'R EH D'],
                ['reed night', 'reed', 'red', 'R IY D'],
            ]) {
                const {rows} = await search('read night', 'First syllable', readAs);
                if (!rows.some(r => r.word === match && r.opening === opening) ||
                    rows.some(r => r.word === other))
                    throw Error('First word boundary ignored for ' + readAs);
            }
        }""")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_marked_and_possible_unmarked_broken_rhymes_offline(browser, site_url, scope):
    context = browser.new_context(viewport={"width": 320, "height": 800}, has_touch=True)
    page = context.new_page()
    page.goto(site_url + scope + "#pad")
    page.wait_for_function("!!navigator.serviceWorker.controller")
    context.set_offline(True)
    pad = page.locator("#pad")
    song = ("I saw the king-\ndom on the rise\nI heard a wing\n\n"
            "We watch the cat\nnip growing wild\nI wear a hat\n\n"
            "The cool day\nlight across the hills\n\nAfter the rain came the bay\n\n"
            "I drew some-\nthing in the mud")
    pad.fill(song)
    page.locator("#beats summary").tap()
    notes = page.locator("#beats .links")
    expect(notes).to_contain_text("Broken rhyme on lines 1–2 · king-dom · “king” rhymes with “wing” on line 3")
    expect(notes).to_contain_text("Possible broken rhyme on lines 5–6 · cat-nip · “cat” rhymes with “hat” on line 7")
    expect(notes).not_to_contain_text("day-light")
    expect(notes).to_contain_text("Broken word on lines 14–15 · some-thing")
    expect(pad).to_have_value(song)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    pad.fill("I saw the king\ndom on the rise\nI noticed a bluff")
    expect(notes).to_have_text("")
    context.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_match_details_explain_the_selected_sound_offline(browser, site_url, scope):
    with browser.new_context(viewport={"width": 320, "height": 780}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + scope + "?w=cat")
        expect(page.locator("#status strong")).to_have_text("cat", timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.locator("#filters summary").tap()

        for focus, word, sound in [
            ("Assonance", "hat", "Shared ending vowels · AE"),
            ("Consonance", "hat", "Shared ending consonants · T"),
            ("Beginning", "cap", "Shared first sounds · K AE"),
            ("End rhyme", "hat", "AE T → AE T"),
        ]:
            page.select_option("#focusSound", focus)
            row = page.locator(f'#results [data-w="{word}"]')
            row.tap(timeout=8000)
            info = row.locator("..").locator(".info")
            expect(info.locator("strong").first).to_contain_text(sound)
            expect(info.locator("strong").first).to_contain_text("/100")
            expect(info.locator(".pronunciation")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        page.fill("#q", "forget")
        page.press("#q", "Enter")
        expect(page.locator("#status strong")).to_have_text("forget")
        regret = page.locator('#results [data-w="regret"]')
        regret.tap(timeout=8000)
        pronunciation = regret.locator("..").locator(".pronunciation")
        expect(pronunciation).to_have_attribute("title", "Estimated syllable breaks")
        assert len(pronunciation.inner_text().split(" · ")) == 2
        expect(regret).to_contain_text("2 syll.")

        page.evaluate("""async () => {
          for (const [query, word] of [["bet", "debt"], ["night", "knight"], ["right", "write"]]) {
            const {rows} = await SoundSearch.run(query, {kind:"Words", range:0});
            const match = rows.find(row => row.word === word);
            if (match?.strength !== 100) throw Error("Missing silent-letter match " + query + " / " + word);
          }
        }""")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_all_available_word_details_open_in_one_tap(browser, site_url, scope):
    base = site_url + scope
    with browser.new_context(viewport={"width": 320, "height": 780}, has_touch=True) as context:
        page = context.new_page()
        page.goto(base + "?w=not")
        page.wait_for_function("script => navigator.serviceWorker.controller?.scriptURL === script",
                               arg=base + "sw.js")
        expect(page.locator("#status strong")).to_have_text("not", timeout=30000)
        hot = page.locator('#results .w[data-w="hot"]')
        # Load the reference on the first tap, not by an extra button.
        hot.tap()
        info = hot.locator("..").locator(".info")
        senses = info.locator(".senses")
        expect(senses.get_by_role("link", name="WordNet 3.0 · Princeton University")).to_be_visible(timeout=30000)
        expected = page.evaluate("async () => (await (await fetch('data/definitions/h.json')).json()).hot.length")
        assert expected > 1
        expect(senses.locator("details[open]")).to_have_count(expected)
        expect(senses.locator("details")).to_have_count(expected)
        expect(info.locator(".pronunciation")).to_be_visible()
        expect(info.locator("strong").first).to_contain_text("100/100")
        expect(info).to_contain_text("adjective")
        expect(info.get_by_text("Best match points", exact=False)).to_be_visible()
        assert senses.get_by_text("Antonyms · cold", exact=True).count() >= 1
        assert all(node.is_visible() for node in senses.get_by_text("Antonyms · cold", exact=True).all())
        expect(senses.get_by_role("list", name="Usage examples").first).to_be_visible()
        expect(senses.get_by_text("Synonyms", exact=False).first).to_be_visible()
        # Collapsing an individual sense or the entire word remains optional.
        senses.locator("summary").last.tap()
        expect(senses.locator("details[open]")).to_have_count(expected - 1)
        hot.tap()
        expect(info).to_have_count(0)
        # An already downloaded word exposes every available sense offline too.
        context.set_offline(True)
        hot.tap()
        expect(senses.locator("details[open]")).to_have_count(expected)
        expect(info.get_by_text("Best match points", exact=False)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        hot.tap()
        expect(info).to_have_count(0)
        page.fill("#q", "go")
        page.press("#q", "Enter")
        expect(page.locator("#status strong")).to_have_text("go")
        bow = page.locator('#results .w[data-w="bow"]')
        bow.tap()
        details = bow.locator("..").locator(".info")
        expect(details.locator(".pronunciation")).to_be_visible()
        expect(details.get_by_text("Other readings", exact=False)).to_be_visible()
        expect(details.get_by_text("Best match points", exact=False)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_dictionary_reference_exposes_senses_and_base_forms_offline(browser, site_url, scope):
    context = browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True)
    page = context.new_page()
    page.goto(site_url + scope + "?w=sent")
    page.wait_for_function("!!navigator.serviceWorker.controller")

    def show(word, result):
        page.fill("#q", word)
        page.press("#q", "Enter")
        expect(page.locator("#status strong")).to_have_text(word)
        if scope:
            if not page.locator("#filters").evaluate("el=>el.open"):
                page.tap("#filters summary")
            page.fill("#start",{"went":"W","plates":"P","hot":"HH","cat":"K"}[result])
            page.press("#start","Tab")
        row = page.locator(f'[data-w="{result}"]')
        row.tap(timeout=8000)
        return row.locator("..").locator(".info")

    go = show("sent", "went")
    expect(go.locator(".senses")).to_contain_text("go · base verb")
    expect(go.get_by_role("link", name="WordNet 3.0 · Princeton University")).to_be_visible()

    plates = show("dates", "plates")
    expect(plates.locator(".senses")).to_contain_text("plate · base noun")

    hot = show("not", "hot")
    expect(hot.locator(".senses")).to_contain_text("Antonyms · cold")
    expect(hot.get_by_role("list", name="Usage examples").first).to_be_attached()
    expect(hot.locator(".senses")).to_contain_text("Synonyms")
    expect(hot.locator("strong").first).to_contain_text("100/100")
    expect(hot).to_contain_text("adjective")

    cat = show("hat", "cat")
    expect(cat.locator(".senses")).to_contain_text("Related expressions · true cat")

    show("not", "hot")
    context.set_offline(True)
    page.reload()
    expect(page.locator('[data-w="hot"]')).to_have_attribute("aria-expanded", "true", timeout=30000)
    expect(page.locator(".senses")).to_contain_text("Antonyms · cold")
    expect(show("sent", "went").locator(".senses")).to_contain_text("go · base verb")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    context.close()


@pytest.mark.parametrize("width", [320, 360, 412])
def test_closed_compound_spellings_and_senses_offline(browser, site_url, engine, width):
    pairs = [
        ("worker", "coworker", "co-worker", "an associate that one works with", "noun", "n"),
        ("fire", "ceasefire", "cease-fire", "a state of peace agreed to between opponents", "noun", "n"),
        ("cover-up", "coverup", "cover-up", "concealment that attempts", "noun", "n"),
        ("nation", "nondiscrimination", "non-discrimination", "fairness in treating people", "noun", "n"),
        ("non-negotiable", "nonnegotiable", "non-negotiable", "cannot be changed by discussion", "adj", "adj"),
        ("time-out", "timeout", "time-out", "a brief suspension of play", "noun", "n"),
        ("off-line", "offline", "off-line", "not connected to a computer network", "adj", "adj"),
    ]
    with browser.new_context(viewport={"width": width, "height": 800}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + "?w=worker")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        assert page.evaluate("""async () => (await Promise.all(
            ['c', 'n', 'o', 't'].map(async initial => (await fetch('data/definitions/' + initial + '.json')).ok)
        )).every(Boolean)""")
        context.set_offline(True)

        for query, closed, hyphenated, definition, part, tag in pairs:
            # A word is excluded from its own result list. Where only two
            # exact spellings exist, search each form to verify the other.
            searches = [(query, closed), (closed if query == hyphenated else query, hyphenated)]
            for head, result_word in searches:
                rows = page.evaluate("""async ([query, tag]) => (await SoundSearch.run(query, {
                    kind: "Words", range: 0, pos: tag
                })).rows.map(({word, strength}) => [word, strength])""", [head, tag])
                assert rows.count([result_word, 100]) == 1, (head, result_word)
                result = engine.rhymes(head, limit=5000, verified_words=True, pos=[tag])
                assert [row["word"] for row in result["perfect"]].count(result_word) == 1
            assert engine.info[closed]["prons"] == engine.info[hyphenated]["prons"]
            senses = page.evaluate("""async term => {
                const data = await (await fetch('data/definitions/' + term[0] + '.json')).json();
                return [data[term], data._spellings?.[term]];
            }""", closed)
            assert senses[1] == hyphenated
            assert senses[0] and all(sense[0] == part for sense in senses[0])
            assert any(definition in sense[1] for sense in senses[0])

        row = page.locator('#results [data-w="coworker"]')
        row.tap(timeout=15000)
        senses = row.locator("..").locator(".senses")
        expect(senses).to_contain_text("Also spelled co-worker")
        expect(senses).to_contain_text("colleague")
        expect(senses.get_by_role("link", name="WordNet 3.0 · Princeton University")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_result_definition_lookup_sends_only_the_chosen_word(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 320, "height": 800}, has_touch=True)
    requests = []

    def dictionary(route):
        requests.append(route.request.url)
        headers = {"access-control-allow-origin": "*"}
        if len(requests) == 1:
            route.fulfill(status=503, headers=headers)
        else:
            route.fulfill(status=200, headers=headers, json={"en": [{
                "language": "English", "partOfSpeech": "Verb",
                "definitions": [{"definition": "Contraction of cannot.<script>Do not show</script>"}],
            }]})

    page.route("https://en.wiktionary.org/api/rest_v1/page/definition/**", dictionary)
    page.goto(site_url + scope + "?w=plant")
    expect(page.locator("#status strong")).to_have_text("plant", timeout=30000)
    page.tap("#filters summary")
    page.fill("#start", "K")
    page.locator("#start").press("Tab")
    if not scope:
        expect(page.locator("#status")).to_contain_text("8 results")
    result = page.locator("[data-w=\"can't\"]")
    result.tap(timeout=8000)
    box = result.locator("..").locator(".senses")
    control = box.get_by_role("button", name="Look up on Wiktionary")
    expect(control).to_be_visible()
    assert not requests
    control.tap()
    retry = box.get_by_role("button", name="Retry Wiktionary lookup")
    expect(retry).to_be_visible()
    retry.tap()
    expect(box).to_contain_text("Contraction of cannot.")
    expect(box).not_to_contain_text("Do not show")
    assert len(requests) == 2 and all(url.endswith("/can't") or url.endswith("/can%27t") for url in requests)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()


def test_common_lexical_matches_keep_their_place_as_search_widens(browser, site_url):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + "?w=sent")
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.context.set_offline(True)
    page.evaluate("""async () => {
        const checks = [["sent", "went"], ["glove", "above"], ["night", "light"], ["forget", "regret"]];
        for (const [word, expected] of checks) {
            const {rows: exact} = await SoundSearch.run(word, {range:0});
            const keys = new Set(exact.map(row => row.word));
            for (const range of [0, 24, 46, 100]) {
                const {rows} = await SoundSearch.run(word, {range});
                const match = rows.find(x => x.word === expected);
                if (!rows.slice(0,12).includes(match) || match.strength !== 100)
                    throw Error(`Buried exact result ${word} / ${expected} at ${range}`);
                if (rows.filter(x => x.strength === 100).some(x => !keys.has(x.word)) ||
                    rows.filter(x => x.strength === 100).length !== keys.size ||
                    rows.slice(0,keys.size).some(x => x.strength !== 100))
                    throw Error(`Exact matches changed after widening ${word} at ${range}`);
                if (SoundSearch.ranking(match).some(([label]) => label === "Common function word"))
                    throw Error(`Function-word penalty on ${expected}`);
            }
        }
    }""")
    page.close()


def test_phone_layout_and_numbered_reference_words(browser, site_url):
    context = browser.new_context(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True)
    page = context.new_page()
    page.goto(site_url + "?w=forget")
    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
    layout = page.evaluate(r"""() => {
        for (let i = 0; i < 25; i++) {
            const further = document.querySelector('#results .next');
            if (!further) break;
            further.click();
        }
        const result = [...document.querySelectorAll('#results .rhyme-row')];
        const sample = {};
        let sequential = true, fit = true;
        for (const [i, row] of result.entries()) {
            const word = row.querySelector('.w'), count = word.querySelector(':scope > small');
            const box = word.getBoundingClientRect(), label = count.getBoundingClientRect();
            fit &&= label.left >= box.left && label.right <= box.right + 1;
            sequential &&= row.value === i + 1 && row.firstElementChild.textContent === String(i + 1);
            sample[word.dataset.w] = count.textContent;
        }
        const luminance = rgb => rgb.match(/[\d.]+/g).slice(0,3).map(Number)
            .map(v => v / 255).map(v => v <= .04045 ? v / 12.92 : ((v+.055)/1.055)**2.4)
            .reduce((a,v,i) => a+v*[.2126,.7152,.0722][i],0);
        const contrast = (a,b) => {
            const light = [luminance(a),luminance(b)].sort((x,y) => y-x);
            return (light[0]+.05)/(light[1]+.05);
        };
        const background = getComputedStyle(document.body).backgroundColor;
        const wordStyle = getComputedStyle(result[0].querySelector('.w'));
        const cardStyle = getComputedStyle(result[0]);
        return {count: result.length, sample, sequential, fit, background,
            border: cardStyle.borderTopStyle, contrast: contrast(wordStyle.color,cardStyle.backgroundColor)};
    }""")
    assert layout["count"] > 60 and layout["sequential"] and layout["fit"]
    assert layout["background"] == "rgb(238, 227, 209)"
    assert layout["border"] == "solid" and layout["contrast"] >= 4.5
    counts = {"regret": "2 syll.", "upset": "2 syll.", "debt": "1 syll.",
              "cigarette": "3 syll.", "silhouette": "3 syll.", "better yet": "3 syll."}
    assert {word: layout["sample"].get(word) for word in counts} == counts
    result = page.locator('[data-w="regret"]')
    result.tap()
    detail_id = result.get_attribute("aria-controls")
    expect(page.locator(f"#{detail_id}")).to_contain_text("100/100")
    page.tap("#filters summary")
    page.check("#large")
    page.check("#night")
    for width, height in [(320, 740), (800, 360), (360, 800)]:
        page.set_viewport_size({"width": width, "height": height})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        for control in ["#go", "#filters summary", "#themebar .switch", "#t-pad"]:
            box = page.locator(control).bounding_box()
            assert box["height"] >= 44, (control, width, box)
    page.tap("#t-pad")
    page.fill("#pad", "A dark night\nA bright light\nWords that rhyme inside the line")
    expect(page.locator("#scheme b")).to_contain_text("AA")
    page.set_viewport_size({"width": 800, "height": 360})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.tap("#t-line")
    page.fill("#prevLine", "The last line ends at night")
    page.tap("#lineGo")
    expect(page.locator("#lineStatus")).to_contain_text("night")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    context.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_documented_slang_works_in_search_analysis_and_reference_offline(browser, site_url, engine, scope):
    from build_index import INFORMAL_WORDS

    context = browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True)
    page = context.new_page()
    page.goto(site_url + scope + "?w=fresh")
    page.wait_for_function("!!navigator.serviceWorker.controller")
    context.set_offline(True)
    row = page.locator('#results [data-w="sesh"]')
    row.tap(timeout=8000)
    expect(row).to_contain_text("Informal")
    box = row.locator("..").locator(".senses")
    expect(box).to_contain_text("time spent practicing")
    expect(box.get_by_role("link", name="Cambridge Dictionary")).to_have_attribute(
        "href", INFORMAL_WORDS["sesh"]["url"])

    pairs = [("aight", "night"), ("sesh", "fresh"), ("yeet", "beat"), ("rizz", "fizz"),
             ("sus", "fuss"), ("hella", "umbrella"), ("gonna", "wanna"), ("gotta", "sonata"),
             ("sorta", "aorta")]
    for word, peer in pairs:
        for a, b in [(word, peer), (peer, word)]:
            result = engine.rhymes(a, limit=5000, verified_words=True)
            assert b in {record["word"] for record in result["perfect"]}, (a, b)
    for word, data in INFORMAL_WORDS.items():
        assert engine.verified_result_word(word)
        assert data["phones"] in engine.info[word]["prons"]
    page.evaluate(r"""async ({pairs, entries}) => {
        for (const [a, b] of pairs) for (const [query, peer] of [[a,b],[b,a]]) {
            const {rows} = await SoundSearch.run(query, {kind:"Words", range:0});
            if (!rows.some(x => x.word === peer && x.strength === 100))
                throw Error(`Missing documented rhyme ${query} / ${peer}`);
        }
        for (const [word, entry] of Object.entries(entries)) {
            const result = await SoundSearch.run(word, {kind:"Words", range:0});
            if (result.estimated || !result.informal || !result.variants.some(p => p.join(" ") === entry.phones))
                throw Error(`Incorrect informal reading ${word}`);
        }
        const alias = await SoundSearch.run("bussin", {kind:"Words"});
        if (alias.reading !== "bussin'" || alias.estimated) throw Error("Missing apostrophe alias");
        const clean = await SoundSearch.run("dead ass", {kind:"Words", range:100, clean:true});
        if (clean.rows.some(x => x.word === "deadass")) throw Error("Explicit word leaked");
        if (SoundSearch.hasProfanity('class') || !SoundSearch.hasProfanity('deadass'))
            throw Error("Wrong profanity word boundary");
    }""", {"pairs": pairs, "entries": INFORMAL_WORDS})
    page.tap("#t-pad")
    song = "We said aight\nWe walked at night\n\nThis dinner is bussin"
    page.fill("#pad", song)
    expect(page.locator("#scheme")).to_contain_text("AA")
    expect(page.locator("#padStats")).to_contain_text("Read with apostrophes: bussin'")
    expect(page.locator("#pad")).to_have_value(song)
    context.close()


def test_isolated_phone_preview(browser, site_url):
    ctx=browser.new_context(viewport={"width":360,"height":800},has_touch=True,is_mobile=True)
    pg=ctx.new_page()
    errors=[]
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(site_url+"#pad")
    pg.evaluate("navigator.serviceWorker.ready")
    pg.wait_for_function("!!navigator.serviceWorker.controller")
    pg.fill("#pad","Original song")
    expect(pg.locator("#padStats")).to_contain_text("1 line")
    pg.tap("#versions summary")
    # Confirm the manual stable-site fixture before a navigation can autosave it.
    pg.locator("#snapshot").click()
    expect(pg.locator("#versions p[role=status]")).to_have_text("Version saved.")
    expect(pg.locator("#versions details summary")).to_contain_text("Saved · Original song")
    pg.goto(site_url+"phone/?w=forget")
    expect(pg.locator(".testflag")).to_be_visible()
    expect(pg.locator("[data-w=regret]")).to_be_visible(timeout=30000)
    pg.wait_for_function("navigator.serviceWorker.controller?.scriptURL.endsWith('/phone/sw.js')",timeout=30000)
    pg.tap("#t-pad")
    expect(pg.locator("#pad")).to_have_value("")
    assert pg.evaluate("JSON.parse(localStorage.getItem('rhymer-snapshots-v1'))[0].text") == "Original song"
    assert pg.evaluate("localStorage.getItem('phone-rhymer-snapshots-v1')") is None
    pg.fill("#pad","A song of my own\nI walked home alone")
    pg.tap("#versions summary")
    pg.evaluate("window.dispatchEvent(new Event('pagehide'))")
    expect(pg.locator("#versions details summary")).to_contain_text("Auto")
    pg.tap("#snapshot")
    expect(pg.locator("#versions details summary")).to_contain_text("Saved")
    pg.on("dialog",lambda dialog:dialog.accept())
    pg.set_input_files("#importLyrics",{"name":"test.txt","mimeType":"text/plain","buffer":b"Another song"})
    expect(pg.locator("#pad")).to_have_value("Another song")
    pg.tap("#versions details summary")
    pg.tap("#versions details button")
    expect(pg.locator("#pad")).to_have_value("A song of my own\nI walked home alone")
    ctx.set_offline(True)
    pg.reload()
    expect(pg.locator("#pad")).to_have_value("A song of my own\nI walked home alone",timeout=30000)
    pg.goto(site_url+"#pad")
    expect(pg.locator("#pad")).to_have_value("Original song",timeout=30000)
    expect(pg.locator("#versions")).to_have_attribute("open","")
    expect(pg.locator("#versions details summary")).to_contain_text("Saved · Original song")
    pg.goto(site_url+"phone/#pad")
    pg.evaluate("""() => {
      for(let i=0;i<22;i++) {
        document.querySelector('#pad').value='Song '+i;
        window.dispatchEvent(new Event('pagehide'));
      }
    }""")
    expect(pg.locator("#versions")).to_have_attribute("open","")
    expect(pg.locator("#versions")).to_contain_text("A song of my own")
    expect(pg.locator("#versions details summary").filter(has_text="Auto ·")).to_have_count(20)
    assert not errors,errors
    ctx.close()


@pytest.mark.parametrize("fault", ["corrupt", "quota"])
@pytest.mark.parametrize("scope", ["", "phone/"])
def test_draft_import_requires_a_saved_backup(browser, site_url, fault, scope):
    context = browser.new_context(viewport={"width": 320, "height": 800}, has_touch=True)
    page = context.new_page()
    page.goto(site_url + scope + "#pad")
    page.fill("#pad", "Original lyrics\nKeep these exact words")
    page.tap("#versions summary")
    prefix = "phone-" if scope else ""
    page.evaluate("""({fault,prefix}) => {
        const key = prefix+'rhymer-snapshots-v1';
        const setItem = Storage.prototype.setItem;
        if (fault === 'corrupt') localStorage.setItem(key, '{unreadable');
        else Storage.prototype.setItem = function(name, value) {
            if (name === key) throw new DOMException('Full', 'QuotaExceededError');
            return setItem.call(this, name, value);
        };
    }""", {"fault":fault,"prefix":prefix})
    incoming = {"name": "song.txt", "mimeType": "text/plain", "buffer": b"Verse\nNew line"}
    page.on("dialog", lambda dialog: dialog.accept())
    page.set_input_files("#importLyrics", incoming)
    warning = "Cannot read draft history" if fault == "corrupt" else "Version not saved"
    expect(page.locator("#versions [role=status]")).to_contain_text(warning)
    expect(page.locator("#pad")).to_have_value("Original lyrics\nKeep these exact words")
    stored = page.evaluate("key=>localStorage.getItem(key)",prefix+"rhymer-snapshots-v1")
    assert stored == ("{unreadable" if fault == "corrupt" else None)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    context.close()


@pytest.mark.parametrize("fault", ["corrupt", "quota"])
@pytest.mark.parametrize("scope", ["", "phone/"])
def test_clear_preserves_draft_when_history_cannot_be_saved(browser, site_url, fault, scope):
    context = browser.new_context(viewport={"width": 320, "height": 800}, has_touch=True)
    page = context.new_page()
    page.goto(site_url + scope + "#pad")
    page.wait_for_function("navigator.serviceWorker.controller !== null")
    context.set_offline(True)
    original = "Keep the exact first line\nKeep the whole song"
    pad = page.locator("#pad")
    clear = page.locator("#padClear")
    pad.fill(original)
    expect(page.locator("#padSaved")).to_have_text("Saved")
    page.once("dialog", lambda dialog: dialog.dismiss())
    clear.tap()
    expect(pad).to_have_value(original)

    prefix = "phone-" if scope else ""
    page.evaluate("""({fault,prefix}) => {
        const key = prefix + 'rhymer-snapshots-v1';
        const setItem = Storage.prototype.setItem;
        if (fault === 'corrupt') localStorage.setItem(key, '{unreadable');
        else Storage.prototype.setItem = function(name, value) {
            if (name === key) throw new DOMException('Full', 'QuotaExceededError');
            return setItem.call(this, name, value);
        };
        if (fault === 'quota') localStorage.removeItem(key);
        window.repairTestStorage = () => {
            Storage.prototype.setItem = setItem;
            localStorage.removeItem(key);
        };
    }""", {"fault":fault,"prefix":prefix})
    page.on("dialog", lambda dialog: dialog.accept())
    clear.tap()
    expect(page.locator("#padSaved")).to_contain_text("Lyrics kept")
    expect(pad).to_have_value(original)
    assert page.evaluate("key=>localStorage.getItem(key)",prefix+"rhymer-pad") == original
    assert page.evaluate("key=>localStorage.getItem(key)",prefix+"rhymer-snapshots-v1") == (
        "{unreadable" if fault == "corrupt" else None)

    page.evaluate("repairTestStorage()")
    clear.tap()
    expect(pad).to_have_value("")
    assert page.evaluate("key=>localStorage.getItem(key)",prefix+"rhymer-pad") is None
    page.reload()
    expect(pad).to_have_value("")
    page.tap("#versions summary")
    saved = page.locator("#versions details")
    expect(saved.locator("summary")).to_contain_text("Auto · Keep the exact first line")
    saved.locator("summary").tap()
    saved.get_by_role("button", name="Restore version").tap()
    expect(pad).to_have_value(original)
    context.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_recent_search_history_stays_current_offline(browser, site_url, scope):
    with browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True) as context:
        writer = context.new_page()
        writer.goto(site_url + scope + "?w=forget")
        writer.wait_for_function("navigator.serviceWorker.controller !== null")
        expect(writer.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
        writer.tap('#results .star[data-save="regret"]')
        writer.tap("#t-pad")
        writer.fill("#pad", "Keep my chorus")
        writer.tap("#t-rhymes")
        context.set_offline(True)

        recent = context.new_page()
        recent.goto(site_url+scope)
        expect(recent.locator("#status strong")).to_have_text("forget", timeout=30000)
        box = recent.locator("#historyBox")
        box.locator("summary").tap()
        expect(box.locator("[data-history]")).to_have_text(["forget"])
        box.get_by_role("button", name="forget", exact=True).focus()

        for word in ("silver", "orange", "silver"):
            writer.fill("#q", word)
            writer.press("#q", "Enter")
            expect(writer.locator("#status strong")).to_have_text(word)
        expect(box.locator("[data-history]")).to_have_text(["silver", "orange", "forget"])
        expect(box.get_by_role("button", name="forget", exact=True)).to_be_focused()

        writer.locator("#historyBox summary").tap()
        writer.get_by_role("button", name="Clear recent searches").tap()
        expect(box.locator("[data-history]")).to_have_count(0)
        expect(box.locator("summary")).to_be_focused()
        recent.reload()
        expect(recent.locator("#status strong")).to_have_text("forget", timeout=30000)
        expect(recent.locator("#historyCount")).to_have_text("0")
        recent.tap("#t-pad")
        expect(recent.locator("#pad")).to_have_value("Keep my chorus")
        expect(recent.locator("#padBankCount")).to_have_text("1")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_an_older_tab_cannot_overwrite_or_clear_a_newer_draft(browser, site_url, scope):
    with browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True) as context:
        prefix="phone-" if scope else ""
        writer = context.new_page()
        writer.goto(site_url + scope + "#pad")
        writer.wait_for_function("navigator.serviceWorker.controller !== null")
        writer.fill("#pad", "Shared chorus")
        expect(writer.locator("#padSaved")).to_have_text("Saved")
        context.set_offline(True)

        stale = context.new_page()
        stale.goto(site_url + scope + "#pad")
        expect(stale.locator("#pad")).to_have_value("Shared chorus")
        writer.fill("#pad", "New chorus in the first tab")
        expect(writer.locator("#padSaved")).to_have_text("Saved")

        private_edit = "Different edit in the other tab"
        stale.fill("#pad", private_edit)
        expect(stale.locator("#padSaved")).to_contain_text("different draft is saved")
        assert stale.evaluate("key=>localStorage.getItem(key)",prefix+"rhymer-pad") == "New chorus in the first tab"
        stale.once("dialog", lambda dialog: dialog.accept())
        stale.tap("#padClear")
        expect(stale.locator("#pad")).to_have_value(private_edit)
        expect(stale.locator("#padSaved")).to_contain_text("different draft is saved")

        stale.tap("#versions summary")
        stale.tap("#snapshot")
        expect(stale.locator("#versions [role=status]")).to_have_text("Version saved.")
        stale.reload()
        expect(stale.locator("#pad")).to_have_value("New chorus in the first tab")
        expect(stale.locator("#versions")).to_have_attribute("open","")
        expect(stale.locator("#versions details summary").first).to_contain_text("Saved · Different edit")
        stale.fill("#pad", "Edit after reviewing the saved draft")
        expect(stale.locator("#padSaved")).to_have_text("Saved")
        assert stale.evaluate("key=>localStorage.getItem(key)",prefix+"rhymer-pad") == "Edit after reviewing the saved draft"


@pytest.mark.parametrize("width", [320, 360, 412])
def test_draft_controls_keep_touch_targets_with_larger_text(browser, site_url, width):
    with browser.new_context(viewport={"width": width, "height": 800}, has_touch=True, is_mobile=True) as context:
        page = context.new_page()
        page.goto(site_url + "?w=forget")
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        context.set_offline(True)
        page.tap("#filters summary")
        page.locator("#large").check()
        page.tap("#t-pad")
        page.fill("#pad", "One original line\nKeep this rhyme")
        expect(page.locator("#scheme")).to_be_visible()
        page.tap("#versions summary")
        page.tap("#snapshot")
        expect(page.locator("#versions p[role=status]")).to_have_text("Version saved.")
        page.tap("#versions details summary")

        targets = ["#padCopy", "#padDownload", "#padClear", "#versions > summary", "#snapshot",
                   "#importLyrics", "#versions details summary", "#versions details button"]
        sizes = {selector: page.locator(selector).bounding_box() for selector in targets}
        assert all(size["height"] >= 48 and size["width"] >= 48 for size in sizes.values()), sizes
        assert page.locator("#importLyrics").evaluate("""el =>
            getComputedStyle(el, '::file-selector-button').minHeight === '48px'""")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        expect(page.locator("#pad")).to_have_value("One original line\nKeep this rhyme")


@pytest.mark.parametrize("width", [320, 360, 412])
def test_search_and_line_touch_targets_with_larger_text(browser, site_url, width):
    with browser.new_context(viewport={"width": width, "height": 800}, has_touch=True, is_mobile=True) as context:
        page = context.new_page()
        page.goto(site_url + "?w=forget")
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        context.set_offline(True)
        page.tap("#filters summary")
        page.locator("#large").check()

        def check(selectors):
            sizes = {selector: page.locator(selector).first.bounding_box() for selector in selectors}
            # Mobile viewport coordinates can report an actual 48px box as
            # 47.99993896484375. Browser layout granularity is ~1/64 CSS px;
            # reserve only 1/1024px for coordinate noise, not a smaller target.
            epsilon = 1 / 1024
            layout = {selector: page.locator(selector).first.evaluate(
                "el => ({height:el.offsetHeight,width:el.offsetWidth,rectHeight:el.getBoundingClientRect().height,rectWidth:el.getBoundingClientRect().width})"
            ) for selector in selectors}
            for selector in selectors:
                size, box = layout[selector], sizes[selector]
                assert size["height"] >= 48 and size["width"] >= 48, (
                    f"{selector}: layout {size}, bounding box {box}")
                assert size["rectHeight"] >= 48-epsilon and size["rectWidth"] >= 48-epsilon, (
                    f"{selector}: DOM layout {size}")
                assert box and box["height"] >= 48-epsilon and box["width"] >= 48-epsilon, (
                    f"{selector}: layout {size}, bounding box {box}")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        check(["#t-rhymes", "#t-line", "#t-pad", "#q", "#go", "#mode", "#range",
               ".result-views button", "#themebar .switch", "#filters summary", "#syl",
               "#results .w", "#results .duplicate", "#results .star"])
        page.tap("#filters summary")
        page.fill("#q", "oran")
        expect(page.locator('#sug li[data-w="orange"]')).to_be_visible()
        check(['#sug li[data-w="orange"]'])
        page.press("#q", "Escape")
        page.tap("#historyBox summary")
        check(["#historyBox summary", "#historyBox .recent-word", "#historyClear"])

        page.tap("#t-line")
        page.tap("#lineSample")
        expect(page.locator("#lineStatus")).to_contain_text("needs 3 more syllables")
        check(["#prevLine", "#curLine", "#lineGo", "#aiGo", "#lineSample",
               "#lineOut .sugw", "#lineOut .star"])

        page.tap("#t-pad")
        page.fill("#pad", "Love the night\nHold the light")
        expect(page.locator("#scheme")).to_contain_text("AA")
        check(["#padPlan", "#padGuide summary", "#internalBox summary", "#padBankBox summary",
               "#swapWords summary", "#padLines .endw"])
        assert page.locator("#padLines .endw").first.evaluate("""word => {
            const button = word.getBoundingClientRect();
            const row = word.closest('li').getBoundingClientRect();
            return row.top <= button.top && row.bottom >= button.bottom;
        }""")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_final_cluster_adjustment_is_explicit_reciprocal_and_offline(browser, site_url, scope):
    with browser.new_context(viewport={"width": 320, "height": 780}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + scope + "?w=cold")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status strong")).to_have_text("cold", timeout=30000)
        context.set_offline(True)
        page.tap("#filters summary")
        page.locator("#range").fill("0")
        page.locator("#accent").select_option("Cluster")
        expect(page.locator("#status")).to_contain_text("Adjusted sounds")
        page.locator('#results [data-w="goal"]').tap()
        expect(page.locator("#results .info")).to_contain_text("Search omits final D in this sound adjustment.")
        expect(page.locator("#results .info")).to_contain_text("Adjusted search")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.fill("#q", "goal")
        page.press("#q", "Enter")
        expect(page.locator("#status strong")).to_have_text("goal")
        page.locator('#results [data-w="cold"]').tap()
        expect(page.locator("#results .info")).to_contain_text("Result omits final D in this sound adjustment.")
        expect(page.locator("#results .info")).to_contain_text("Adjusted result")
        page.reload()
        expect(page.locator("#results .info")).to_contain_text("Result omits final D", timeout=30000)
        page.evaluate("""async () => {
            const {W} = soundData();
            const before = JSON.stringify(Array.from(W.info, ([w, r]) => [w, r.prons]));
            const search = async (q, accent) => (await SoundSearch.run(q, {
                accent, kind: 'Words', range: 0
            })).rows;
            const pairs = [['cold', 'goal'], ['best', 'less'], ['mind', 'line'],
                           ['fact', 'back'], ['gift', 'if'], ['sent', 'pen']];
            for (const [a, b] of pairs) {
                for (const [query, word] of [[a, b], [b, a]]) {
                    const row = (await search(query, 'Cluster')).find(r => r.word === word);
                    if (!row || row.strength !== 100 || !row.regional)
                        throw Error('Missing reciprocal reduction: ' + query + '/' + word);
                    if ((await search(query, '')).some(r => r.word === word))
                        throw Error('Reduction enabled by default: ' + query + '/' + word);
                }
            }
            for (const query of ['cat', 'seed', 'lamp', 'ask', 'help', 'winter', 'hunter']) {
                const rows = await search(query, 'Cluster');
                if (!rows.length) throw Error('Empty negative control: ' + query);
                if (rows.some(r => r.original.join() !== r.adjustedQuery.join()))
                    throw Error('Invalid consonant deletion: ' + query);
            }
            const after = JSON.stringify(Array.from(W.info, ([w, r]) => [w, r.prons]));
            if (after !== before) throw Error('Dictionary pronunciations mutated');
        }""")
        page.locator("#accent").select_option("")
        expect(page.locator("#status")).not_to_contain_text("Adjusted sounds")
        expect(page.locator('#results [data-w="cold"]')).to_have_count(0)


def test_performed_line_final_consonant_ranking_offline(browser, site_url):
    with browser.new_context(viewport={"width": 360, "height": 800}) as context:
        page = context.new_page()
        page.goto(site_url + "?w=last")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status strong")).to_have_text("last", timeout=30000)
        context.set_offline(True)
        page.evaluate(r"""async () => {
            for (const [query, full, reduced] of [
                ["we don't", "I won't", "well known"],
                ["the last", "too fast", "my class"],
                ["what comes next", "my text", "sex"]
            ]) {
                const run = pron => SoundSearch.run(query, {
                    kind: "My lyric lines", range: 0, lyrics: reduced + "\n" + full, pron
                });
                const {rows, variants} = await run("");
                const [first, second] = rows;
                if (rows.length !== 2 || first.word !== full || second.word !== reduced ||
                    first.dropped || second.dropped !== "T" || first.score <= second.score ||
                    rows.some(x => x.strength !== 100)) throw Error("Line order " + query);
                for (const row of rows) {
                    const index = variants.indexOf(row.original);
                    if (index < 0) throw Error("Missing reading " + query);
                    const selected = (await run(String(index))).rows;
                    const expected = row.score + (row.dropped ? 3 : 0);
                    if (selected.length !== 1 || selected[0].word !== row.word ||
                        selected[0].dropped || Math.abs(selected[0].score - expected) > 1e-6)
                        throw Error("Explicit line reading " + query + " / " + row.word);
                    for (const hit of [row, selected[0]]) {
                        const total = SoundSearch.ranking(hit).reduce((sum, [,v]) => sum + v, 0);
                        if (Math.abs(total - hit.score) > 1e-6) throw Error("Score " + hit.word);
                    }
                }
            }
        }""")


def test_context_examples_keep_written_line_offline(browser, site_url):
    with browser.new_context(viewport={"width": 320, "height": 740}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + "?w=ill")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status strong")).to_have_text("ill", timeout=30000)
        context.set_offline(True)
        query = page.locator("#q")
        for written, performed, example, sound in [
            ("I cant stay", "i can't stay", "I can't stay", "same"),
            ("I wont leave", "i won't leave", "I won't leave", "same"),
            ("Now ill go", "now i'll go", "i'll be there", "different"),
            ("Keep talkin", "keep talkin'", "keep talkin'", "different"),
        ]:
            query.fill(written)
            query.press("Enter")
            choice = page.get_by_role("button", name="Read as " + performed, exact=True)
            expect(choice).to_have_accessible_description(
                re.compile("Word 2 .*" + re.escape(example) + ".*" + sound + " recorded sounds"))
            choice.tap()
            expect(query).to_have_value(written)
            expect(page.locator("#readAs")).to_have_value(performed)
            reset = page.get_by_role("button", name="Use original reading", exact=True)
            expect(reset).to_be_visible()
            page.reload()
            expect(reset).to_be_visible(timeout=30000)
            expect(query).to_have_value(written)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            reset.tap()
            expect(choice).to_be_visible()
            expect(query).to_have_value(written)
            expect(page.locator("#readAs")).to_have_value("")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_mixed_visits_survive_offline_reload(browser, site_url, scope):
    site_url += scope
    with browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + "?w=rain")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        lyrics = "hold the light\nride the train"

        def check(query, kind, themed, tab="rhymes"):
            expect(page.locator("body")).to_have_attribute("data-tab", tab)
            expect(page.locator("#status strong")).to_have_text(query, timeout=30000)
            expect(page.locator("#q")).to_have_value(query)
            expect(page.locator("#kind")).to_have_value(kind)
            expect(page.locator("#themeToggle")).to_have_attribute("aria-checked", str(themed).lower())
            assert page.evaluate("Object.keys(history.state)") == ["visit"]
            if kind == "My lyric lines":
                expect(page.locator("#results .w").first).to_have_attribute("data-w", "hold the light")
                assert not page.evaluate("location.search")

        check("rain", "All", False)
        page.tap("#t-pad")
        page.fill("#pad", lyrics)
        page.tap("#t-rhymes")
        page.fill("#q", "all night")
        page.press("#q", "Enter")
        expect(page.locator("#status strong")).to_have_text("all night")
        page.tap("#filters summary")
        page.select_option("#kind", "My lyric lines")
        check("all night", "My lyric lines", False)
        page.fill("#q", "")
        page.fill("#q", "pain")
        page.press("#q", "Enter")
        expect(page.locator("#status strong")).to_have_text("pain")
        page.select_option("#kind", "Words")
        page.tap("#themebar .switch")
        page.wait_for_function("document.querySelector('#theme').options.length > 1")
        check("pain", "Words", True)
        context.set_offline(True)
        page.reload()
        check("pain", "Words", True)
        for navigate, states in [
            (page.go_back, [("all night", "My lyric lines", False), ("rain", "All", False),
                            ("rain", "All", False, "pad"), ("rain", "All", False)]),
            (page.go_forward, [("rain", "All", False, "pad"), ("rain", "All", False),
                               ("all night", "My lyric lines", False), ("pain", "Words", True)])
        ]:
            for state in states:
                navigate()
                check(*state)
                expect(page.locator("#pad")).to_have_value(lyrics)


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_spelling_context_and_short_reversals_offline(browser, site_url, scope):
    with browser.new_context(viewport={"width": 320, "height": 760}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + scope + "?w=night")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
        context.set_offline(True)
        requests = []
        page.on("request", lambda req: requests.append(req.url))
        page.evaluate("""async () => {
            const run = async q => (await SoundSearch.run(q)).spelling || [];
            for (const [q, expected] of [["od", "do"], ["fo", "of"], ["tommorow fo", "tomorrow"],
                    ["dabble ddable", "doable"], ["doable ddable", "doable"]]) {
                const options = await run(q);
                if (options[0] !== expected) throw Error(q + " / " + options.join());
            }
            for (const q of ["on", "no", "as", "is", "it", "I", "zz", "x", "talkin", "cant"])
                if ((await run(q)).length) throw Error("Unwanted replacement " + q);
            const all = await run("xat"), contextual = await run("rat xat");
            if (contextual[0] !== "rat" || all[0] === "rat" ||
                all.sort().join() !== contextual.sort().join()) throw Error("Context changed eligibility");
        }""")
        field = page.locator("#q")
        field.fill("Tommorow, FO course!")
        field.press("Enter")
        panel = page.locator(".spelling-options")
        for before, suggestion, after in [
            ("Tommorow, FO course!", "Tomorrow", "Tomorrow, FO course!"),
            ("Tomorrow, FO course!", "OF", "Tomorrow, OF course!"),
        ]:
            choice = panel.get_by_text(suggestion, exact=True)
            expect(choice).to_be_visible()
            expect(field).to_have_value(before)
            choice.tap()
            expect(field).to_have_value(after)
            expect(page.locator("#status strong")).to_have_text(after)
            assert not page.evaluate("location.search")
        expect(panel).to_have_count(0)
        page.go_back()
        expect(field).to_have_value("Tomorrow, FO course!")
        assert not [url for url in requests if "tommorow" in url.lower() or "course" in url.lower()]


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_singing_vowel_and_rap_performance_options(browser, site_url, scope):
    with browser.new_context(viewport={"width": 320, "height": 780}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + scope + "?w=night")
        expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.tap("#filters summary")
        page.select_option("#focusSound", "Singing")
        page.select_option("#kind", "Words")
        page.locator("#results .w").first.tap()
        expect(page.locator("#results .info")).to_contain_text("not exact rhyme")
        page.evaluate("""async () => {
            const before = JSON.stringify(Array.from(soundData().W.info, ([w,r]) => [w,r.prons]));
            const search = async (q, options={}) => (await SoundSearch.run(q, {
                kind: 'Words', ...options
            })).rows;
            const vowel = async (q, w, strength) => {
              const row = (await search(q, {focus:'Singing'})).find(r => r.word === w);
              if (row?.strength !== strength) throw Error(q + '/' + w + ':' + row?.strength);
            };
            await vowel('night', 'time', 86);
            await vowel('night', 'loud', 70);
            await vowel('loud', 'night', 70);
            await vowel('time', 'rain', undefined);
            await vowel('beautiful', 'music', 86);
            const merged = (await search('thought', {focus:'Singing', accent:'Merged'})).find(r => r.word === 'cot');
            if (merged?.strength !== 86) throw Error('Missing merged sustained vowel');
            const normal = await search('night', {range:0});
            if (normal.some(r => r.word === 'time')) throw Error('Default changed');
            const pairs = [['cold','goal'], ['best','less'], ['mind','line'],
                           ['gift','if']];
            for (const [a,b] of pairs) for (const [q,w] of [[a,b],[b,a]]) {
                const options = {accent:'Rap', range:0, kind:w.includes(' ') ? 'Phrases' : 'Words'};
                const row = (await search(q,options)).find(r => r.word === w);
                if (row?.strength !== 100 || !row.regional) throw Error(q + '/' + w + ':' + row?.strength);
            }
            const phrase = (await search('singing', {accent:'Rap',kind:'Phrases'})).find(r => r.word === 'bring in');
            if (!phrase?.regional) throw Error('Missing performed phrase');
            for (const q of ['cat','seed','lamp','help','winter']) {
                const rows = await search(q, {accent:'Rap',range:0});
                if (!rows.length || rows.some(r => r.original.join() !== r.adjustedQuery.join()))
                    throw Error('Unexpected reduction: '+q);
            }
            const after = JSON.stringify(Array.from(soundData().W.info, ([w,r]) => [w,r.prons]));
            if (before !== after) throw Error('Source pronunciations mutated');
        }""")
        page.select_option("#focusSound", "End rhyme")
        page.fill("#q", "cold")
        page.press("#q", "Enter")
        page.select_option("#accent", "Rap")
        page.locator("#range").fill("0")
        page.locator('#results [data-w="goal"]').tap()
        expect(page.locator("#results .info")).to_contain_text("Adjusted search")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_private_offline_songwriter_workflow_without_subscription(browser, site_url, scope):
    original = "[Verse]\n[Voice A]\nI wait for light\n[Voice B]\nI hear the rain\n[Voice A]\nI search at night\n[Voice B]\nI feel the strain"
    revised = original.replace("I wait for light", "I still wait for light")
    with browser.new_context(viewport={"width": 320, "height": 780}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + scope + "?w=night")
        expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        requests = []
        page.on("request", lambda req: requests.append(req.url))
        page.tap("#t-pad")
        page.fill("#pad", original)
        expect(page.locator("#pad")).to_have_value(original)
        page.tap("#versions summary")
        page.tap("#snapshot")
        expect(page.locator("#versions [role=status]")).to_have_text("Version saved.")
        page.tap("#t-rhymes")
        page.fill("#q", "hold the light")
        page.press("#q", "Enter")
        expect(page.locator("#status strong")).to_have_text("hold the light")
        page.tap("#filters summary")
        page.select_option("#kind", "My lyric lines")
        expect(page.locator('#results [data-w="I search at night"]')).to_be_visible()
        assert not page.evaluate("location.search")
        page.tap("#t-pad")
        expect(page.locator("#pad")).to_have_value(original)
        page.reload()
        expect(page.locator("#pad")).to_have_value(original, timeout=30000)
        page.fill("#pad", revised)
        versions = page.locator("#versions")
        if not versions.evaluate("el => el.open"):
            page.tap("#versions summary")
        saved = versions.locator("details").filter(has_text="Saved · [Verse]").first
        expect(saved).to_be_visible()
        if not saved.evaluate("el => el.open"):
            saved.locator("summary").tap()
        restore = saved.get_by_role("button", name="Restore version")
        page.once("dialog", lambda dialog: dialog.dismiss())
        restore.tap()
        expect(page.locator("#pad")).to_have_value(revised)
        page.once("dialog", lambda dialog: dialog.accept())
        restore.tap()
        expect(page.locator("#pad")).to_have_value(original)
        page.reload()
        expect(page.locator("#pad")).to_have_value(original, timeout=30000)
        from urllib.parse import urlsplit, unquote
        assert all(urlsplit(url).netloc == urlsplit(site_url).netloc for url in requests), requests
        assert not any("hold the light" in unquote(url) or "I wait for light" in unquote(url) for url in requests)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_ordinary_songwriting_never_opens_modal(browser, site_url, scope):
    with browser.new_context(viewport={"width": 320, "height": 780}, has_touch=True) as context:
        page = context.new_page()
        dialogs, popups = [], []
        def observe(dialog):
            dialogs.append(dialog.type)
            dialog.dismiss()
        page.on("dialog", observe)
        context.on("page", lambda p: popups.append(p))
        page.goto(site_url + scope + "?w=night")
        expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        page.tap("#filters summary")
        page.select_option("#kind", "Words")
        page.tap("#filters summary")
        page.locator('#results [data-w="light"]').tap()
        expect(page.locator("#results .info")).to_be_visible()
        page.tap("#t-line")
        page.tap("#lineSample")
        expect(page.locator("#lineStatus")).to_contain_text("needs")
        page.tap("#t-pad")
        page.fill("#pad", "I seek the light\nI walk at night")
        expect(page.locator("#pad")).to_have_value("I seek the light\nI walk at night")
        page.tap("#versions summary")
        page.tap("#snapshot")
        expect(page.locator("#versions [role=status]")).to_have_text("Version saved.")
        context.set_offline(True)
        page.reload()
        expect(page.locator("#pad")).to_have_value("I seek the light\nI walk at night", timeout=30000)
        assert dialogs == [] and popups == [], (dialogs, len(popups))
        # A deliberate destructive action must remain protected; dismissing
        # its confirmation is not an intrusive unsolicited popup.
        page.tap("#padClear")
        assert dialogs == ["confirm"]
        expect(page.locator("#pad")).to_have_value("I seek the light\nI walk at night")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_title_quotes_and_additional_music_connector(browser, site_url, scope, engine):
    with browser.new_context(viewport={"width": 320, "height": 780}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + scope + "?w=night")
        expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        text = "'Cause and Effect'\nDrum n Bass\nDRUM N BASS\n'cause I can\nRock n Roll\nRhythm n Blues"
        result = page.evaluate("""async text => {
          const {W}=soundData();
          const read=x=>SoundSearch.resolve(x,W);
          for (const x of ["Drum n Bass","drum n bass","DRUM n BASS","Rock n Roll","Rhythm n Blues"]) {
            const res=read(x), explicit=read(x.replace(" n "," ’n’ "));
            if(res.tokens[1] !== "'n" || res.missing.length ||
              JSON.stringify(res.variants)!==JSON.stringify(explicit.variants))
              throw Error("Lost reviewed connector "+x+": "+JSON.stringify(res));
          }
          for(const x of ["Drum N Bass","drum, n bass","A N Bass","drum n bass-line","drum n\\nbass"])
            if(!read(x).tokens.includes("n"))throw Error("Converted letter N: "+x);
          for(const title of ["'Cause and Effect'","'Rock n Roll'","'Night and Day'"]) {
            const raw=title.slice(1,-1);
            if(JSON.stringify(read(title).variants)!==JSON.stringify(read(raw).variants))
              throw Error("Changed title reading: "+title);
          }
          if(read("'cause I can").tokens[0]!=="'cause")throw Error("Lost opening elision");
          const ambiguous="'cause and effect'";
          if(read(ambiguous).tokens[0]!=="'cause")throw Error("Lowercase elision silently changed");
          const explicitlySpoken=await SoundSearch.run(ambiguous,{readAs:"cause and effect",kind:"Words"});
          if(JSON.stringify(explicitlySpoken.variants)!==JSON.stringify(read("cause and effect").variants))
            throw Error("Explicit reading did not override ambiguity");
          const results=await SoundSearch.run("night", {kind:"My lyric lines",lyrics:"I said 'Hold the Light'"});
          if(!results.rows.some(x=>x.word==="I said 'Hold the Light'"))throw Error("Changed original personal line");
          return scopeAnalysis(text);
          async function scopeAnalysis(s) {
            const response=await fetch("api/analyze?text="+encodeURIComponent(s));
            if(!response.ok)throw Error("Analysis failed: "+response.status);
            return (await response.json()).lines.map(line=>({text:line.text,words:line.words.map(w=>w.norm)}));
          }
        }""",text)
        expected = [{"text": line["text"], "words": [w["norm"] for w in line["words"]]} for line in engine.analyze(text)["lines"]]
        assert result == expected
        assert result[0]["words"][0] == "cause"
        assert result[1]["words"][1] == "'n"
        assert result[2]["words"][1] == "n"
        assert result[3]["words"][0] == "'cause"
        page.tap("#t-pad")
        page.fill("#pad", text)
        expect(page.locator("#pad")).to_have_value(text)
        page.reload()
        expect(page.locator("#pad")).to_have_value(text, timeout=30000)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_readable_brown_typography_across_tools(browser, site_url, scope):
    with browser.new_context(viewport={"width": 320, "height": 780}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + scope + "?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        def check(selectors, dark):
            measured = page.evaluate("""selectors => {
              const rgb=s=>(s.match(/[\\d.]+/g)||[]).map(Number);
              const lum=c=>c.slice(0,3).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
                .reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0);
              const results={};
              for(const selector of selectors){
                const el=document.querySelector(selector);
                if (!el || !el.getClientRects().length) throw Error("Not visible: "+selector);
                const color=rgb(getComputedStyle(el).color);
                let bg;
                for(let n=el;n;n=n.parentElement){
                  const c=rgb(getComputedStyle(n).backgroundColor);
                  if(c.length===3||c[3]===1){bg=c;break}
                }
                if(!bg)throw Error("Unknown background: "+selector);
                const l=[lum(color),lum(bg)].sort((a,b)=>b-a);
                results[selector]={color:color.slice(0,3),bg:bg.slice(0,3),contrast:(l[0]+.05)/(l[1]+.05)};
              }
              return results;
            }""",selectors)
            for selector, value in measured.items():
                r,g,b=value["color"]
                assert r>g>b, (selector,dark,value)
                assert value["contrast"]>=4.5, (selector,dark,value)
        for dark in (False,True):
            page.tap("#t-rhymes")
            filters=page.locator("#filters")
            if not filters.evaluate("el=>el.open"):
                page.tap("#filters summary")
            page.locator("#night").set_checked(dark)
            page.locator("#large").check()
            check([".hero h1","#q","#status strong","#results .w","#results .w span",
                   "#filters summary","#kind"],dark)
            page.tap("#t-line")
            page.tap("#lineSample")
            check(["#prevLine","#curLine","#lineStatus"],dark)
            expect(page.locator("#lineOut .star").first).to_be_visible()
            check(["#lineOut .star","#lineOut .badge"],dark)
            page.tap("#t-pad")
            page.fill("#pad","I seek the light\nI walk at night")
            expect(page.locator("#scheme")).to_be_visible()
            expect(page.locator("#scheme")).to_contain_text("AA")
            check(["#pad","#padStats","#scheme"],dark)
            for width in (320,360,412,768):
                page.set_viewport_size({"width":width,"height":780})
                check(["#pad","#padStats","#scheme"],dark)
            page.set_viewport_size({"width":320,"height":780})


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_focused_skip_link_contrast_both_palettes(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.tap("#filters summary")
        for dark in (False,True):
            page.locator("#night").set_checked(dark)
            link=page.locator(".skip-link")
            link.focus()
            expect(link).to_be_focused()
            ratio=link.evaluate("""el=>{
              const lum=s=>s.match(/[\\d.]+/g).slice(0,3).map(Number).map(n=>n/255)
                .map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
                .reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
              const style=getComputedStyle(el),c=lum(style.color),b=lum(style.backgroundColor);
              return (Math.max(c,b)+.05)/(Math.min(c,b)+.05);
            }""")
            assert ratio>=4.5,(dark,ratio)
            assert link.evaluate("el=>el.getBoundingClientRect().top>=0")
            link.press("Enter")
            expect(page.locator("#main")).to_be_focused()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_new_results_and_suggestions_retain_full_opacity(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.tap("#filters summary")
        page.check("#night")
        page.tap("#filters summary")
        page.evaluate("""() => {
          window.appearanceSamples=[];
          const capture=()=>{
            for(const el of document.querySelectorAll('#results .tier,#sug:not([hidden])'))
              appearanceSamples.push([el.id || 'tier',Number(getComputedStyle(el).opacity)]);
          };
          const observer=new MutationObserver(capture);
          observer.observe(document.querySelector('#results'),{childList:true,subtree:true});
          observer.observe(document.querySelector('#sug'),{attributes:true,childList:true,subtree:true});
        }""")
        page.fill("#q","oran")
        expect(page.locator('#sug li[data-w="orange"]')).to_be_visible()
        page.press("#q","Escape")
        page.fill("#q","night")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("night")
        expect(page.locator('#results [data-w="light"]')).to_be_visible()
        samples=page.evaluate("appearanceSamples")
        assert {"sug","tier"} <= {kind for kind,_ in samples},samples
        assert all(opacity==1 for _,opacity in samples),samples


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reflow_at_200_percent_css_zoom(browser, site_url, scope):
    with browser.new_context(viewport={"width":640,"height":900},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        # CSS zoom reflows content at 320 effective CSS px in a 640px viewport;
        # this is distinct from handset pinch zoom (a visual viewport pan).
        page.evaluate("document.documentElement.style.zoom='2'")
        def fit(state):
            result=page.evaluate("""() => {
              const root=document.scrollingElement;
              const before=[root.scrollWidth,root.clientWidth];
              window.scrollTo(1e6,scrollY);
              const x=scrollX;
              window.scrollTo(0,scrollY);
              const overflow=[...document.querySelectorAll('body *')].filter(el=>el.getClientRects().length)
                .map(el=>({tag:el.tagName,id:el.id,cls:typeof el.className==='string'?el.className:'',right:el.getBoundingClientRect().right,
                  width:el.getBoundingClientRect().width,scroll:el.scrollWidth,client:el.clientWidth}))
                .filter(x=>x.right>innerWidth+1).sort((a,b)=>b.right-a.right).slice(0,8);
              return {layout:before,scrollX:x,viewport:innerWidth,overflow};
            }""")
            assert result["layout"][0] <= result["layout"][1] and result["scrollX"]==0, (
                f"{scope} {state}: {result['layout']}; scrolled {result['scrollX']}px\n" +
                "\n".join(str(el) for el in result["overflow"]))
        for dark in (False,True):
            page.tap("#t-rhymes")
            page.fill("#q","forget")
            page.press("#q","Enter")
            expect(page.locator("#status strong")).to_have_text("forget")
            filters=page.locator("#filters")
            if not filters.evaluate("el=>el.open"):
                page.tap("#filters summary")
            page.locator("#night").set_checked(dark)
            page.check("#large")
            fit("filters")
            page.tap("#filters summary")
            page.fill("#q","oran")
            expect(page.locator('#sug li[data-w="orange"]')).to_be_visible()
            fit("autocomplete")
            page.press("#q","Escape")
            page.fill("#q","forget")
            page.press("#q","Enter")
            word=page.locator('#results [data-w="regret"]')
            if word.get_attribute("aria-expanded")!="true":
                word.tap()
            expect(page.locator("#results .info")).to_be_visible()
            fit("word details")
            page.tap("#t-line")
            page.tap("#lineSample")
            expect(page.locator("#lineStatus")).to_contain_text("needs")
            fit("line helper")
            page.tap("#t-pad")
            page.fill("#pad","A very very long synthetic sentence keeps growing without any real user information.\nI still end at night")
            expect(page.locator("#scheme")).to_be_visible()
            if not page.locator("#versions").evaluate("el=>el.open"):
                page.tap("#versions summary")
            page.tap("#snapshot")
            fit("lyrics and versions")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_back_forward_across_word_detail_and_line_helper(browser, site_url, scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.locator('#results [data-w="regret"]').tap()
        page.locator("#results .info").get_by_role("button",name="Find rhymes").tap()
        expect(page.locator("#status strong")).to_have_text("regret")
        page.tap("#t-line")
        prev,cur="I seek the light","I still"
        page.fill("#prevLine",prev)
        page.fill("#curLine",cur)
        page.tap("#lineGo")
        expect(page.locator("#lineStatus")).to_contain_text("needs")
        page.tap("#t-rhymes")
        if not page.locator("#historyBox").evaluate("el=>el.open"):
            page.tap("#historyBox summary")
        page.locator('#historyList [data-history="forget"]').tap()
        expect(page.locator("#status strong")).to_have_text("forget")
        def check(tab,word):
            expect(page.locator("body")).to_have_attribute("data-tab",tab)
            expect(page.locator("#q")).to_have_value(word)
            expect(page.locator("#status strong")).to_have_text(word,timeout=30000)
            expect(page.locator("#prevLine")).to_have_value(prev)
            expect(page.locator("#curLine")).to_have_value(cur)
            assert page.evaluate("Object.keys(history.state)") == ["visit"]
        for tab,word in [("rhymes","regret"),("line","regret"),("rhymes","regret"),("rhymes","forget")]:
            page.go_back()
            check(tab,word)
        for tab,word in [("rhymes","regret"),("line","regret"),("rhymes","regret"),("rhymes","forget")]:
            page.go_forward()
            check(tab,word)
        page.reload()
        check("rhymes","forget")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_repeated_chorus_whole_line_cut_paste_and_redo_branch(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True,
                             permissions=["clipboard-read","clipboard-write"]) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=night")
        expect(page.locator("#status strong")).to_have_text("night",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.tap("#t-pad")
        pad=page.locator("#pad")
        original="[Chorus]\nI read\nI said\n[Chorus]\nI read\nI need\n"
        pad.fill(original)
        picker=page.locator("#padReadings")
        expect(picker).to_be_visible()
        picker.locator("summary").tap()
        def choose(line,index):
            page.select_option("#readingLine",str(line))
            page.select_option("#readingSound",index=index)
            value=page.locator("#readingSound").input_value()
            return json.loads(value)
        first=choose(1,1)
        second=choose(4,2)
        assert first!=second
        def readings():
            return page.evaluate("key=>JSON.parse(localStorage.getItem(key)||'{}')", "phone-rhymer-pad-readings" if scope else "rhymer-pad-readings")
        def check(expected):
            expect(page.locator("#readingCount")).to_contain_text(f"{len(expected)} chosen")
            assert readings()=={str(i):{"line":"I read","words":{"1":choice}} for i,choice in expected.items()}
        check({1:first,4:second})
        chunk="I read\n"
        start=original.index(chunk)
        pad.focus()
        pad.evaluate("(el,span)=>el.setSelectionRange(...span)",[start,start+len(chunk)])
        pad.press("Control+x")
        cut=original[:start]+original[start+len(chunk):]
        expect(pad).to_have_value(cut)
        check({3:second})
        target=cut.index(chunk)
        pad.evaluate("(el,start)=>el.setSelectionRange(start,start)",target)
        pad.press("Control+v")
        moved=cut[:target]+chunk+cut[target:]
        expect(pad).to_have_value(moved)
        check({3:first,4:second})
        undo=page.get_by_role("button",name="Undo edit",exact=True)
        redo=page.get_by_role("button",name="Redo edit",exact=True)
        undo.tap()
        expect(pad).to_have_value(cut)
        check({3:second})
        undo.tap()
        expect(pad).to_have_value(original)
        check({1:first,4:second})
        redo.tap()
        expect(pad).to_have_value(cut)
        check({3:second})
        expect(redo).to_be_enabled()
        # A new explicit pronunciation from the current snapshot cannot be
        # overwritten by the old redo state.
        if not picker.evaluate("el=>el.open"):
            picker.locator("summary").tap()
        selected=choose(3,1)
        assert selected==first
        expect(redo).to_be_disabled()
        check({3:first})
        page.reload()
        expect(pad).to_have_value(cut,timeout=30000)
        check({3:first})


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_whole_line_copy_and_stale_cut_never_steal_readings(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True,
                             permissions=["clipboard-read","clipboard-write"]) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=night")
        expect(page.locator("#status strong")).to_have_text("night",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.tap("#t-pad")
        pad=page.locator("#pad")
        original="I read\nI need\n"
        pad.fill(original)
        expect(page.locator("#padReadings")).to_be_visible()
        page.tap("#padReadings summary")
        page.select_option("#readingLine","0")
        page.select_option("#readingSound",index=2)
        choice=json.loads(page.locator("#readingSound").input_value())
        def check(expected):
            assert page.evaluate("key=>JSON.parse(localStorage.getItem(key)||'{}')", "phone-rhymer-pad-readings" if scope else "rhymer-pad-readings")=={
                str(i):{"line":"I read","words":{"1":choice}} for i in expected}
        check([0])
        chunk="I read\n"
        pad.focus()
        pad.evaluate("(el,n)=>el.setSelectionRange(0,n)",len(chunk))
        pad.press("Control+c")
        pad.evaluate("el=>el.setSelectionRange(0,0)")
        pad.press("Control+v")
        expect(pad).to_have_value(chunk+original)
        check([1])
        # Cut the original chosen line, then make another text edit. Pasting
        # the old text later is an ordinary insertion, not the known move.
        pad.evaluate("(el,n)=>el.setSelectionRange(n,2*n)",len(chunk))
        pad.press("Control+x")
        expect(pad).to_have_value(original)
        check([])
        pad.evaluate("el=>el.setSelectionRange(el.value.length,el.value.length)")
        pad.press("x")
        expect(pad).to_have_value(original+"x")
        pad.evaluate("el=>el.setSelectionRange(0,0)")
        pad.press("Control+v")
        expect(pad).to_have_value(chunk+original+"x")
        check([])


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_intelligent_suggestions_are_optional_and_preserve_source(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True,
                             permissions=["clipboard-read","clipboard-write"]) as context:
        page=context.new_page()
        calls=[]
        def mock_worker(route):
            if route.request.method=="OPTIONS":
                return route.fulfill(status=204,headers={"Access-Control-Allow-Origin":"*",
                    "Access-Control-Allow-Methods":"POST","Access-Control-Allow-Headers":"Content-Type"})
            assert route.request.method=="POST"
            calls.append(json.loads(route.request.post_data))
            return route.fulfill(status=200,content_type="application/json",
                headers={"Access-Control-Allow-Origin":"*"},
                body=json.dumps({"lines":["Our footprints fading as we go","The night is cold",
                    "The city sleeps in frozen light"],"model":"synthetic-fixture"}))
        page.route("https://rhymer-ai.mock.invalid/**",mock_worker)
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.tap("#t-pad")
        pad=page.locator("#pad")
        original="[Verse]\nI wait for the morning\nwalking through the falling snow"
        pad.fill(original)
        expect(pad).to_have_value(original)
        assert calls==[]
        expect(page.locator("#aiPad")).to_be_hidden()
        page.tap("#t-rhymes")
        page.locator('#results [data-w="regret"]').tap()
        expect(page.locator("#results .info")).to_be_visible()
        page.locator('#results [data-save="regret"]').tap()
        expect(pad).to_have_value(original)
        assert calls==[]
        page.tap("#t-line")
        prev="walking through the falling snow"
        partial="I will"
        page.fill("#prevLine",prev)
        page.fill("#curLine",partial)
        page.tap("#lineGo")
        expect(page.locator("#lineStatus")).to_contain_text("needs")
        assert calls==[]
        expect(page.locator("#aiLine")).to_be_hidden()
        page.tap("#aiGo")
        expect(page.locator("#aiLine")).to_have_attribute("data-state","done",timeout=30000)
        expect(page.locator("#prevLine")).to_have_value(prev)
        expect(page.locator("#curLine")).to_have_value(partial)
        expect(pad).to_have_value(original)
        assert len(calls)==1
        page.tap("#t-pad")
        pad.evaluate("el=>el.setSelectionRange(el.value.length,el.value.length)")
        page.tap("#padAI")
        expect(page.locator("#aiPad")).to_have_attribute("data-state","done",timeout=30000)
        expect(pad).to_have_value(original)
        assert len(calls)==2
        candidate=page.locator("#aiPad .ins").first
        text=candidate.get_attribute("data-t")
        expect(candidate).to_be_visible()
        candidate.tap()
        expect(pad).to_have_value(original+"\n"+text)
        assert pad.input_value().splitlines()[:len(original.splitlines())]==original.splitlines()
        # An unavailable worker can offer a fallback but cannot alter the draft.
        page.unroute("https://rhymer-ai.mock.invalid/**")
        page.route("https://rhymer-ai.mock.invalid/**",lambda route:route.abort())
        after=pad.input_value()
        page.tap("#padAI")
        expect(page.locator("#aiPad")).to_have_attribute("data-state","fallback",timeout=30000)
        expect(pad).to_have_value(after)


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_pararhyme_and_four_plus_ending_filter(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=cat")
        expect(page.locator("#status strong")).to_have_text("cat",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.tap("#filters summary")
        page.select_option("#focusSound","Pararhyme")
        page.select_option("#kind","Words")
        page.locator('#results [data-w="cut"]').tap()
        expect(page.locator("#results .info")).to_contain_text("not exact rhyme")
        page.evaluate("""async ()=>{
          const {W,tail,isV}=soundData();
          const original=JSON.stringify(Array.from(W.info,([w,r])=>[w,r.prons]));
          const run=async(q,o={})=>(await SoundSearch.run(q,{kind:"Words",...o})).rows;
          const frame=p=>p.map(x=>isV(x)?"*":x).join(" ");
          for(const pair of [["cat","cut"],["black","block"],["bend","bond"],["tell","toll"],["button","batten"],["cattle","kettle"]]){
            for(const [q,w] of [pair,[pair[1],pair[0]]]){
              const rows=await run(q,{focus:"Pararhyme"});
              const result=rows.find(x=>x.word===w);
              if(result?.type!=="Pararhyme"||result.strength===100)throw Error(q+"/"+w);
              if(rows.some(x=>frame(x.adjustedQuery)!==frame(x.adjustedWord)||x.adjustedQuery.join()===x.adjustedWord.join()))
                throw Error("Nonframe leaked "+q);
            }
          }
          if((await run("bitter",{focus:"Pararhyme"})).some(x=>x.word==="better"))
            throw Error("Missing final consonant accepted");
          const cat=await run("cat",{focus:"Pararhyme"});
          if(cat.some(x=>["hat","cats","kat"].includes(x.word)))throw Error("Wrong frame or no changed vowel");
          const merged=await run("caught",{focus:"Pararhyme",accent:"Merged"});
          if(!merged.some(x=>x.word==="cut"&&x.type==="Pararhyme")||merged.some(x=>x.word==="cot"))
            throw Error("Adjusted consonant-frame comparison");
          const ordinary=await run("cat",{range:0});
          if(ordinary.some(x=>x.word==="cut")||!ordinary.some(x=>x.word==="hat"))throw Error("Default changed");
          const personal=await run("cat",{focus:"Pararhyme",kind:"My lyric lines",lyrics:"cut\\nhat"});
          if(personal.length!==1||personal[0].word!=="cut")throw Error("Personal-line frame");
          const long=await run("curiously",{range:0,endingSize:"4+"});
          const result=long.find(x=>x.word==="furiously");
          if(result?.strength!==100||long.some(x=>tail(x.adjustedWord).filter(isV).length<4))
            throw Error("Four-plus endings: "+long.slice(0,5).map(x=>x.word));
          if((await run("curiously",{range:0,endingSize:"3"})).some(x=>x.word==="furiously"))
            throw Error("Triple filter changed");
          if(original!==JSON.stringify(Array.from(W.info,([w,r])=>[w,r.prons])))
            throw Error("Source phones mutated");
        }""")
        page.select_option("#focusSound","End rhyme")
        page.fill("#q","curiously")
        page.press("#q","Enter")
        page.locator("#range").fill("0")
        page.select_option("#endingSize","4+")
        expect(page.locator('#results [data-w="furiously"]')).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_optional_explicit_vocabulary_across_suggestion_tools(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        calls=[]
        def mock_worker(route):
            if route.request.method=="OPTIONS":
                return route.fulfill(status=204,headers={"Access-Control-Allow-Origin":"*",
                    "Access-Control-Allow-Methods":"POST","Access-Control-Allow-Headers":"Content-Type"})
            calls.append(json.loads(route.request.post_data))
            return route.fulfill(status=200,content_type="application/json",
                headers={"Access-Control-Allow-Origin":"*"},
                body=json.dumps({"lines":["I will not say fuck","I stare at a duck","I got a little stuck"],"model":"fixture"}))
        page.route("https://rhymer-ai.mock.invalid/**",mock_worker)
        page.goto(site_url+scope+"?w=grass")
        expect(page.locator("#status strong")).to_have_text("grass",timeout=30000)
        page.tap("#filters summary")
        clean=page.locator("#clean")
        expect(clean).not_to_be_checked()
        page.evaluate("""async ()=>{
          const {W}=soundData();
          const words=["fuck","shit","damn","goddamn","bitch","ass","crap","piss","dick","cock","cunt","twat",
                       "wank","bollocks","fucker","motherfucker","horseshit","hard-ass","pussy","wanker"];
          for(const word of words){
            if(W.info.get(word)?.conf!=="dict"||!W.info.get(word)?.prons.length||!SoundSearch.hasProfanity(word))
              throw Error("Missing verified reading or filter: "+word);
          }
          for(const text of ["class","glass","assume","Dickens","cocktail","pussycat","swank","damnation"])
            if(SoundSearch.hasProfanity(text))throw Error("Overfiltered "+text);
          for(const [q,adult,neutral] of [["luck","fuck","duck"],["hit","shit","fit"],
            ["ham","damn","jam"],["itch","bitch","pitch"],["grass","ass","class"],
            ["kiss","piss","miss"],["lick","dick","pick"],["hunt","cunt","punt"],["bonk","wank","honk"]]){
            const base={kind:"Words",range:0};
            const all=(await SoundSearch.run(q,{...base,clean:false})).rows.map(x=>x.word);
            const clean=(await SoundSearch.run(q,{...base,clean:true})).rows.map(x=>x.word);
            if(!all.includes(adult)||clean.includes(adult)||!clean.includes(neutral))
              throw Error("Missing result or control "+q+"/"+adult+"/"+neutral);
          }
        }""")
        for hide in (False,True,False):
            clean.set_checked(hide)
            page.fill("#q","dic")
            expect(page.locator('#sug [data-w="dictionary"]')).to_be_visible()
            expect(page.locator('#sug [data-w="dick"]')).to_have_count(int(not hide))
            page.press("#q","Escape")
        page.tap("#t-line")
        page.fill("#prevLine","luck")
        page.fill("#curLine","")
        page.tap("#lineGo")
        expect(page.locator('#lineOut [data-w="duck"]')).to_be_visible()
        expect(page.locator('#lineOut [data-w="fuck"]')).to_be_visible()
        page.fill("#prevLine","I am out of luck")
        page.tap("#aiGo")
        expect(page.locator("#aiLine")).to_have_attribute("data-state","done",timeout=30000)
        explicit=page.locator("#aiLine .ail").filter(has_text="I will not say fuck")
        innocent=page.locator("#aiLine .ail").filter(has_text="I stare at a duck")
        expect(explicit).to_be_visible()
        expect(innocent).to_be_visible()
        assert len(calls)==1
        page.fill("#prevLine","luck")
        page.tap("#lineGo")
        expect(page.locator('#lineOut [data-w="fuck"]')).to_be_visible()
        page.tap("#t-pad")
        draft="I do not say fuck"
        page.fill("#pad",draft)
        page.tap("#t-rhymes")
        if not page.locator("#filters").evaluate("el=>el.open"):
            page.tap("#filters summary")
        clean.check()
        page.tap("#t-line")
        expect(page.locator('#lineOut [data-w="duck"]')).to_be_visible()
        expect(page.locator('#lineOut [data-w="fuck"]')).to_have_count(0)
        expect(explicit).to_be_hidden()
        expect(innocent).to_be_visible()
        assert len(calls)==1
        expect(page.locator("#pad")).to_have_value(draft)
        page.tap("#t-rhymes")
        if not page.locator("#filters").evaluate("el=>el.open"):
            page.tap("#filters summary")
        clean.uncheck()
        page.tap("#t-line")
        expect(explicit).to_be_visible()
        expect(page.locator('#lineOut [data-w="fuck"]')).to_be_visible()
        assert len(calls)==1
        expect(page.locator("#pad")).to_have_value(draft)


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("width",[320,360,412])
def test_first_time_search_and_on_demand_advanced_filters(browser, site_url, scope, width):
    with browser.new_context(viewport={"width":width,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope)
        page.evaluate("window.RHYME_READY")
        search=page.locator("#q")
        expect(search).to_be_visible()
        expect(search).to_have_value("")
        expect(page.locator("#go")).to_be_visible()
        expect(page.locator("#mode")).to_have_value("Rhymes only")
        expect(page.locator("#themeToggle")).not_to_be_checked()
        expect(page.locator("#meaningMode")).not_to_be_checked()
        advanced=["#focusSound","#kind","#accent","#readAs","#endingSize","#pos",
                  "#genre","#emotion","#clean","#stress","#match","#sort"]
        filters=page.locator("#filters")
        assert not filters.evaluate("el=>el.open")
        for selector in advanced:
            expect(page.locator(selector)).to_be_hidden()
        expect(filters.locator("summary")).to_be_visible()
        search.fill("forget")
        search.press("Enter")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        expect(page.locator('#results [data-w="regret"]')).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        filters.locator("summary").tap()
        for selector in advanced:
            expect(page.locator(selector)).to_be_visible()
        page.select_option("#kind","Words")
        page.select_option("#syl","2")
        expect(page.locator('#results [data-w="regret"]')).to_be_visible()
        filters.locator("summary").tap()
        for selector in advanced:
            expect(page.locator(selector)).to_be_hidden()
        expect(page.locator('#results [data-w="regret"]')).to_be_visible()
        filters.locator("summary").tap()
        expect(page.locator("#kind")).to_have_value("Words")
        expect(page.locator("#syl")).to_have_value("2")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.locator("#mode").is_visible()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_zoom_filter_range_intrinsic_font_variation(browser, site_url, scope):
    # Different system fonts produce different intrinsic minimum text widths.
    # P120 hosted Chromium found a one-pixel overflow at 640px; DejaVu Sans
    # reproduced the precise failure locally before the range layout correction.
    with browser.new_context(viewport={"width":640,"height":900},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.evaluate("document.documentElement.style.zoom='2'")
        page.tap("#filters summary")
        page.check("#large")
        for face in ("Inter, system-ui, sans-serif","DejaVu Sans, sans-serif","monospace"):
            page.evaluate("(face)=>document.body.style.fontFamily=face",face)
            for width in (620,638,639,640,641,642,660,720,824):
                page.set_viewport_size({"width":width,"height":900})
                layout=page.evaluate("""()=>{
                    const root=document.scrollingElement;
                    const range=document.querySelector('.modes .range');
                    const slider=document.querySelector('#range');
                    window.scrollTo(1e6,scrollY);
                    const x=scrollX;
                    window.scrollTo(0,scrollY);
                    return {width:root.scrollWidth,client:root.clientWidth,x,
                        rangeScroll:range.scrollWidth,rangeClient:range.clientWidth,
                        sliderWidth:slider.getBoundingClientRect().width}
                }""")
                assert layout["width"]<=layout["client"] and layout["x"]==0,(scope,face,width,layout)
                assert layout["rangeScroll"]<=layout["rangeClient"],(scope,face,width,layout)
                assert layout["sliderWidth"]>=90,(scope,face,width,layout)
        page.locator("#range").press("Home")
        expect(page.locator("#range")).to_have_value("0")
        expect(page.locator('#results [data-w="regret"]')).to_be_visible()
        page.locator("#range").press("End")
        expect(page.locator("#range")).to_have_value("100")
        expect(page.locator('#results [data-w="regret"]')).to_be_visible()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_submitted_and_unsent_searches_survive_offline_browser_restart(playwright_driver, site_url, tmp_path, scope):
    url=site_url+scope
    profile=str(tmp_path/"search-continuity")
    device=dict(viewport={"width":360,"height":800},has_touch=True,is_mobile=True)
    saved_phrase="all night"
    unsent="this unfinished phrase stays private"
    line_draft="A separate line helper draft"
    with playwright_driver.chromium.launch_persistent_context(profile, **device) as first:
        page=first.pages[0]
        page.goto(url+"?w=forget")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator('#results [data-w="regret"]')).to_be_visible(timeout=30000)
        page.fill("#q",saved_phrase)
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text(saved_phrase)
        expect(page.locator('#results [data-w="light"]')).to_be_visible()
        assert not page.evaluate("location.search")
        page.fill("#q","")
        expect(page.locator("#status strong")).to_have_text(saved_phrase)
        expect(page.locator('#results [data-w="light"]')).to_be_visible()
        page.tap("#go")
        expect(page.locator(".empty-search-warning")).to_be_visible()
        expect(page.locator('#results [data-w="light"]')).to_be_visible()
        page.reload()
        expect(page.locator("#status strong")).to_have_text(saved_phrase,timeout=30000)
        expect(page.locator("#q")).to_have_value("")
        page.fill("#q",unsent)
        page.press("#q","Escape")
        expect(page.locator("#status strong")).to_have_text(saved_phrase)
        page.tap("#t-line")
        page.fill("#prevLine",line_draft)
        page.goto("about:blank")
    with playwright_driver.chromium.launch_persistent_context(profile,offline=True,**device) as reopened:
        page=reopened.pages[0]
        page.goto(url)
        expect(page.locator("#prevLine")).to_have_value(line_draft,timeout=30000)
        page.tap("#t-rhymes")
        expect(page.locator("#status strong")).to_have_text(saved_phrase,timeout=30000)
        expect(page.locator("#q")).to_have_value(unsent)
        expect(page.locator('#results [data-w="light"]')).to_be_visible()
        assert not page.evaluate("location.search")
        history=page.locator("#historyBox")
        if not history.evaluate("el=>el.open"):
            history.locator("summary").tap()
        expect(history.locator("[data-history]")).to_have_text([saved_phrase,"forget"])
        # An intentionally unsupported search must not erase the real ones.
        page.fill("#q","zzqzzxq")
        page.press("#q","Enter")
        expect(page.locator("#status")).to_have_attribute("data-state","empty")
        expect(history.locator("[data-history]")).to_have_text([saved_phrase,"forget"])
        history.get_by_role("button",name=saved_phrase,exact=True).tap()
        expect(page.locator("#status strong")).to_have_text(saved_phrase)
        expect(page.locator('#results [data-w="light"]')).to_be_visible()
        assert not page.evaluate("location.search")
        if not history.evaluate("el=>el.open"):
            history.locator("summary").tap()
        history.get_by_role("button",name="forget",exact=True).tap()
        expect(page.locator("#status strong")).to_have_text("forget")
        expect(page.locator('#results [data-w="regret"]')).to_be_visible()
        expect(page.locator("#prevLine")).to_have_value(line_draft)
        assert page.evaluate("!navigator.onLine && !!navigator.serviceWorker.controller")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_full_offline_pack_supports_local_songwriter_workflow(browser, site_url, scope):
    from urllib.parse import urlsplit
    url=site_url+scope
    original="Love in the night\nLight shines bright"
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True,accept_downloads=True) as context:
        context.grant_permissions(["clipboard-read","clipboard-write"])
        page=context.new_page()
        page.goto(url+"?w=forget")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator('#results [data-w="regret"]')).to_be_visible(timeout=30000)
        page.tap("#devicePanel summary")
        page.tap("#pack")
        expect(page.locator("#packState")).to_contain_text("Saved for offline",timeout=60000)
        context.set_offline(True)
        requests=[]
        page.on("request",lambda req:requests.append(req.url))
        page.reload()
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        # Verify every declared data file is actually available and unmodified
        # while disconnected, rather than trusting the pack completion label.
        audit=page.evaluate("""async ()=>{
            const manifest=await (await fetch('offline-files.json')).json();
            let bytes=0;
            for(const [path,size,hash] of manifest){
                const response=await fetch(path);
                if(!response.ok)throw Error(path+' '+response.status);
                const data=await response.arrayBuffer();
                const actual=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),x=>x.toString(16).padStart(2,'0')).join('');
                if(data.byteLength!==size||actual!==hash)throw Error('Corrupt offline asset: '+path);
                bytes+=size;
            }
            return {count:manifest.length,bytes};
        }""")
        assert audit["count"]>=103 and audit["bytes"]>26_000_000,audit
        page.tap('#results [data-w="regret"]')
        expect(page.locator("#results .senses")).to_contain_text("WordNet")
        page.tap('#results .w[data-w="regret"] + .duplicate')
        page.wait_for_function("async()=>await navigator.clipboard.readText()==='regret'")
        page.tap('#results .star[data-save="regret"]')
        expect(page.locator("#bankCount")).to_have_text("1")
        page.tap("#bankBox summary")
        page.fill("#collection","Offline song")
        page.tap("#store")
        expect(page.locator("#collections button")).to_contain_text("Offline song (1)")
        page.tap("#bankBox summary")
        page.select_option("#mode","Related words only")
        expect(page.locator("#results h2").first).to_have_text("Related words")
        page.select_option("#mode","Rhymes only")
        page.fill("#q","nigh")
        expect(page.locator('#sug [data-w="night"]')).to_be_visible()
        page.tap('#sug [data-w="night"]')
        expect(page.locator("#status strong")).to_have_text("night")
        page.tap("#themebar .switch")
        page.get_by_role("checkbox",name="Rhymes only").check()
        expect(page.locator('#results [data-w="light"].on')).to_be_visible()
        expect(page.locator('#results .w:not(.on)')).to_have_count(0)
        page.tap("#themebar .switch")
        page.tap("#t-line")
        page.tap("#lineSample")
        expect(page.locator("#lineStatus")).to_contain_text("needs 3 more syllables")
        expect(page.locator("#lineOut [data-w]").first).to_be_visible()
        page.tap("#aiGo")
        expect(page.locator("#aiLine")).to_have_attribute("data-state","fallback",timeout=30000)
        expect(page.locator("#aiLine")).to_contain_text("offline rhyme suggestions")
        page.tap("#t-pad")
        page.fill("#pad",original)
        expect(page.locator("#scheme")).to_contain_text("AA")
        page.tap("#swapWords summary")
        expect(page.locator("#swapResults")).to_contain_text("WordNet")
        page.tap("#beats summary")
        expect(page.locator("#beats")).to_contain_text("Strong")
        page.tap("#versions summary")
        page.tap("#snapshot")
        expect(page.locator("#versions [role=status]")).to_have_text("Version saved.")
        page.tap("#padCopy")
        page.wait_for_function("async text=>await navigator.clipboard.readText()===text",arg=original)
        page.tap("#padSuno")
        page.wait_for_function("async text=>await navigator.clipboard.readText()===text",arg=original)
        with page.expect_download() as dl:
            page.tap("#padDownload")
        assert dl.value.path().read_text()==original
        with page.expect_download() as dl:
            page.tap("#padSunoDl")
        assert dl.value.path().read_text()==original
        page.fill("#pad",original+"\nChanged")
        page.get_by_role("button",name="Undo edit",exact=True).tap()
        expect(page.locator("#pad")).to_have_value(original)
        imported="An imported line ends at night"
        page.once("dialog",lambda dialog:dialog.accept())
        page.locator("#importLyrics").set_input_files({"name":"offline.txt","mimeType":"text/plain","buffer":imported.encode()})
        expect(page.locator("#pad")).to_have_value(imported)
        saved=page.locator("#versions details").filter(has_text="Saved · Love in the night").first
        if not saved.evaluate("el=>el.open"):
            saved.locator("summary").tap()
        page.once("dialog",lambda dialog:dialog.accept())
        saved.get_by_role("button",name="Restore version").tap()
        expect(page.locator("#pad")).to_have_value(original)
        page.tap("#t-rhymes")
        page.tap("#filters summary")
        page.select_option("#kind","My lyric lines")
        expect(page.locator('#results [data-w="Light shines bright"]')).to_be_visible()
        page.tap("#t-pad")
        # No live voice provider is necessary for the other local tools;
        # actual pronunciation audio has its own handset acceptance check.
        page.reload()
        expect(page.locator("#pad")).to_have_value(original,timeout=30000)
        page.tap("#devicePanel summary")
        page.tap("#diagnose")
        expect(page.locator("#devicePanel pre")).to_be_visible()
        report=json.loads(page.locator("#devicePanel pre").inner_text())
        assert report["online"] is False and original not in json.dumps(report)
        # Only the expressly requested AI fallback may attempt the configured
        # external mock endpoint; nothing else needs a live service.
        external=[r for r in requests if urlsplit(r).netloc not in ("",urlsplit(url).netloc)]
        assert all(urlsplit(r).netloc=="rhymer-ai.mock.invalid" for r in external),external


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("width", [320,360,412])
def test_short_prefix_and_one_tap_songwriter_navigation(browser, site_url, scope, width):
    # A writer can move from a short typed prefix to successive rhyme searches,
    # recent searches, the draft and line suggestions without retyping words.
    with browser.new_context(viewport={"width":width,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        page.evaluate("window.RHYME_READY")
        context.set_offline(True)
        page.fill("#q","forg")
        suggestion=page.locator('#sug [data-w="forget"]')
        expect(suggestion).to_be_visible(timeout=30000)
        suggestion.tap()
        expect(page.locator("#q")).to_have_value("forget")
        expect(page.locator("#status strong")).to_have_text("forget")
        page.tap('#results [data-w="regret"]')
        page.locator('#results .info [data-search="regret"]').tap()
        expect(page.locator("#status strong")).to_have_text("regret")
        expect(page.locator("#q")).to_have_value("regret")
        history=page.locator("#historyBox")
        history.locator("summary").tap()
        history.get_by_role("button",name="forget",exact=True).tap()
        expect(page.locator("#status strong")).to_have_text("forget")
        page.tap("#t-pad")
        page.fill("#pad","Keep original")
        page.evaluate("()=>{const p=document.querySelector('#pad');p.setSelectionRange(p.value.length,p.value.length)}")
        page.tap("#t-rhymes")
        row=page.locator('#results [data-w="regret"]')
        if row.get_attribute("aria-expanded")!="true":
            row.tap()
        page.locator('#results .info [data-insert="regret"]').tap()
        expect(page.locator("#pad")).to_have_value("Keep original regret")
        page.tap("#t-line")
        page.tap("#lineSample")
        expect(page.locator("#lineStatus")).to_contain_text("needs 3 more syllables")
        expect(page.locator("#lineOut [data-w]").first).to_be_visible()
        page.tap("#t-rhymes")
        page.fill("#q","oran")
        items=page.locator("#sug [role=option]")
        expect(items.first).to_be_visible()
        index=items.evaluate_all("(els)=>els.findIndex(el=>el.dataset.w==='orange')")
        assert index>=0
        for _ in range(index+1):
            page.press("#q","ArrowDown")
        expect(page.locator('#sug [data-w="orange"]')).to_have_attribute("aria-selected","true")
        page.press("#q","Enter")
        expect(page.locator("#q")).to_have_value("orange")
        expect(page.locator("#status strong")).to_have_text("orange")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        expect(page.locator("#pad")).to_have_value("Keep original regret")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_adjusted_matches_name_the_specific_sound_rule_offline(browser, site_url, scope):
    # An adjusted match must identify the actual rule rather than imply a
    # complete regional accent or silently label it an ordinary exact rhyme.
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=thought")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status strong")).to_have_text("thought",timeout=30000)
        context.set_offline(True)
        page.tap("#filters summary")
        cases=[("Merged","thought","cot","Cot/caught merger"),
               ("North","luck","book","STRUT → FOOT"),
               ("Flap","writer","rider","T/D flap"),
               ("PinPen","pen","pin","Pin/pen merger"),
               ("Nonrhotic","car","la","Post-vowel R dropped"),
               ("Cluster","cold","goal","Final cluster reduction"),
               ("Sung","singing","bring in","Sung -in’"),
               ("Rap","cold","goal","Rapped ending reduction")]
        for accent,query,match,label in cases:
            page.fill("#q",query)
            page.press("#q","Enter")
            expect(page.locator("#status strong")).to_have_text(query)
            page.select_option("#accent",accent)
            expect(page.locator("#status")).to_contain_text("Adjusted sounds · "+label)
            row=page.locator(f'#results [data-w="{match}"]')
            expect(row).to_be_visible(timeout=15000)
            expect(row).to_contain_text("Adjusted · "+label)
            if row.get_attribute("aria-expanded")!="true":
                row.tap()
            info=row.locator("..").locator(".info")
            expect(info).to_contain_text("Approximate sound adjustment · "+label)
            assert "Adjusted search" in info.inner_text() or "Adjusted result" in info.inner_text()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.fill("#q","cat")
        page.press("#q","Enter")
        page.select_option("#accent","Merged")
        expect(page.locator("#status")).to_contain_text("Adjusted sounds · Cot/caught merger")
        row=page.locator('#results [data-w="hat"]')
        expect(row).to_be_visible()
        expect(row).not_to_contain_text("Adjusted")
        page.select_option("#accent","")
        expect(page.locator("#status")).not_to_contain_text("Adjusted sounds")
        expect(row).not_to_contain_text("Adjusted")


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("width", [320,360])
def test_draft_history_disclosure_survives_cold_offline_reload(browser, site_url, scope, width):
    original="[Verse]\nA synthetic private line"
    with browser.new_context(viewport={"width":width,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"#pad")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        page.evaluate("window.RHYME_READY")
        page.fill("#pad",original)
        panel=page.locator("#versions")
        summary=panel.locator("summary").first
        summary.tap()
        expect(panel).to_have_attribute("open","")
        page.tap("#snapshot")
        expect(panel.locator("[role=status]")).to_have_text("Version saved.")
        saved=panel.locator("details").filter(has_text="Saved · [Verse]").first
        expect(saved).to_be_visible()
        context.set_offline(True)
        page.reload()
        expect(page.locator("#pad")).to_have_value(original,timeout=30000)
        expect(panel).to_have_attribute("open","")
        expect(saved).to_be_visible()
        page.evaluate("""()=>{
            window.historyInteractionTrace=[];
            for(const kind of ['pointerdown','click','toggle','focusin'])document.addEventListener(kind,e=>{
                const target=e.target;
                window.historyInteractionTrace.push([kind,target.tagName,target.id,target.textContent?.slice(0,70),
                    document.querySelector('#versions').open, target.open ?? null,scrollY]);
            },true);
        }""")
        page.fill("#pad",original+" changed")
        if not saved.evaluate("el=>el.open"):
            saved.locator("summary").tap()
        # A background autosave must not replace an expanded version row or
        # discard keyboard focus just before the writer taps Restore.
        expect(saved).to_have_attribute("open","")
        restore_button=saved.get_by_role("button",name="Restore version")
        restore_button.focus()
        expect(restore_button).to_be_focused()
        assert saved.evaluate("""el=>{
            const active=document.activeElement;
            window.dispatchEvent(new Event('pagehide'));
            return el.isConnected && el.open && el.contains(active) && document.activeElement===active;
        }"""), "Autosave replaced the selected version or lost focus"
        dialogs=[]
        def accept_restore(dialog):
            dialogs.append(dialog.message)
            dialog.accept()
        page.once("dialog",accept_restore)
        saved.get_by_role("button",name="Restore version").tap()
        try:
            expect(page.locator("#pad")).to_have_value(original)
        except AssertionError:
            print("Draft disclosure trace",dialogs,page.evaluate("window.historyInteractionTrace"),panel.inner_text(),
                  page.evaluate("JSON.parse(localStorage.getItem(location.pathname.includes('/phone/')?'phone-rhymer-snapshots-v1':'rhymer-snapshots-v1'))"))
            raise
        summary.tap()
        expect(panel).not_to_have_attribute("open","")
        page.reload()
        expect(page.locator("#pad")).to_have_value(original,timeout=30000)
        expect(panel).not_to_have_attribute("open","")
        summary.tap()
        expect(panel).to_have_attribute("open","")
        expect(saved).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_contractions_are_verified_without_rewriting_ambiguous_spellings(browser, site_url, engine, scope):
    from build_index import CONTRACTION_DATA, CONTRACTION_FORMS
    assert len(CONTRACTION_FORMS)==87
    expected={}
    for word in CONTRACTION_FORMS:
        entry=engine.info[word]
        assert entry["conf"]=="dict" and entry["prons"],word
        assert engine.verified_result_word(word),word
        expected[word]=entry["prons"]
    for word,reference in CONTRACTION_DATA["readings"].items():
        assert expected[word]==reference["phones"],word
    pairs=[("rant","can't"),("don't","won't"),("time","i'm"),("need","she'd"),
           ("feel","he'll"),("stairs","there's"),("chant","shan't"),("paint","mayn't"),
           ("all","y'all"),("faint","ain't")]
    for left,right in pairs:
        for query,peer in [(left,right),(right,left)]:
            assert peer in {row["word"] for row in engine.rhymes(query,limit=5000,verified_words=True)["perfect"]},(query,peer)
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=rant")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status strong")).to_have_text("rant",timeout=30000)
        context.set_offline(True)
        page.evaluate("""async ({expected, pairs})=>{
            const {W,verifiedResultWord}=soundData();
            for(const [word,readings] of Object.entries(expected)){
                const entry=W.info.get(word);
                if(!entry||entry.conf!=='dict'||!verifiedResultWord(word)||
                    JSON.stringify(entry.prons.map(p=>p.join(' ')))!==JSON.stringify(readings))
                    throw Error('Missing or altered contraction '+word);
                const resolved=SoundSearch.resolve(word,W);
                if(resolved.estimated||resolved.missing.length||!resolved.variants.length)
                    throw Error('Not a known short form '+word);
            }
            for(const [a,b] of pairs)for(const [query,peer] of [[a,b],[b,a]]){
                const rows=(await SoundSearch.run(query,{kind:'Words',range:0})).rows;
                if(!rows.some(row=>row.word===peer&&row.strength===100))
                    throw Error('Missing exact reciprocal contraction '+query+'/'+peer);
            }
            if(verifiedResultWord("o'brien"))throw Error('A proper name admitted as contraction');
            for(const word of ['cant','wont','hell','well']){
                const resolved=SoundSearch.resolve(word,W);
                if(resolved.reading && resolved.reading!==word)throw Error('Existing word rewritten '+word);
                if(!W.info.has(word))throw Error('Existing lexical entry removed '+word);
            }
        }""",{"expected":expected,"pairs":pairs})
        page.tap("#filters summary")
        page.locator("#range").fill("0")
        row=page.locator('#results [data-w="can\'t"]')
        expect(row).to_be_visible()
        expect(row).to_contain_text("Contraction")
        row.tap()
        expect(row.locator("..").locator(".info")).to_contain_text("Contraction · cannot")
        page.fill("#q","chant")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("chant")
        page.fill("#start","SH")
        page.press("#start","Tab")
        expect(page.locator("#status strong")).to_have_text("chant")
        row=page.locator('#results [data-w="shan\'t"]')
        expect(row).to_be_visible()
        row.tap()
        info=row.locator("..").locator(".info")
        expect(info).to_contain_text("Contraction · shall not")
        expect(info.get_by_role("link",name="Cambridge Dictionary")).to_have_attribute("href",CONTRACTION_DATA["readings"]["shan't"]["url"])
        expect(info).not_to_contain_text("CMUdict")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_derived_performance_readings_across_formats(browser, site_url, engine, scope):
    from build_index import INFORMAL_BASES, DOUBLE_CONTRACTIONS
    expected={}
    assert len(INFORMAL_BASES)==55 and len(DOUBLE_CONTRACTIONS)==3
    for base in INFORMAL_BASES:
        target=base[:-1]+"'"
        entry=engine.info[target]
        assert entry["conf"]=="derived" and engine.verified_result_word(target)
        assert entry["prons"]==[p.removesuffix("NG")+"N" for p in engine.info[base]["prons"] if p.endswith("IH0 NG")]
        expected[target]=[p.split() for p in entry["prons"]]
    for target,root in DOUBLE_CONTRACTIONS.items():
        entry=engine.info[target]
        assert entry["conf"]=="derived" and engine.verified_result_word(target)
        stem=engine.info[root+"n't"]["prons"][0].split()
        suffix=engine.info[root+"'ve"]["prons"][0].split()[-2:]
        assert entry["prons"]==[" ".join(stem+suffix)," ".join(stem[:-1]+suffix)]
        expected[target]=[p.split() for p in entry["prons"]]
    pairs=[["drivin","strivin"],["ridin","hidin"],["cryin","flyin"],
           ["dreamin","screamin"],["missin","kissin"],["turnin","burnin"],
           ["breakin","shakin"],["leavin","believin"],["prayin","stayin"],
           ["chasin","racin"],["lovin","shovin"]]
    aliases={k:v for k,v in engine.lookup_aliases.items() if v in expected}
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=night")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status strong")).to_have_text("night",timeout=30000)
        context.set_offline(True)
        page.evaluate("""async ({expected,pairs,aliases})=>{
            const {W,verifiedResultWord}=soundData();
            for(const [word,prons] of Object.entries(expected)){
                const q=SoundSearch.resolve(word,W);
                if(!verifiedResultWord(word)||!q.informal||q.estimated||q.missing.length||
                   JSON.stringify(q.variants)!==JSON.stringify(prons))
                    throw Error('Incorrect reviewed reading '+word+' '+JSON.stringify(q));
            }
            for(const [raw,target] of Object.entries(aliases)){
                const q=SoundSearch.resolve(raw,W);
                if(q.reading!==target||q.estimated)throw Error('Incorrect alias '+raw+' '+JSON.stringify(q));
            }
            for(const pair of pairs)for(const [a,b] of [pair,[pair[1],pair[0]]]){
                const {rows}=await SoundSearch.run(a+"’",{kind:"Words",range:0});
                if(!rows.some(x=>x.word===b+"'"&&x.strength===100)||rows.some(x=>x.word===b+"g"&&x.strength===100))
                    throw Error('Incorrect informal rhyme '+a+'/'+b);
            }
        }""",{"expected":expected,"pairs":pairs,"aliases":aliases})
        page.tap("#t-pad")
        page.fill("#pad","ridin’\nhidin’")
        expect(page.locator("#scheme")).to_have_text("Scheme AA")
        expect(page.locator("#pad")).to_have_value("ridin’\nhidin’")

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_unconventional_match_badges_and_sources_offline(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=hidin")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
        context.set_offline(True)
        row=page.locator('#results [data-w="ridin\'"]')
        expect(row).to_be_visible()
        expect(row).to_contain_text("Informal")
        expect(row).to_contain_text("Derived reading")
        row.tap()
        expect(row.locator("..").locator(".info")).to_contain_text("Derived reading")
        page.tap("#filters summary")
        page.check("#rare")
        expect(row).to_contain_text("Frequency not measured")
        page.uncheck("#rare")
        page.fill("#q","rain")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("rain")
        page.fill("#start","W")
        page.press("#start","Tab")
        expect(page.locator("#status strong")).to_have_text("rain")
        name=page.locator('#results [data-w="wayne"]')
        expect(name).to_have_count(0)
        page.check("#names")
        expect(name).to_be_visible()
        expect(name).to_contain_text("Capitalized entry")
        page.uncheck("#names")
        expect(name).to_have_count(0)
        page.fill("#start","")
        page.press("#start","Tab")
        page.fill("#q","fresh")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("fresh")
        row=page.locator('#results [data-w="sesh"]')
        expect(row).to_contain_text("Informal")
        row.tap()
        info=row.locator("..").locator(".info")
        expect(info).to_contain_text("Cambridge Dictionary")
        expect(info).not_to_contain_text("Looking up senses")
        page.fill("#q","walk")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("walk")
        match=page.evaluate("""async ()=> (await SoundSearch.run("walk",{kind:"Words",range:100})).rows.find(x=>x.word==="walks")""")
        assert match and match["variant"] and match["type"]!="Perfect",match
        page.locator("#range").fill("100")
        page.fill("#start","W")
        page.press("#start","Tab")
        row=page.locator('#results [data-w="walks"]')
        expect(row).to_be_visible()
        expect(row).to_contain_text("Similar spelling")
        expect(row).to_contain_text(match["type"])
        page.fill("#start","")
        page.press("#start","Tab")
        page.locator("#range").fill("0")
        page.fill("#q","cat")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("cat")
        row=page.locator('#results [data-w="hat"]')
        expect(row).to_be_visible()
        for label in ("Rare","Derived reading","Capitalized entry","Informal","Adjusted"):
            expect(row).not_to_contain_text(label)
        for width in (320,360,412):
            page.set_viewport_size({"width":width,"height":780})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_profanity_inventory_offline(browser, site_url, engine, scope):
    from build_index import INFORMAL_WORDS
    sourced="shite shat batshit douchebag chickenshit apeshit mindfuck dipshit badass smartass motherfucking clusterfuck".split()
    standard=("fuck fucker fucking fucked fucks motherfucker motherfuckers shit shits shitted shitting shitty "
              "bullshit bullshitting horseshit asshole assholes arse arses arsehole arseholes bastard bastards "
              "bitch bitches bitching bitchy piss pisses pissed pissing prick pricks dick dicks dickhead dickheads "
              "wank wanks wanking wanker wankers bollocks damn damned damning goddamn goddamned crap crappy "
              "crapped crapping cunt cunts twat twats jackass dumbass deadass fuckin' shittin'").split()
    expected={}
    for word in sourced+standard:
        assert engine.verified_result_word(word),word
        expected[word]=engine.info[word]["prons"]
    for word in sourced:
        assert INFORMAL_WORDS[word]["phones"] in expected[word],word
        assert INFORMAL_WORDS[word]["source"] and INFORMAL_WORDS[word]["url"].startswith("https://")
    pairs=[["night","shite","light"],["cat","shat","hat"],["luck","fuck","duck"],
           ["hit","shit","fit"],["ham","damn","jam"],["itch","bitch","pitch"],
           ["grass","ass","class"],["kiss","piss","miss"],["lick","dick","pick"],
           ["lick","prick","pick"],["hunt","cunt","punt"],["clucking","fucking","ducking"]]
    for query,peer,_ in pairs:
        assert peer in {x["word"] for x in engine.rhymes(query,limit=5000,verified_words=True)["perfect"]},(query,peer)
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=night")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status strong")).to_have_text("night",timeout=30000)
        context.set_offline(True)
        page.evaluate("""async ({expected,pairs,sourced})=>{
            const {W,verifiedResultWord}=soundData();
            for(const [word,readings] of Object.entries(expected)){
                const q=SoundSearch.resolve(word,W);
                if(!verifiedResultWord(word)||q.estimated||q.missing.length||
                    !readings.every(p=>W.info.get(word).prons.some(x=>x.join(" ")===p))||
                    !SoundSearch.hasProfanity(word))
                    throw Error("Missing profanity or incorrect reading "+word);
            }
            for(const word of sourced){
                const entry=W.lex.informalWords.get(word);
                if(!entry?.source||!entry.url||!entry.register)throw Error("Missing source "+word);
            }
            for(const word of ["class","glass","Dickens","cocktail","prickly","douche","swank","damnation","shatter","bassist"])
                if(SoundSearch.hasProfanity(word))throw Error("False profanity classification "+word);
            for(const word of ["douche bag","douche-bags","SHAT","fuckin'","shittin'"])
                if(!SoundSearch.hasProfanity(word))throw Error("Missing profanity classification "+word);
            for(const [query,peer,neutral] of pairs){
                const all=(await SoundSearch.run(query,{kind:"Words",range:0,clean:false})).rows;
                const clean=(await SoundSearch.run(query,{kind:"Words",range:0,clean:true})).rows;
                if(!all.some(x=>x.word===peer&&x.strength===100)||
                    clean.some(x=>x.word===peer)||!clean.some(x=>x.word===neutral))
                    throw Error("Incorrect controlled match "+query+"/"+peer+"/"+neutral);
            }
        }""",{"expected":expected,"pairs":pairs,"sourced":sourced})
        page.tap("#filters summary")
        page.locator("#range").fill("0")
        row=page.locator('#results [data-w="shite"]')
        expect(row).to_be_visible()
        expect(row).to_contain_text("Offensive slang")
        row.tap()
        info=row.locator("..").locator(".info")
        expect(info.get_by_role("link",name="Cambridge Dictionary")).to_have_attribute("href",INFORMAL_WORDS["shite"]["url"])
        page.check("#clean")
        expect(row).to_have_count(0)
        expect(page.locator('#results [data-w="light"]')).to_be_visible()
        page.uncheck("#clean")
        expect(row).to_be_visible()
        page.fill("#q","doucheb")
        expect(page.locator('#sug [data-w="douchebag"]')).to_be_visible()
        page.press("#q","Escape")
        page.check("#clean")
        page.fill("#q","doucheba")
        expect(page.locator('#sug [data-w="douchebag"]')).to_have_count(0)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_explicit_vocabulary_and_neutral_terms_offline(browser, site_url, engine, scope):
    from build_index import INFORMAL_WORDS, REVIEWED_WORDS
    terms=("sex sexual sexuality erotic erotica nude nudity naked nakedness intercourse orgasm orgasms orgasmic "
           "masturbation masturbate masturbating ejaculating ejaculation ejaculate penis penile vagina vaginal vulva "
           "clitoris clitoral testicle testicles scrotum rectum anus anal breast breasts nipple nipples genital genitals "
           "genitalia horny porn porno pornography pornographic blowjob blowjobs handjob handjobs rimjob rim-job fellatio "
           "cunnilingus sodomy sodomize dildo dildos vibrator vibrators erection erections erect boner boners boob boobs "
           "tits titties titty pussy pussies cock cocks dick dicks balls testicular semen sperm cum cumming condom condoms "
           "fetish fetishes kink kinky arousal aroused arouse libido lubricate lubricant").split()
    slang={w:INFORMAL_WORDS[w] for w in "handjob handjobs rimjob rim-job titty titties cumming blowjob".split()}
    reviewed={w:entry for w,entry in REVIEWED_WORDS.items() if w in terms}
    assert len(terms)==92 and {"orgasmic","clitoral","scrotum","kink"}<=reviewed.keys()
    expected={}
    for word in terms:
        assert engine.verified_result_word(word),word
        expected[word]=engine.info[word]["prons"]
    for word,entry in (slang|reviewed).items():
        assert entry["phones"] in expected[word]
        assert entry["url"].startswith("https://") and entry["source"]
    for word,base in [("handjobs","handjob"),("titties","titty")]:
        assert engine.info[word]["conf"]=="derived"
        assert engine.info[word]["prons"]==[slang[base]["phones"]+" Z"]
    assert engine.info["rim-job"]["conf"]=="derived"
    assert engine.info["rim-job"]["prons"]==engine.info["rimjob"]["prons"]
    pairs=[["next","sex"],["dude","nude"],["horn","porn"],["think","kink"],["kitty","titty"],["totem","scrotum"],["literal","clitoral"]]
    for query,peer in pairs:
        assert peer in {x["word"] for x in engine.rhymes(query,limit=5000,verified_words=True)["perfect"]},(query,peer)
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=think")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status strong")).to_have_text("think",timeout=30000)
        context.set_offline(True)
        page.evaluate("""async ({expected,pairs,slang,reviewed})=>{
            const {W,verifiedResultWord}=soundData();
            for(const [word,readings] of Object.entries(expected)){
                const q=SoundSearch.resolve(word,W);
                if(!verifiedResultWord(word)||q.estimated||q.missing.length||
                    !readings.every(p=>W.info.get(word).prons.some(x=>x.join(" ")===p)))
                    throw Error("Missing verified vocabulary "+word);
            }
            for(const [word,entry] of Object.entries(reviewed)){
                const q=SoundSearch.resolve(word,W);
                if(q.informal||SoundSearch.hasProfanity(word)||W.lex.reviewedWords.get(word)?.source!==entry.source)
                    throw Error("Neutral vocabulary mislabeled "+word);
            }
            for(const [word,entry] of Object.entries(slang)){
                const q=SoundSearch.resolve(word,W);
                if(!q.informal||!SoundSearch.hasProfanity(word)||W.lex.informalWords.get(word)?.source!==entry.source)
                    throw Error("Missing explicit register "+word);
            }
            for(const [query,peer] of pairs){
                const rows=(await SoundSearch.run(query,{kind:"Words",range:0})).rows;
                if(!rows.some(x=>x.word===peer&&x.strength===100))throw Error("Missing verified rhyme "+query+"/"+peer);
            }
            for(const word of ["tittivate","blow","hand","rim","kink","scrotum","breast","condom","sexual"])
                if(SoundSearch.hasProfanity(word))throw Error("Neutral word suppressed "+word);
        }""",{"expected":expected,"pairs":pairs,"slang":slang,"reviewed":reviewed})
        page.tap("#filters summary")
        page.locator("#range").fill("0")
        row=page.locator('#results [data-w="kink"]')
        expect(row).to_be_visible()
        expect(row).to_contain_text("General English")
        row.tap()
        info=row.locator("..").locator(".info")
        expect(info.get_by_role("link",name="Cambridge Dictionary")).to_have_attribute("href",REVIEWED_WORDS["kink"]["url"])
        page.check("#clean")
        expect(row).to_be_visible()
        page.fill("#q","totem")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("totem")
        row=page.locator('#results [data-w="scrotum"]')
        expect(row).to_be_visible()
        expect(row).to_contain_text("Anatomical term")
        page.uncheck("#clean")
        page.fill("#q","pretty")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("pretty")
        row=page.locator('#results [data-w="titty"]')
        expect(row).to_be_visible()
        expect(row).to_contain_text("Offensive slang")
        page.check("#clean")
        expect(row).to_have_count(0)
        expect(page.locator('#results [data-w="kitty"]')).to_be_visible()
        page.uncheck("#clean")
        expect(row).to_be_visible()
        page.tap("#t-pad")
        original="Neutral anatomical terms: scrotum and clitoral.\nExplicit original text: titty."
        page.fill("#pad",original)
        page.tap("#t-rhymes")
        page.check("#clean")
        page.tap("#t-pad")
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_uncertain_query_pronunciation_flags_survive_offline_navigation(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=vlog")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status")).to_contain_text("Estimated pronunciation",timeout=30000)
        expect(page.locator("#status strong")).to_have_text("vlog")
        context.set_offline(True)
        first=page.locator("#results .w").first
        expect(first).to_be_visible()
        expect(first).to_contain_text("Estimated query")
        word=first.get_attribute("data-w")
        first.tap()
        info=first.locator("..").locator(".info")
        expect(info).to_contain_text("these sound comparisons are provisional")
        page.reload()
        expect(page.locator("#status")).to_contain_text("Estimated pronunciation",timeout=30000)
        row=page.locator(f'#results [data-w="{word}"]')
        expect(row).to_contain_text("Estimated query")
        expect(row).to_have_attribute("aria-expanded","true")
        expect(row.locator("..").locator(".info")).to_contain_text("these sound comparisons are provisional")
        if not page.locator("#filters").evaluate("el=>el.open"):
            page.tap("#filters summary")
        page.fill("#readAs","night")
        page.press("#readAs","Tab")
        expect(page.locator("#status")).to_contain_text("Read as night")
        expect(page.locator("#status")).not_to_contain_text("Estimated pronunciation")
        row=page.locator('#results [data-w="light"]')
        expect(row).to_be_visible()
        expect(row).not_to_contain_text("Estimated query")
        row.tap()
        expect(row.locator("..").locator(".info")).not_to_contain_text("provisional")
        page.fill("#readAs","")
        page.press("#readAs","Tab")
        page.fill("#q","qxzqzq night")
        page.press("#q","Enter")
        expect(page.locator("#status")).to_contain_text("Unknown words: qxzqzq")
        row=page.locator('#results [data-w="light"]')
        expect(row).to_be_visible()
        expect(row).to_contain_text("Partial query")
        row.tap()
        expect(row.locator("..").locator(".info")).to_contain_text("Unrecognized words in the query were not compared")
        page.fill("#q","night")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("night")
        row=page.locator('#results [data-w="light"]')
        expect(row).not_to_contain_text("Partial query")
        expect(row).not_to_contain_text("Estimated query")
        page.fill("#q","qxzqzq")
        page.press("#q","Enter")
        expect(page.locator("#status")).to_contain_text("Unknown words: qxzqzq")
        expect(page.locator("#results .w")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_line_tools_do_not_promote_estimated_readings(browser, site_url, engine, scope):
    cases=[
        ("zzqxnight",["light","zzqxnight","blue"]),
        ("vlog",["fog","dog","blue"]),
        ("night",["zzqxnight","light","blue"]),
        ("blue night",["true zzqxnight light","true light"]),
    ]
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=night")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status strong")).to_have_text("night",timeout=30000)
        context.set_offline(True)
        for line,candidates in cases:
            expected=engine.rank_lines(line,candidates)
            actual=page.evaluate("""async ({line,lines})=>(await fetch("api/rank_lines",{method:"POST",body:JSON.stringify({line,lines})})).json()""",{"line":line,"lines":candidates})
            by_text=lambda result:{row["text"]:(row["tier"],row["multi"]) for row in result["lines"]}
            assert by_text(actual)==by_text(expected),(line,actual,expected)
            if line in ("zzqxnight","vlog"):
                assert all(row["tier"] in ("none","repeat") and row["multi"]==0 for row in actual["lines"])
            if line=="night":
                assert by_text(actual)["zzqxnight"]==("none",0)
                assert by_text(actual)["light"]==("perfect",0)
            if line=="blue night":
                assert by_text(actual)["true zzqxnight light"]==("perfect",0)
        for query in ("vlog","zzqxnight","night"):
            actual=page.evaluate("""async q=>(await fetch("api/line?"+new URLSearchParams({prev:q,line:"",limit:"20"}))).json()""",query)
            expected=engine.line_help(query,limit=20)
            assert actual["suggestions"]==expected["suggestions"],query
            if query=="night":
                assert actual["suggestions"]["perfect"]
                assert all(row["conf"] in ("dict","derived") for rows in actual["suggestions"].values() for row in rows)
            else:
                assert not any(actual["suggestions"].values())
                assert not actual["prev"]["words"][-1]["known"]
        for word,items in [("vlog",["fog","dog"]),("zzqxnight",["light"]),("night",["light","vlog light","zzqxnight light"])]:
            result=page.evaluate("""async ({word,items})=>(await fetch("api/verify",{method:"POST",body:JSON.stringify({word,items})})).json()""",{"word":word,"items":items})
            assert result==engine.verify(word,items)
            assert [x["text"] for x in result["items"]]==(["light"] if word=="night" else [])
        page.tap("#t-line")
        for query in ("zzqxnight","vlog"):
            page.fill("#prevLine",query)
            page.fill("#curLine","")
            page.tap("#lineGo")
            expect(page.locator("#lineStatus")).to_contain_text("No verified pronunciation")
            expect(page.locator("#lineOut .sugw")).to_have_count(0)
        page.fill("#prevLine","night")
        page.tap("#lineGo")
        expect(page.locator("#lineOut [data-w='light']")).to_be_visible()
        page.tap("#t-pad")
        page.fill("#pad","blue zzqxnight light\ntrue light")
        expect(page.locator("#beats .links")).to_be_empty()
        page.fill("#pad","zzzqx motion\nocean")
        expect(page.locator("#beats .links")).to_contain_text("2 matching syllables")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")

def test_phone_rejects_unverified_lexical_metadata_before_showing_definitions(browser, site_url):
    page=browser.new_page(service_workers="block",viewport={"width":320,"height":780},has_touch=True)
    def altered(route):
        response=route.fetch()
        data=response.json()
        data["informal_words"]["sesh"]["meaning"]="Fabricated definition fixture."
        route.fulfill(json=data)
    page.route("**/phone/data/lex.json",altered)
    page.goto(site_url+"phone/?w=fresh")
    expect(page.locator("#status")).to_have_attribute("data-state","error",timeout=30000)
    assert page.evaluate("soundData().W===null")
    expect(page.locator("#results .w")).to_have_count(0)
    page.unroute("**/phone/data/lex.json")
    page.reload()
    expect(page.locator("#status strong")).to_have_text("fresh",timeout=30000)
    row=page.locator('#results [data-w="sesh"]')
    row.tap()
    expect(row.locator("..").locator(".senses")).to_contain_text("time spent practicing")
    expect(row.locator("..").locator(".senses")).not_to_contain_text("Fabricated definition fixture")
    page.close()

def test_phone_definition_source_bytes_and_embedded_digests(site_url):
    import base64
    import hashlib
    from pathlib import Path
    root=Path(ROOT)/"site"
    manifest=json.loads((root/"phone/data/manifest.json").read_text())
    shim=(root/"phone/api-shim.js").read_text()
    assert "__PHONE_DICTIONARY_MANIFEST__" not in shim
    for letter in "abcdefghijklmnopqrstuvwxyz":
        path=f"data/definitions/{letter}.json"
        payload=(root/"phone"/path).read_bytes()
        assert payload==(root/path).read_bytes(),path
        digest="sha256-"+base64.b64encode(hashlib.sha256(payload).digest()).decode("ascii")
        assert manifest["integrity"][path]==digest and digest in shim,path
    for path in ("data/lex.json","data/words-0.json"):
        payload=(root/"phone"/path).read_bytes()
        digest="sha256-"+base64.b64encode(hashlib.sha256(payload).digest()).decode("ascii")
        assert manifest["integrity"][path]==digest and digest in shim,path

def test_expression_bank_contains_only_verified_token_readings(site_url, engine):
    from pathlib import Path
    from build_lexicon import expression_has_verified_phones, reviewed_expression
    root=Path(ROOT)/"site"
    primary=json.loads((root/"data/expressions.json").read_text())
    preview=json.loads((root/"phone/data/expressions.json").read_text())
    assert primary==preview
    assert len(primary)>=12000
    # P202 restored three exact existing phrase sequences after source review.
    assert primary["fat is flavour"]=="F AE1 T IH0 Z F L EY1 V ER0"
    assert primary["hanging offence"]=="HH AE1 NG IH0 NG AH0 F EH1 N S"
    assert primary["work it out on the remix"]=="W ER1 K IH0 T AW1 T AA0 N DH AH0 R IY1 M IH0 K S"
    for phrase,reading in primary.items():
        assert all(engine.info[token]["conf"] in ("dict","derived") for token in phrase.split()),phrase
        assert expression_has_verified_phones(phrase,reading,engine.info),(phrase,reading)
        assert reviewed_expression(phrase,reading,engine.info)==reading,(phrase,reading)
    assert primary["go batshit"].endswith("B AE1 T SH IH2 T")
    assert "EH1 M" not in primary["shoot 'em up"]
    assert reviewed_expression("made zzqxnight","M EY1 D N AY1 T",engine.info) is None
    assert reviewed_expression("go vlog","G OW1 V L AA1 G",engine.info) is None
    assert reviewed_expression("go batshit","G OW1 B AE1 CH AH0 T",engine.info)==primary["go batshit"]

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_no_invented_lexical_results_or_phrases_offline(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        context.set_offline(True)
        page.evaluate("""async ()=>{
            const {W}=soundData();
            const queries=["forget","night","purple","silver","month","truth","love","vlog","loooove","aight","shite","zzqxnight"];
            for(const query of queries){
                for(const kind of ["Words","Phrases"]){
                    const result=await SoundSearch.run(query,{kind,range:24});
                    for(const row of result.rows){
                        if(row.record.conf==="phrase"){
                            if(row.word.split(" ").some(w=>!["dict","derived"].includes(W.info.get(w)?.conf)))
                                throw Error("Unverified phrase "+row.word);
                        }else if(!["dict","derived"].includes(row.record.conf)||!W.info.has(row.word)){
                            throw Error("Unverified lexical result "+row.word);
                        }
                    }
                }
            }
            const data=await SoundSearch.run("night",{kind:"My lyric lines",range:100,
                lyrics:"blue zzqxnight\\nbright light\\nwe vlog tonight\\nI know the light"});
            if(data.rows.some(row=>row.word.includes("zzqxnight")||row.word.includes("vlog")))
                throw Error("Unverified personal line admitted");
            const suggestions=await (await fetch("api/suggest?verified_words=1&q=zzqx")).json();
            if(suggestions.suggestions.length)throw Error("Invented word in autocomplete");
            const verified=await (await fetch("api/verify",{method:"POST",body:JSON.stringify({
                word:"night",items:["zzqxnight","vlog light","light","we went bright"]
            })})).json();
            if(verified.items.some(row=>row.text.includes("zzqx")||row.text.includes("vlog"))||
                !verified.items.some(row=>row.text==="light"))throw Error("Unverified brainstorm result");
        }""")
        page.fill("#q","zzqxnight")
        page.press("#q","Enter")
        expect(page.locator("#status")).to_contain_text("Unknown words")
        expect(page.locator("#results .w")).to_have_count(0)
        expect(page.locator("#q")).to_have_value("zzqxnight")

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_generated_padding_is_not_presented_as_a_songwriting_suggestion(browser, site_url, engine, scope):
    source="I know I will never go"
    padded=["I can not let go so so","Oh oh oh oh","I wanted to go and","I will go yeah oh"]
    useful=["I just wanted to know","I saw the gentle glow","I watch the river flow though","I know that too"]
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        requests=[]
        def mock_worker(route):
            if route.request.method=="OPTIONS":
                return route.fulfill(status=204,headers={"Access-Control-Allow-Origin":"*",
                    "Access-Control-Allow-Methods":"POST","Access-Control-Allow-Headers":"Content-Type"})
            requests.append(json.loads(route.request.post_data))
            return route.fulfill(status=200,content_type="application/json",
                headers={"Access-Control-Allow-Origin":"*"},
                body=json.dumps({"lines":padded+useful,"model":"fixture"}))
        page.route("https://rhymer-ai.mock.invalid/**",mock_worker)
        page.goto(site_url+scope+"?w=go")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status strong")).to_have_text("go",timeout=30000)
        for line,candidates in [(source,padded+useful),
                                 ("I never thought I'd see you",["I still believe in you too","I remember something new"]),
                                 ("oh yeah oh",["yeah oh yeah","oh oh oh"])]:
            data=page.evaluate("""async ({line,lines})=>(await fetch("api/rank_lines",{method:"POST",body:JSON.stringify({line,lines})})).json()""",{"line":line,"lines":candidates})
            expected=engine.rank_lines(line,candidates)
            actual_by={x["text"]:x for x in data["lines"]}
            expected_by={x["text"]:x for x in expected["lines"]}
            for candidate in candidates:
                a,b=actual_by[candidate],expected_by[candidate]
                assert a["forced"]==b["forced"],(line,candidate,a,b)
                if candidate in padded:
                    assert a["forced"] and a["score"]==0 and not a["keep"]
        page.tap("#t-pad")
        original="Oh yeah oh yeah\nI like deliberately repeated words"
        page.fill("#pad",original)
        page.tap("#t-line")
        page.fill("#prevLine",source)
        page.fill("#curLine","My original unfinished line")
        page.tap("#aiGo")
        expect(page.locator("#aiLine")).to_have_attribute("data-state","done",timeout=30000)
        generated=page.locator("#aiLine .ail")
        expect(generated.filter(has_text="I just wanted to know")).to_be_visible()
        expect(generated.filter(has_text="I saw the gentle glow")).to_be_visible()
        for line in padded:
            expect(generated.filter(has_text=line)).to_have_count(0)
        assert len(requests)==1
        expect(page.locator("#curLine")).to_have_value("My original unfinished line")
        page.tap("#t-pad")
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_related_quality_and_ai_pronunciation_gate(browser, site_url, engine, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        requested=[]
        def mock_worker(route):
            if route.request.method=="OPTIONS":
                return route.fulfill(status=204,headers={"Access-Control-Allow-Origin":"*",
                    "Access-Control-Allow-Methods":"POST","Access-Control-Allow-Headers":"content-type"})
            requested.append(route.request.post_data_json)
            return route.fulfill(status=200,content_type="application/json",headers={"Access-Control-Allow-Origin":"*"},
                body=json.dumps({"lines":["I just wanted to know","I saw the gentle glow"],"model":"test"}))
        page.route("https://rhymer-ai.mock.invalid/**",mock_worker)
        page.goto(site_url+scope+"?w=night")
        expect(page.locator("#status strong")).to_have_text("night",timeout=30000)
        for word in ["night","light","heart","snow","death","go","rap","world"]:
            actual=page.evaluate("""async word=>(await fetch('api/related?word='+word+'&limit=1000&phrases=300')).json()""",word)
            expected=engine.related(word,limit=1000,phrases=300)
            assert [(r["word"],r["tier"]) for r in actual["related"]]==[(r["word"],r["tier"]) for r in expected["related"]],word
            assert [(r["text"],r["tier"]) for r in actual["phrases"]]==[(r["text"],r["tier"]) for r in expected["phrases"]],word
            assert all(r["conf"] in ("dict","derived") for r in actual["related"])
        page.tap("#t-line")
        page.fill("#curLine","Keep my unfinished line")
        for line in ["I remember zzqxnight","I still vlog"]:
            page.fill("#prevLine",line)
            page.tap("#aiGo")
            expect(page.locator("#aiLine")).to_have_attribute("data-state","fallback",timeout=30000)
            expect(page.locator("#aiLine .aistatus")).to_contain_text("Ending pronunciation is not verified")
            assert not requested
        page.fill("#prevLine","I zzqxnight I will never go")
        page.tap("#aiGo")
        expect(page.locator("#aiLine")).to_have_attribute("data-state","done",timeout=30000)
        assert len(requested)==1
        assert "rhythm" not in requested[0] and requested[0]["end_word"]=="go"
        expect(page.locator("#curLine")).to_have_value("Keep my unfinished line")

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_written_abbreviations_and_reading_labels(browser, site_url, engine, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=rd.")
        expect(page.locator("#status strong")).to_have_text(re.compile(r"rd\.",re.I),timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        original="Dr. Lee saw Mr. Smith\nI left the dept.\nMain Rd."
        for short,full in [("rd","road"),("dept","department"),("blvd","boulevard"),
                           ("approx","approximately"),("prof","professor"),("ave","avenue"),
                           ("dr","doctor"),("st","saint"),("vs","versus"),("etc","etc"),("mr","mister"),("mrs","missus")]:
            result=page.evaluate("""async ({short,full})=>{
              const p=await SoundSearch.run(short+".",{kind:"Words",range:24});
              const d=await (await fetch("api/rhymes?verified_words=1&word="+short+".")).json();
              const {W}=soundData(), entry=W.lex.reviewedWords.get(short);
              return {missing:p.missing,estimated:p.estimated,pron:p.variants.map(p=>p.join(" ")),
                 api:d.pronunciations,source:entry?.source,register:entry?.register};
            }""",{"short":short,"full":full})
            assert not result["missing"] and not result["estimated"],(short,result)
            assert set(result["pron"])==set(result["api"])==set(engine.info[short]["prons"]),short
            assert result["register"]=="Written abbreviation" and "Cambridge Dictionary" in result["source"]
        for word,labels in [("Dr.",["doctor","drive"]),("St.",["saint","street"]),("Prof.",["professor","shortened"]),("Ave.",["avenue","Ave Maria"])]:
            page.fill("#q",word)
            page.press("#q","Enter")
            expect(page.locator("#status strong")).to_have_text(re.compile(re.escape(word),re.I),timeout=30000)
            for label in labels:
                expect(page.locator("#pron option").filter(has_text=label)).to_have_count(1)
        page.evaluate("""async ()=>{
          for(const [word,first,second] of [["Dr.","five","proctor"],["St.","meet","paint"]]){
            for(const [pron,yes,no] of [["0",first,second],["1",second,first]]){
              const r=await SoundSearch.run(word,{kind:"Words",range:0,pron});
              const exact=new Set(r.rows.filter(x=>x.strength===100).map(x=>x.word));
              if(!exact.has(yes)||exact.has(no))throw Error(word+" "+pron+" "+yes+" "+no);
            }
          }
        }""")
        # The abbreviation ranks below ordinary words. Use the existing
        # letter-length filter rather than assuming it is on the first page.
        page.tap("#filters summary")
        page.fill("#maxl","2")
        page.fill("#q","road")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("road",timeout=30000)
        row=page.locator('#results [data-w="rd"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Written abbreviation")
        details=row.locator("..").locator(".senses")
        expect(details).to_contain_text("Written abbreviation for a road name")
        expect(details.get_by_role("link",name=re.compile("Cambridge Dictionary"))).to_have_attribute("href","https://dictionary.cambridge.org/us/dictionary/english/rd")
        page.tap("#t-pad")
        page.fill("#pad",original)
        expect(page.locator("#pad")).to_have_value(original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(row["text"] for row in data["lines"])==original
        assert data["lines"][1]["words"][-1]["known"] and data["lines"][2]["words"][-1]["known"]

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_case_sensitive_initialisms_offline(browser, site_url, engine, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=US")
        expect(page.locator("#status strong")).to_have_text("US",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        for lower,upper in [("us","US"),("ai","AI"),("id","ID"),("it","IT")]:
            canonical=".".join(lower)+"."
            for word in [lower,upper,canonical.upper(),canonical]:
                actual=page.evaluate("""async word=>{
                  const r=await SoundSearch.run(word,{kind:"Words",range:0});
                  const a=await (await fetch('api/rhymes?verified_words=1&word='+encodeURIComponent(word))).json();
                  return {last:r.last,variants:r.variants.map(p=>p.join(" ")),api:a.pronunciations,
                          exact:r.rows.filter(x=>x.strength===100).map(x=>x.word)};
                }""",word)
                expect_norm=lower if word==lower else canonical
                assert actual["last"]==expect_norm,(word,actual)
                assert set(actual["variants"])==set(actual["api"])==set(engine.info[expect_norm]["prons"]),word
            if lower=="us":
                assert "yes" in actual["exact"] and "bus" not in actual["exact"]
        for word in ["NASA","NATO","UNESCO","UNICEF","ASAP","FBI","GPS","USB","DNA"]:
            assert page.evaluate("""async word=>{const r=await SoundSearch.run(word,{kind:"Words",range:24});
                return !r.estimated&&!r.missing.length&&!!soundData().W.lex.reviewedWords.get(r.last)?.display}""",word)
        page.fill("#q","yes")
        page.press("#q","Enter")
        row=page.locator('#results [data-w="u.s."]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("US")
        expect(row).to_contain_text("Initialism")
        expect(row.locator("..").locator(".senses")).to_contain_text("United States of America")
        page.fill("#q","bus")
        page.press("#q","Enter")
        row=page.locator('#results [data-w="us"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Pronoun")
        details=row.locator("..").locator(".senses")
        expect(details).to_contain_text("First-person plural object pronoun")
        expect(details).not_to_contain_text("United States")
        original="They saw us\nThey saw US\nMeet ID\nMeet id\nWe use AI\nIt is IT\nU.S. and A.I."
        page.tap("#t-pad")
        page.fill("#pad",original)
        actual=page.evaluate("""async text=>(await fetch('api/analyze',{method:'POST',body:JSON.stringify({text})})).json()""",original)
        expected=engine.analyze(original)
        assert "\n".join(row["text"] for row in actual["lines"])==original
        assert [row["words"][-1]["norm"] for row in actual["lines"]]==[row["words"][-1]["norm"] for row in expected["lines"]]
        for word,items in [("yes",["US","us","less"]),("fuss",["US","bus"])]:
            actual=page.evaluate("""async ({word,items})=>(await fetch('api/verify',{method:'POST',body:JSON.stringify({word,items})})).json()""",{"word":word,"items":items})
            assert actual==engine.verify(word,items)
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_compound_vocabulary_source_readings_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    words="soundscape wordplay heartstrings songwriting beatboxing beatboxer backbeat soundboard windblown sandcastle sandcastles foghorn babysit nonwhite nonpaying soundcheck overdub".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=club")
        expect(page.locator("#status strong")).to_have_text("club",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        for word in words:
            actual=page.evaluate("""async word=>{
              const result=await SoundSearch.run(word,{kind:"Words",range:24});
              const r=await (await fetch("api/suggest?verified_words=1&limit=100&q="+word.slice(0,-1))).json();
              const w=soundData().W.info.get(word), entry=soundData().W.lex.reviewedWords.get(word);
              return {missing:result.missing,estimated:result.estimated,prons:result.variants.map(p=>p.join(" ")),
                conf:w.conf,suggestions:r.suggestions,source:entry.source};
            }""",word)
            assert not actual["missing"] and not actual["estimated"],word
            assert actual["conf"]==engine.info[word]["conf"]
            assert set(actual["prons"])==set(engine.info[word]["prons"])
            assert word in actual["suggestions"],word
            assert actual["source"]==REVIEWED_WORDS[word]["source"]
        page.evaluate("""async ()=>{
            for(const pair of [["nonwhite","non-white"],["nonpaying","non-paying"],["overdub","club"]])
              for(const [a,b] of [pair,[pair[1],pair[0]]]){
                const r=await SoundSearch.run(a,{kind:"Words",range:0});
                if(!r.rows.some(row=>row.word===b&&row.strength===100))throw Error(a+" / "+b);
              }
            // CMUdict gives babysit versus baby-sit different final stress.
            for(const [a,b] of [["babysit","baby-sit"],["baby-sit","babysit"]]){
              const strict=await SoundSearch.run(a,{kind:"Words",range:0});
              const creative=await SoundSearch.run(a,{kind:"Words",range:100});
              if(strict.rows.some(row=>row.word===b)||!creative.rows.some(row=>row.word===b&&row.strength===73&&row.type==="Family"))
                throw Error("Stress distinction lost: "+a+" / "+b);
            }
        }""")
        row=page.locator('#results [data-w="overdub"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Musical compound")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("Record additional sound")
        expect(box.get_by_role("link",name=re.compile("Oxford Advanced American"))).to_have_attribute("href",REVIEWED_WORDS["overdub"]["url"])
        raw="Your heartstrings\nAn empty soundscape\nI build sandcastles\nI overdub"
        page.tap("#t-pad")
        page.fill("#pad",raw)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",raw)
        assert "\n".join(row["text"] for row in data["lines"])==raw
        assert all(row["words"][-1]["known"] for row in data["lines"])
        expect(page.locator("#pad")).to_have_value(raw)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_hyphenated_vocabulary_across_formats(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    words="lo-fi low-fi singer-songwriter old-school high-pitched low-pitched one-liner hard-hitting life-changing heart-wrenching mind-blowing jaw-dropping off-the-cuff hand-me-down make-believe back-to-back sun-baked over-the-top self-esteem self-doubt finger-picking fingerpicking".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=lo-fi")
        expect(page.locator("#status strong")).to_have_text("lo-fi",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            if(!W.lex.reviewedWords.get(word)?.source||W.info.get(word)?.conf!=="dict")throw Error("Missing "+word)
            for(const sep of ["-","‐","‑"]){
              const query=word.replaceAll("-",sep),r=await SoundSearch.run(query,{kind:"Words",range:0});
              if(r.last!==word||r.estimated||r.missing.length||!r.variants.some(p=>p.join(" ")===entry.phones))throw Error(query)
              const data=await(await fetch('api/rhymes?verified_words=1&word='+encodeURIComponent(query))).json();
              if(!data.pronunciations.includes(entry.phones))throw Error("API "+query)
            }
          }
          for(const pair of [["lo-fi","low-fi"],["finger-picking","fingerpicking"],["high-pitched","low-pitched"]])
            for(const [a,b] of [pair,[pair[1],pair[0]]]){
              const result=await SoundSearch.run(a,{kind:"Words",range:0});
              if(!result.rows.some(row=>row.word===b&&row.strength===100))throw Error(a+" / "+b)
            }
        }""",{w:REVIEWED_WORDS[w] for w in words})
        row=page.locator('#results [data-w="low-fi"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Hyphenated compound")
        details=row.locator("..").locator(".senses")
        expect(details).to_contain_text("Audio reproduction of low fidelity")
        expect(details.get_by_role("link",name=re.compile("Cambridge Dictionary"))).to_have_attribute("href",REVIEWED_WORDS["low-fi"]["url"])
        original="That old‑school singer‐songwriter\nA one-liner, off‑the‑cuff\nFinger‑picking through self‐doubt"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(row["text"] for row in data["lines"])==original
        assert [r["words"][-1]["norm"] for r in data["lines"]]==["singer-songwriter","off-the-cuff","self-doubt"]
        assert all(r["words"][-1]["known"] for r in data["lines"])
        expect(page.locator("#pad")).to_have_value(original)


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_documented_abbreviation_ranking_in_both_formats(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=beat")
        expect(page.locator("#status strong")).to_have_text("beat",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async ()=>{
          for(const word of ["ain't","beat"]){
            const rows=(await SoundSearch.run(word,{sort:"score"})).rows;
            const st=rows.find(x=>x.word==="st");
            if(!st||st.strength!==100||rows[0].word==="st"||st.fragment)throw Error("Written abbreviation ranking "+word);
            if(SoundSearch.ranking){
              const breakdown=SoundSearch.ranking(st);
              if(!breakdown.some(([name,points])=>name==="Written abbreviation"&&points===-10))throw Error("Missing ranking explanation");
            }
          }
        }""")

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_documented_vocal_expressions_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    words="uh-huh hmm shh phew whew whoa ah uh um ugh nah yep yup nope yikes ow ouch oi oy yippee yo hey psst woah umm argh boop boing woo-hoo woohoo doo-wop pow".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=flow")
        expect(page.locator("#status strong")).to_have_text("flow",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:24});
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||!q.variants.some(p=>p.join(" ")===entry.phones))throw Error(word);
          }
          for(const word of ["psst","shh"]){
            const q=await SoundSearch.run(word,{kind:"Words",range:100});
            if(q.variants.some(p=>SoundSearch.stress(p))||q.rows.some(x=>x.strength===100&&x.type==="Perfect"))
              throw Error("Fabricated vowel rhyme: "+word);
          }
          const q=await SoundSearch.run("hmm",{kind:"Words",range:0});
          if(q.variants.length!==2||!q.variants.some(p=>!SoundSearch.stress(p))||!q.variants.some(p=>SoundSearch.stress(p)))throw Error("Humming variants");
          for(const word of ["flow","whoa"]){
            const r=await SoundSearch.run(word,{kind:"Words",range:0,pos:"interj"});
            if(!r.rows.some(x=>x.word==="woah")||r.rows.some(x=>!x.record.pos.includes("interj")))throw Error("Interjection filter");
            if(SoundSearch.ranking&&word==="flow"&&!SoundSearch.ranking(r.rows.find(x=>x.word==="woah")).some(([name,points])=>name==="Vocal expression"&&points===-6))throw Error("Missing vocal relevance explanation");
          }
          const unknown=await SoundSearch.run("zzqxvocal",{kind:"Words",range:100});
          if(!unknown.missing.length||unknown.rows.length)throw Error("Invented vocalization admitted");
        }""",{w:REVIEWED_WORDS[w] for w in words})
        result=page.evaluate("""async()=>(await fetch("api/rhymes?word=flow&verified_words=1&pos=interj&limit=5000")).json()""")
        assert {"whoa","woah","yo"}<={r["word"] for r in result["perfect"]}
        page.tap("#filters summary")
        page.select_option("#pos","interj")
        row=page.locator('#results [data-w="woah"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Vocal expression")
        expect(row.locator("..").locator(".senses")).to_contain_text("alternate spelling of whoa")
        page.select_option("#pos","")
        page.fill("#q","psst")
        page.press("#q","Enter")
        expect(page.locator("#status")).to_contain_text("No vowel",timeout=30000)
        original="Shh! Hmm, psst!\nWoo-hoo, woah\nDoo-wop boing"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(row["text"] for row in data["lines"])==original
        assert all(w["known"] for line in data["lines"] for w in line["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_attested_spoken_reductions_offline(browser, site_url, engine, scope):
    from build_index import INFORMAL_WORDS
    words="gimme lemme hafta dunno ya c'mon outta shoulda coulda woulda oughta lotta whaddya gotcha betcha dontcha didja innit tryna imma getcha yessir nothin' goin' i'mma don'tcha outa".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=coulda")
        expect(page.locator("#status strong")).to_have_text("coulda",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||!q.informal||
               !q.variants.some(p=>p.join(" ")===entry.phones))throw Error("Unverified "+word);
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!r.suggestions.includes(word))throw Error("Autocomplete "+word);
          }
          for(const [a,b] of [["coulda","shoulda"],["woulda","coulda"],["imma","i'mma"],["dontcha","don'tcha"],["outta","outa"]]){
            const r=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!r.rows.some(x=>x.word===b&&x.strength===100))throw Error(a+" / "+b);
          }
          if(W.info.get("dontcha").pos.length)throw Error("Invented part of speech");
        }""",{w:INFORMAL_WORDS[w] for w in words})
        row=page.locator('#results [data-w="shoulda"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Informal reduction")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("should have")
        expect(box.get_by_role("link",name=re.compile("Wiktionary"))).to_have_attribute("href",INFORMAL_WORDS["shoulda"]["url"])
        original="Imma go, shoulda stayed\nWhaddya want, dontcha know\nI'mma try, tryna rhyme\nGoin' home, nothin' left"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(row["text"] for row in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_uncommon_lyric_vocabulary_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    words="susurrus susurration petrichor sibilance solipsism desideratum threnody lacuna aphelion elegiac dolorous numinous crepuscular desuetude".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=tuna")
        expect(page.locator("#status strong")).to_have_text("tuna",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               q.variants.length!==1||q.variants[0].join(" ")!==entry.phones||
               !entry.pos.every(p=>W.info.get(word).pos.includes(p))||!r.suggestions.includes(word))
              throw Error("Unverified "+word);
          }
          for(const [a,b] of [["lacuna","tuna"],["susurration","station"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
        }""",{w:REVIEWED_WORDS[w] for w in words})
        row=page.locator('#results [data-w="lacuna"]')
        row.tap(timeout=30000)
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("missing part or gap")
        expect(box.get_by_role("link",name=re.compile("Cambridge Dictionary"))).to_have_attribute("href",REVIEWED_WORDS["lacuna"]["url"])
        original="Susurrus and sibilance\nDolorous threnody\nPetrichor in the lacuna"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for r in data["lines"] for w in r["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_documented_contemporary_slang_offline(browser, site_url, engine, scope):
    from build_index import INFORMAL_WORDS
    words="noob simp stan fam bruh bougie hangry adulting delulu cheugy doomscroll doomscrolling low-key lowkey".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=fan")
        expect(page.locator("#status strong")).to_have_text("fan",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||!q.informal||
               !q.variants.some(p=>p.join(" ")===entry.phones)||
               !entry.pos.every(p=>W.info.get(word).pos.includes(p))||!r.suggestions.includes(word))
              throw Error("Unverified "+word);
          }
          for(const [a,b] of [["noob","tube"],["fam","jam"],["stan","fan"],["simp","limp"],["hangry","angry"],["lowkey","low-key"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
        }""",{w:INFORMAL_WORDS[w] for w in words})
        page.tap("#filters summary")
        page.fill("#maxl","4")
        page.fill("#q","fan")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("fan",timeout=30000)
        row=page.locator('#results [data-w="stan"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Internet slang")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("devoted fan")
        expect(box.get_by_role("link",name=re.compile("Cambridge Dictionary"))).to_have_attribute("href",INFORMAL_WORDS["stan"]["url"])
        original="Hangry, bruh, lowkey\nFam, I stan that\nDoomscrolling and adulting"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_documented_street_and_hiphop_vocabulary_offline(browser, site_url, engine, scope):
    from build_index import DOCUMENTED_WORDS
    words="homie homey homeboy dawg shawty shorty bling swag banger diss gangsta opp opps street-smart beatbox emcee".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=sing")
        expect(page.locator("#status strong")).to_have_text("sing",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               !q.variants.some(p=>p.join(" ")===entry.phones)||
               !entry.pos.every(p=>W.info.get(word).pos.includes(p))||!r.suggestions.includes(word))
              throw Error("Unverified "+word);
          }
          for(const [a,b] of [["homie","homey"],["bling","sing"],["swag","bag"],["opp","top"],["opps","tops"],["diss","kiss"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
        }""",{w:DOCUMENTED_WORDS[w] for w in words})
        page.tap("#filters summary")
        page.fill("#maxl","5")
        page.fill("#q","sing")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("sing",timeout=30000)
        row=page.locator('#results [data-w="bling"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Informal hip-hop vocabulary")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("Flashy jewelry")
        expect(box.get_by_role("link",name=re.compile("Cambridge Dictionary"))).to_have_attribute("href",DOCUMENTED_WORDS["bling"]["url"])
        original="Homie, dawg, shawty\nBling and swag\nAn emcee facing opps"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_regional_expressions_offline(browser, site_url, engine, scope):
    from build_index import DOCUMENTED_WORDS
    words="y'all yinz yous youse chuffed knackered gobsmacked bairn craic eejit arvo bogan dinkum nowt owt summat toonie".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=crack")
        expect(page.locator("#status strong")).to_have_text("crack",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               !q.variants.some(p=>p.join(" ")===entry.phones)||
               !entry.pos.every(p=>W.info.get(word).pos.includes(p))||!r.suggestions.includes(word)||
               (entry.override_pos&&W.info.get(word).pos.length))
              throw Error("Unverified regional expression "+word);
          }
          for(const [a,b] of [["yinz","pins"],["yous","youse"],["chuffed","stuffed"],["craic","crack"],["nowt","owt"],["toonie","loony"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
        }""",{w:DOCUMENTED_WORDS[w] for w in words})
        page.tap("#filters summary")
        page.fill("#maxl","5")
        page.fill("#q","crack")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("crack",timeout=30000)
        row=page.locator('#results [data-w="craic"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Irish English")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("sociable conversation")
        expect(box.get_by_role("link",name=re.compile("Cambridge Dictionary"))).to_have_attribute("href",DOCUMENTED_WORDS["craic"]["url"])
        original="Y’all, yinz, youse\nNowt and summat\nCraic and a toonie"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_historical_vocabulary_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    words="manorial suzerainty villein corvée corvee prohibitionist sachem caravel legionary privateer yeoman knight-errant suffragette".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=villain")
        expect(page.locator("#status strong")).to_have_text("villain",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               !q.variants.some(p=>p.join(" ")===entry.phones)||
               !entry.pos.every(p=>W.info.get(word).pos.includes(p))||!r.suggestions.includes(word))
              throw Error("Unverified historical vocabulary "+word);
          }
          for(const [a,b] of [["villein","villain"],["corvee","corvée"],["privateer","fear"],["suffragette","regret"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
        }""",{w:REVIEWED_WORDS[w] for w in words})
        page.tap("#filters summary")
        page.fill("#maxl","7")
        page.fill("#q","villain")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("villain",timeout=30000)
        row=page.locator('#results [data-w="villein"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Historical · medieval Europe")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("restricted personal freedom")
        expect(box.get_by_role("link",name=re.compile("Dictionary.com"))).to_have_attribute("href",REVIEWED_WORDS["villein"]["url"])
        page.fill("#q","corvée")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("corvée",timeout=30000)
        found=page.evaluate("""async()=>{
          const response=await fetch("api/rhymes?word=corv%C3%A9e&verified_words=1&limit=5000");
          if(!response.ok)throw Error("Accented API lookup rejected");
          const result=await response.json();
          for(const raw of ["corv×e","語","corvée".repeat(10)]){
            const bad=await fetch("api/rhymes?word="+encodeURIComponent(raw));
            if(bad.status!==400)throw Error("Invalid query accepted: "+raw);
          }
          return result;
        }""")
        assert "corvee" in {r["word"] for r in found["perfect"]}
        original="A villein in corvée\nA wandering knight‑errant\nThe privateer and yeoman"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        assert data["lines"][0]["words"][-1]["norm"]=="corvée"
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_archaic_vocabulary_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    words="forsooth alack prithee sooth mayhap gadzooks fie methinks dost doth hath wast verily victuals forfend".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=truth")
        expect(page.locator("#status strong")).to_have_text("truth",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               !q.variants.some(p=>p.join(" ")===entry.phones)||
               !entry.pos.every(p=>W.info.get(word).pos.includes(p))||!r.suggestions.includes(word)||
               (entry.override_pos&&W.info.get(word).pos.length))
              throw Error("Unverified archaic vocabulary "+word);
          }
          for(const [a,b] of [["forsooth","truth"],["sooth","truth"],["alack","back"],["gadzooks","dukes"],["fie","fly"],["forfend","end"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
        }""",{w:REVIEWED_WORDS[w] for w in words})
        page.tap("#filters summary")
        page.fill("#maxl","8")
        page.fill("#q","truth")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("truth",timeout=30000)
        row=page.locator('#results [data-w="forsooth"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Archaic · literary")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("Indeed or truly")
        expect(box.get_by_role("link",name=re.compile("Cambridge Dictionary"))).to_have_attribute("href",REVIEWED_WORDS["forsooth"]["url"])
        original="Prithee, forsooth, methinks\nHe doth forfend\nAlack, no victuals"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_scientific_vocabulary_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    words="enthalpy chiral magnetosphere heliosphere bioluminescence perihelion perigee chromosphere lepton boson graviton tachyon chemiluminescence nucleosynthesis phototropism abiogenesis synthesis genesis".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=viral")
        expect(page.locator("#status strong")).to_have_text("viral",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            const readings=[entry.phones,...(entry.alternate_phones||[])];
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               q.variants.map(p=>p.join(" ")).join("|")!==readings.join("|")||
               !entry.pos.every(p=>W.info.get(word).pos.includes(p))||!r.suggestions.includes(word))
              throw Error("Unverified scientific vocabulary "+word);
          }
          for(const [a,b] of [["chiral","viral"],["bioluminescence","chemiluminescence"],["nucleosynthesis","synthesis"],["abiogenesis","genesis"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
        }""",{w:REVIEWED_WORDS[w] for w in words})
        row=page.locator('#results [data-w="chiral"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Chemistry · geometry")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("mirror image")
        expect(box.get_by_role("link",name=re.compile("Collins English Dictionary"))).to_have_attribute("href",REVIEWED_WORDS["chiral"]["url"])
        original="Chiral bioluminescence\nEntropy and enthalpy\nAbiogenesis and nucleosynthesis"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_medical_vocabulary_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    words="anhedonia dysphoria dysarthria anoxia cyanosis paresthesia neuralgia myalgia leukocytosis catatonia akathisia analgesia anosmia dysgeusia hematoma ecchymosis petechiae".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=coma")
        expect(page.locator("#status strong")).to_have_text("coma",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            const readings=[entry.phones,...(entry.alternate_phones||[])];
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               q.variants.map(p=>p.join(" ")).join("|")!==readings.join("|")||
               !entry.pos.every(p=>W.info.get(word).pos.includes(p))||!r.suggestions.includes(word))
              throw Error("Unverified medical vocabulary "+word);
          }
          for(const [a,b] of [["anhedonia","catatonia"],["cyanosis","ecchymosis"],["ecchymosis","leukocytosis"],["neuralgia","myalgia"],["hematoma","coma"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
        }""",{w:REVIEWED_WORDS[w] for w in words})
        page.tap("#filters summary")
        page.fill("#maxl","8")
        page.fill("#q","coma")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("coma",timeout=30000)
        row=page.locator('#results [data-w="hematoma"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Medicine")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("collection of blood")
        expect(box.get_by_role("link",name=re.compile("Cambridge Dictionary"))).to_have_attribute("href",REVIEWED_WORDS["hematoma"]["url"])
        original="Anhedonia and dysphoria\nMyalgia and neuralgia\nAnoxia, cyanosis, petechiae"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_technical_vocabulary_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    words="vocoder soundstage multitrack subwoofer preamp pre-amp preamplifier checksum metadata codec lossy lossless cryptography quantization virtualization resample resampling".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=preamp")
        expect(page.locator("#status strong")).to_have_text("preamp",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               !q.variants.some(p=>p.join(" ")===entry.phones)||
               !entry.pos.every(p=>W.info.get(word).pos.includes(p))||!r.suggestions.includes(word))
              throw Error("Unverified technical vocabulary "+word);
          }
          for(const [a,b] of [["preamp","pre-amp"],["resample","sample"],["cryptography","photography"],["quantization","virtualization"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
        }""",{w:REVIEWED_WORDS[w] for w in words})
        row=page.locator('#results [data-w="pre-amp"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Audio electronics")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("Alternative spelling of preamp")
        expect(box.get_by_role("link",name=re.compile("Collins English Dictionary"))).to_have_attribute("href",REVIEWED_WORDS["pre-amp"]["url"])
        original="Vocoder and pre‑amp\nLossless codec and metadata\nSoundstage and resampling"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_accented_latin_suffix_index_parity(browser, site_url, engine, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=corvée")
        expect(page.locator("#status strong")).to_have_text("corvée",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        accented={k:v for k,v in engine.suffix.items() if not k.isascii()}
        assert accented["ée"]=="corvée"
        page.evaluate("""async ({accented,ascii})=>{
          const {W,verifiedResultWord}=soundData();
          for(const [key,word] of Object.entries({...accented,...ascii})){
            if(W.suffix.get(key)!==word||W.suffix.get(key)!==word)
              throw Error("Suffix mismatch "+key);
          }
          for(const key of ["9x","×e","語a","a","corvéeextra"]){
            if(W.suffix.get(key)!==undefined)throw Error("Invalid suffix "+key);
          }
          const unknown=await SoundSearch.run("zzqxée",{kind:"Words",range:100});
          if(!(unknown.estimated||unknown.missing.includes("zzqxée"))||unknown.rows.some(r=>r.strength===100))throw Error("Invented accented word admitted");
        }""",{"accented":accented,"ascii":{k:engine.suffix[k] for k in ["ee","ve","ation","ay","th"]}})

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_proper_names_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    names="Shakespeare Beethoven Mozart Galileo Socrates Aristotle Plato Picasso Michelangelo Rembrandt Tchaikovsky Vivaldi Euripides Aeschylus Herodotus Sophocles Aristophanes".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=nato")
        expect(page.locator("#status strong")).to_have_text("nato",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(entry.display,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(entry.display))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               !q.variants.some(p=>p.join(" ")===entry.phones)||
               W.lex.reviewedWords.get(word).display!==entry.display||
               !r.suggestions.includes(word))throw Error("Unverified name "+word);
          }
          if(verifiedResultWord("o'brien"))throw Error("Unreviewed proper name admitted");
          const q=await SoundSearch.run("nato",{kind:"Words",range:0});
          if(!q.rows.some(r=>r.word==="plato"&&r.strength===100))throw Error("Plato missing "+JSON.stringify({variants:q.variants,rows:q.rows.slice(0,12).map(r=>[r.word,r.strength]),p:W.info.get("plato")}));
        }""",{n.lower():REVIEWED_WORDS[n.lower()] for n in names})
        row=page.locator('#results [data-w="plato"]')
        expect(row).to_contain_text("Plato")
        row.tap(timeout=30000)
        expect(row).to_contain_text("Proper name")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("Ancient Greek philosopher")
        expect(box.get_by_role("link",name=re.compile("Cambridge Dictionary"))).to_have_attribute("href",REVIEWED_WORDS["plato"]["url"])
        page.locator("#q").fill("aristophan")
        option=page.locator('[role="option"][data-w="aristophanes"]')
        expect(option).to_have_text("Aristophanes",timeout=30000)
        option.tap()
        expect(page.locator("#q")).to_have_value("Aristophanes")
        expect(page.locator("#status strong")).to_have_text("Aristophanes",timeout=30000)
        original="Galileo and Plato\nShakespeare read Euripides\nRembrandt and Vivaldi"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_geographical_names_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    names="Oregon Willamette Yosemite Nevada Tucson Boise Spokane Seattle Albuquerque Arkansas Connecticut Massachusetts Tennessee Edinburgh Leicester Worcester Quebec".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=battle")
        expect(page.locator("#status strong")).to_have_text("battle",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(entry.display,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(entry.display))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               q.variants[0].join(" ")!==entry.phones||
               W.lex.reviewedWords.get(word).register!=="Geographical name"||
               !r.suggestions.includes(word))throw Error("Unverified place "+word);
          }
          const willamette=await SoundSearch.run("Willamette",{kind:"Words",range:0});
          if(willamette.rows.some(r=>r.word==="get"&&r.strength===100))throw Error("Wrong local stress retained");
          for(const [pron,yes,no] of [["0","can","main"],["1","main","can"]]){
            const q=await SoundSearch.run("Spokane",{kind:"Words",range:0,pron});
            if(!q.rows.some(r=>r.word===yes&&r.strength===100)||q.rows.some(r=>r.word===no&&r.strength===100))
              throw Error("Spokane variant not isolated "+pron);
          }
          for(const [a,b] of [["battle","seattle"],["check","quebec"],["see","tennessee"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
        }""",{n.lower():REVIEWED_WORDS[n.lower()] for n in names})
        row=page.locator('#results [data-w="seattle"]')
        expect(row).to_contain_text("Seattle")
        row.tap(timeout=30000)
        expect(row).to_contain_text("Geographical name")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("Puget Sound")
        expect(box.get_by_role("link",name=re.compile("Cambridge Dictionary"))).to_have_attribute("href",REVIEWED_WORDS["seattle"]["url"])
        page.locator("#q").fill("nevad")
        option=page.locator('[role="option"][data-w="nevada"]')
        expect(option).to_have_text("Nevada",timeout=30000)
        option.tap()
        expect(page.locator("#q")).to_have_value("Nevada")
        expect(page.locator("#status strong")).to_have_text("Nevada",timeout=30000)
        expect(page.locator("#pron option").filter(has_text="local short A")).to_have_count(1)
        expect(page.locator("#pron option").filter(has_text="documented nonlocal vowel")).to_have_count(1)
        original="Oregon and Nevada\nWillamette and Boise\nQuebec and Edinburgh"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_american_english_sound_inventory_offline(browser, site_url, engine, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=light")
        expect(page.locator("#status strong")).to_have_text("light",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async expected=>{
          const {W,verifiedResultWord,strip}=soundData();
          let verified=0,alternate=0;
          const phones=new Set();
          for(const w of W.words)if(verifiedResultWord(w)){
            verified++;
            const info=W.info.get(w);
            if(!["dict","derived"].includes(info.conf))throw Error("Estimated result admitted "+w);
            if(info.prons.length>1)alternate++;
            for(const p of info.prons)for(const token of p)phones.add(strip(token));
          }
          if(verified!==expected.verified||alternate!==expected.alternate||
             [...phones].sort().join(" ")!==expected.phones)throw Error("US inventory parity");
          async function exact(query,target,accent=""){
            const q=await SoundSearch.run(query,{kind:"Words",range:0,accent});
            return q.rows.find(r=>r.word===target&&r.strength===100);
          }
          for(const [a,b] of [["rock","lock"],["cat","hat"],["luck","truck"],["thought","bought"],
             ["out","doubt"],["light","night"],["red","bed"],["bird","word"],["day","way"],
             ["sit","fit"],["see","tree"],["go","show"],["toy","boy"],["book","look"],["blue","true"]]){
            if(!await exact(a,b)||!await exact(b,a))throw Error("US exact vowel "+a+" / "+b);
          }
          if(!await exact("cot","caught")||!await exact("thought","caught"))throw Error("Documented caught variants lost");
          for(const [accent,a,b,c,d] of [
            ["Merged","cot","thought","cat","cot"],
            ["PinPen","pin","pen","pet","pit"],
            ["Flap","writer","rider","write","ride"]]){
            for(const [x,y] of [[a,b],[b,a]]){
              if(await exact(x,y))throw Error("Unrequested merger "+x+" / "+y);
              const r=await exact(x,y,accent);
              if(!r||!r.regional)throw Error("Missing opt-in regional label "+accent+" "+x+" / "+y);
            }
            if(await exact(c,d,accent))throw Error("Adjustment overgeneralized "+accent+" "+c+" / "+d);
          }
          if(await exact("luck","look"))throw Error("US default adopted UK North adjustment");
        }""",{"verified":sum(engine.verified_result_word(w) for w in engine.words),
                "alternate":sum(engine.verified_result_word(w) and len(engine.info[w]["prons"])>1 for w in engine.words),
                "phones":"AA AE AH AO AW AY B CH D DH EH ER EY F G HH IH IY JH K L M N NG OW OY P R S SH T TH UH UW V W Y Z ZH"})

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_british_english_readings_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    terms="courgette aluminium sarnie nappy brolly telly lorry bollocks scone schedule advertisement lieutenant garage laboratory privacy zebra mobile aubergine".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=con")
        expect(page.locator("#status strong")).to_have_text("con",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               !q.variants.some(p=>p.join(" ")===entry.phones)||
               !r.suggestions.includes(word))throw Error("Unverified British reading "+word);
          }
          for(const [word,a,b] of [["scone","con","cone"]]){
            const readings=W.info.get(word).prons.map(p=>p.join(" "));
            for(const [reading,yes,no] of [["S K AA1 N",a,b],["S K OW1 N",b,a]]){
              const q=await SoundSearch.run(word,{kind:"Words",range:0,pron:String(readings.indexOf(reading))});
              if(!q.rows.some(r=>r.word===yes&&r.strength===100)||q.rows.some(r=>r.word===no&&r.strength===100))
                throw Error("British reading selection "+reading);
            }
          }
          const native=await SoundSearch.run("lieutenant",{kind:"Words",range:0});
          if(!native.variants.some(p=>p.join(" ")==="L EH0 F T EH1 N AH0 N T"))throw Error("British lieutenant missing");
          const ali=await SoundSearch.run("aluminium",{kind:"Words",range:0});
          if(ali.variants.some(p=>p.join(" ")==="AH0 L UW1 M IH0 N AH0 M"))throw Error("Aluminum reading conflated");
          const bath=await SoundSearch.run("luck",{kind:"Words",range:0,accent:"North"});
          if(!bath.rows.some(r=>r.word==="look"&&r.regional&&r.strength===100))throw Error("North adjustment lost");
          const rhotic=await SoundSearch.run("car",{kind:"Words",range:0,accent:"Nonrhotic"});
          if(!rhotic.rows.some(r=>r.word==="la"&&r.regional&&r.strength===100))throw Error("Nonrhotic adjustment lost");
        }""",{w:REVIEWED_WORDS[w] for w in terms})
        row=page.locator('#results [data-w="scone"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("UK/US pronunciation variants")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("Both short and long vowel readings")
        expect(box.get_by_role("link",name=re.compile("Cambridge Dictionary"))).to_have_attribute("href",REVIEWED_WORDS["scone"]["url"])
        page.locator("#q").fill("scone")
        page.locator("#q").press("Enter")
        expect(page.locator("#status strong")).to_have_text("scone",timeout=30000)
        expect(page.locator("#pron option").filter(has_text="Documented UK reading")).to_have_count(1)
        expect(page.locator("#pron option").filter(has_text="Documented UK alternate; US reading")).to_have_count(1)
        original="Courgette and aubergine\nAluminium and sarnie\nLieutenant with a scone"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_scottish_english_readings_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    terms="scunner outwith blether glaikit gallus crabbit numpty braw guddle clarty ceilidh sporran stramash laddie haar nae".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=runner")
        expect(page.locator("#status strong")).to_have_text("runner",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               !q.variants.some(p=>p.join(" ")===entry.phones)||
               !r.suggestions.includes(word))throw Error("Unverified Scottish reading "+word);
          }
          for(const [a,b] of [["scunner","runner"],["blether","weather"],["guddle","cuddle"],["stramash","crash"],["laddie","daddy"],["nae","day"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
          if(W.info.get("ceilidh").prons.map(p=>p.join(" ")).join("|")!=="K EY1 L IY0")throw Error("Ceilidh guess retained");
          if(W.info.get("outwith").prons.map(p=>p.join(" ")).join("|")!=="AW2 T W IH1 TH")throw Error("Outwith guess retained");
          const haar=W.info.get("haar").prons.map(p=>p.join(" "));
          for(const [reading,yes,no] of [["HH AA1 R","far","spa"],["HH AA1","spa","far"]]){
            const q=await SoundSearch.run("haar",{kind:"Words",range:0,pron:String(haar.indexOf(reading))});
            if(!q.rows.some(r=>r.word===yes&&r.strength===100)||q.rows.some(r=>r.word===no&&r.strength===100))
              throw Error("Haar variant not isolated "+reading);
          }
        }""",{w:REVIEWED_WORDS[w] for w in terms})
        row=page.locator('#results [data-w="scunner"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Scots and Scottish English")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("Strong aversion")
        expect(box.get_by_role("link",name=re.compile("Dictionaries of the Scots Language"))).to_have_attribute("href",REVIEWED_WORDS["scunner"]["url"])
        page.locator("#q").fill("haar")
        page.locator("#q").press("Enter")
        expect(page.locator("#status strong")).to_have_text("haar",timeout=30000)
        expect(page.locator("#pron option").filter(has_text=re.compile(r"^Rhotic reading"))).to_have_count(1)
        expect(page.locator("#pron option").filter(has_text="Nonrhotic reading")).to_have_count(1)
        original="A braw ceilidh\nA wee laddie and a sporran\nNae stramash"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_irish_english_readings_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    terms="banjax banjaxed boreen gombeen sleeveen shebeen culchie omadhaun gossoon gobshite gobshites banshee shillelagh eejits poteen poitín musha".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=poteen")
        expect(page.locator("#status strong")).to_have_text("poteen",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               !q.variants.some(p=>p.join(" ")===entry.phones)||
               !r.suggestions.includes(word))throw Error("Unverified Irish reading "+word);
          }
          for(const [a,b] of [["boreen","seen"],["shebeen","green"],["gossoon","moon"],["poteen","poitín"],["shillelagh","ceilidh"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
          for(const w of ["gobshite","gobshites"])if(!SoundSearch.hasProfanity(w))throw Error("Clean filter failed "+w);
          for(const w of ["goblet","gobble","sunshine"])if(SoundSearch.hasProfanity(w))throw Error("False profanity "+w);
          const shil=W.info.get("shillelagh").prons.map(p=>p.join(" "));
          for(const [reading,yes,no] of [["SH IH0 L EY1 L AH0","gala","daily"],["SH IH0 L EY1 L IY0","daily","gala"]]){
            const q=await SoundSearch.run("shillelagh",{kind:"Words",range:0,pron:String(shil.indexOf(reading))});
            if(!q.rows.some(r=>r.word===yes&&r.strength===100)||q.rows.some(r=>r.word===no&&r.strength===100))
              throw Error("Shillelagh variant selection "+reading);
          }
        }""",{w:REVIEWED_WORDS[w] for w in terms})
        page.tap("#filters summary")
        page.fill("#minl","6")
        page.fill("#maxl","6")
        page.locator("#range").fill("0")
        page.locator("#q").fill("poteen")
        page.locator("#q").press("Enter")
        row=page.locator('#results [data-w="poitín"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Irish cultural vocabulary")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("Alternative spelling of poteen")
        expect(box.get_by_role("link",name=re.compile("Collins English Dictionary"))).to_have_attribute("href",REVIEWED_WORDS["poitín"]["url"])
        page.locator("#q").fill("gobshit")
        option=page.locator('[role="option"][data-w="gobshite"]')
        expect(option).to_be_visible(timeout=30000)
        page.locator("#q").press("Escape")
        page.locator("#clean").check()
        page.locator("#q").fill("gobshi")
        page.wait_for_timeout(500)  # allow the 120 ms autocomplete debounce to resolve offline
        expect(page.locator('[role="option"][data-w="gobshite"]')).to_have_count(0,timeout=30000)
        page.locator("#clean").uncheck()
        original="A boreen after the shebeen\nA shillelagh, a banshee\nPoitín, musha, eejits"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_australian_english_readings_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    terms="ambo servo drongo chook ute esky bludger dunny rort bikkie bickie mozzie larrikin footy firie tradie sook strewth barbie".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=pesky")
        expect(page.locator("#status strong")).to_have_text("pesky",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               !q.variants.some(p=>p.join(" ")===entry.phones)||
               !r.suggestions.includes(word))throw Error("Unverified Australian reading "+word);
          }
          for(const [a,b] of [["chook","look"],["dunny","funny"],["bikkie","bickie"],["tradie","lady"],["sook","book"],["strewth","truth"],["esky","pesky"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
          const readings=W.info.get("rort").prons.map(p=>p.join(" "));
          for(const [reading,yes,no] of [["R AO1 T","thought","court"],["R AO1 R T","court","thought"]]){
            const q=await SoundSearch.run("rort",{kind:"Words",range:0,pron:String(readings.indexOf(reading))});
            if(!q.rows.some(r=>r.word===yes&&r.strength===100)||q.rows.some(r=>r.word===no&&r.strength===100))throw Error("Rort variant "+reading);
          }
          if(W.info.get("footy").prons.map(p=>p.join(" ")).join("|")!=="F UH1 T IY0")throw Error("Footy guess retained");
        }""",{w:REVIEWED_WORDS[w] for w in terms})
        row=page.locator('#results [data-w="esky"]')
        expect(row).to_contain_text("Esky")
        row.tap(timeout=30000)
        expect(row).to_contain_text("Australian English trademark")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("insulated cooler")
        expect(box.get_by_role("link",name=re.compile("Cambridge Dictionary"))).to_have_attribute("href",REVIEWED_WORDS["esky"]["url"])
        page.locator("#q").fill("rort")
        page.locator("#q").press("Enter")
        expect(page.locator("#status strong")).to_have_text("rort",timeout=30000)
        expect(page.locator("#pron option").filter(has_text="Documented nonrhotic reading")).to_have_count(1)
        expect(page.locator("#pron option").filter(has_text="Documented US rhotic reading")).to_have_count(1)
        original="A tradie and a chook\nBikkie, Esky and a mozzie\nFooty and a ute"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_canadian_english_readings_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    terms="loonie toque tuque poutine parkade garburator eavestrough depanneur dépanneur serviette chesterfield washroom canuck hoser snowbird skookum mukluk toboggan".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=toonie")
        expect(page.locator("#status strong")).to_have_text("toonie",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               !q.variants.some(p=>p.join(" ")===entry.phones)||!r.suggestions.includes(word))
              throw Error("Unverified Canadian reading "+word);
          }
          for(const [a,b] of [["loonie","toonie"],["toque","tuque"],["poutine","routine"],["parkade","arcade"],["depanneur","dépanneur"],["serviette","get"],["hoser","poser"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
          const readings=W.info.get("toque").prons.map(p=>p.join(" "));
          for(const [reading,yes,no] of [["T UW1 K","tuque","joke"],["T OW1 K","joke","tuque"]]){
            const q=await SoundSearch.run("toque",{kind:"Words",range:0,pron:String(readings.indexOf(reading))});
            if(!q.rows.some(r=>r.word===yes&&r.strength===100)||q.rows.some(r=>r.word===no&&r.strength===100))throw Error("Toque variant "+reading);
          }
          if(W.info.get("poutine").prons.map(p=>p.join(" ")).join("|")!=="P UW0 T IY1 N")throw Error("Poutine guess retained");
        }""",{w:REVIEWED_WORDS[w] for w in terms})
        row=page.locator('#results [data-w="loonie"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Canadian English informal")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("Canadian one-dollar coin")
        expect(box.get_by_role("link",name=re.compile("Cambridge Dictionary"))).to_have_attribute("href",REVIEWED_WORDS["loonie"]["url"])
        page.locator("#q").fill("toque")
        page.locator("#q").press("Enter")
        expect(page.locator("#status strong")).to_have_text("toque",timeout=30000)
        expect(page.locator("#pron option").filter(has_text="Canadian winter hat")).to_have_count(1)
        expect(page.locator("#pron option").filter(has_text="Chef's hat reading")).to_have_count(1)
        original="Poutine at a dépanneur\nA loonie and a toonie\nA toque and a mukluk"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_new_zealand_english_readings_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    terms="jandal jandals scroggin pavlova haka kai mana hangi marae kauri tui puku moa kumara waka rimu pukeko kea weta".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=sandal")
        expect(page.locator("#status strong")).to_have_text("sandal",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               !q.variants.some(p=>p.join(" ")===entry.phones)||!r.suggestions.includes(word))
              throw Error("Unverified New Zealand reading "+word);
          }
          for(const [a,b] of [["jandal","sandal"],["jandals","sandals"],["pavlova","nova"],["haka","waka"],["kai","high"],["marae","try"],["moa","boa"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
          if(W.info.get("hangi").prons.map(p=>p.join(" ")).join("|")!=="HH AH1 NG IY0")throw Error("Hangi guess retained");
          if(W.info.get("marae").prons.map(p=>p.join(" ")).join("|")!=="M AH0 R AY1")throw Error("Marae guess retained");
          const kea=await SoundSearch.run("kea",{kind:"Words",range:0});
          if(kea.rows.some(r=>r.word==="key"&&r.strength===100))throw Error("Kea falsely rhymes with key");
        }""",{w:REVIEWED_WORDS[w] for w in terms})
        row=page.locator('#results [data-w="jandal"]')
        expect(row).to_contain_text("Jandal")
        row.tap(timeout=30000)
        expect(row).to_contain_text("New Zealand English trademark")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("flip-flop sandal")
        expect(box.get_by_role("link",name=re.compile("Collins English Dictionary"))).to_have_attribute("href",REVIEWED_WORDS["jandal"]["url"])
        page.locator("#q").fill("kea")
        page.locator("#q").press("Enter")
        expect(page.locator("#status strong")).to_have_text("kea",timeout=30000)
        expect(page.locator("#pron option").filter(has_text="Documented English reading")).to_have_count(1)
        expect(page.locator("#pron option").filter(has_text="Collins English alternate")).to_have_count(1)
        original="A haka at the marae\nKai and kumara\nJandals and a kea"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_yorkshire_english_readings_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    terms="mardy ginnel snicket laik nesh maungy nither nithered fettle claggy beck garth mash midden brass thwaite".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=kettle")
        expect(page.locator("#status strong")).to_have_text("kettle",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               !q.variants.some(p=>p.join(" ")===entry.phones)||!r.suggestions.includes(word))
              throw Error("Unverified Yorkshire reading "+word);
          }
          for(const [a,b] of [["mardy","body"],["snicket","ticket"],["laik","lake"],["nesh","fresh"],["fettle","kettle"],["claggy","shaggy"],["midden","hidden"],["thwaite","wait"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
          for(const [a,b] of [["put","but"],["foot","cut"],["stood","stud"],["luck","look"]]){
            const neutral=await SoundSearch.run(a,{kind:"Words",range:0});
            if(neutral.rows.some(r=>r.word===b&&r.strength===100))throw Error("Unrequested Northern vowel "+a);
            const adjusted=await SoundSearch.run(a,{kind:"Words",range:0,accent:"North"});
            if(!adjusted.rows.some(r=>r.word===b&&r.strength===100&&r.regional))throw Error("Northern adjustment "+a);
          }
          const control=await SoundSearch.run("cat",{kind:"Words",range:0,accent:"North"});
          if(control.rows.some(r=>r.word==="cut"&&r.strength===100))throw Error("Northern rule overgeneralized");
          const mardy=W.info.get("mardy").prons.map(p=>p.join(" "));
          for(const [reading,yes,no] of [["M AA1 D IY0","body","hardy"],["M AA1 R D IY0","hardy","body"]]){
            const q=await SoundSearch.run("mardy",{kind:"Words",range:0,pron:String(mardy.indexOf(reading))});
            if(!q.rows.some(r=>r.word===yes&&r.strength===100)||q.rows.some(r=>r.word===no&&r.strength===100))throw Error("Mardy variant "+reading);
          }
        }""",{w:REVIEWED_WORDS[w] for w in terms})
        row=page.locator('#results [data-w="fettle"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Yorkshire and Northern English usage")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("state of health")
        expect(box.get_by_role("link",name=re.compile("Yorkshire Historical Dictionary"))).to_have_attribute("href",REVIEWED_WORDS["fettle"]["url"])
        page.locator("#q").fill("ginnel")
        page.locator("#q").press("Enter")
        expect(page.locator("#status strong")).to_have_text("ginnel",timeout=30000)
        expect(page.locator("#pron option").filter(has_text="Hard G variant")).to_have_count(1)
        expect(page.locator("#pron option").filter(has_text="Soft G variant")).to_have_count(1)
        original="Nowt but brass\nA mardy lad in a ginnel\nNithered and nesh"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_other_english_readings_offline(browser, site_url, engine, scope):
    from build_index import REVIEWED_WORDS
    terms="prepone lakh crore tiffin dhaba braai bakkie biltong lekker boerewors kiasu shiok duppy lime liming".split()
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=puppy")
        expect(page.locator("#status strong")).to_have_text("puppy",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async entries=>{
          const {W,verifiedResultWord}=soundData();
          for(const [word,entry] of Object.entries(entries)){
            const q=await SoundSearch.run(word,{kind:"Words",range:0});
            const r=await(await fetch("api/suggest?verified_words=1&limit=100&q="+encodeURIComponent(word))).json();
            if(!verifiedResultWord(word)||q.estimated||q.missing.length||
               !q.variants.some(p=>p.join(" ")===entry.phones)||!r.suggestions.includes(word))
              throw Error("Unverified regional reading "+word);
          }
          for(const [a,b] of [["prepone","alone"],["lakh","lock"],["lakh","back"],["crore","more"],["braai","try"],["bakkie","lucky"],["duppy","puppy"],["lime","time"],["liming","timing"]]){
            const q=await SoundSearch.run(a,{kind:"Words",range:0});
            if(!q.rows.some(r=>r.word===b&&r.strength===100))throw Error(a+" / "+b);
          }
          const readings=W.info.get("lakh").prons.map(p=>p.join(" "));
          for(const [reading,yes,no] of [["L AA1 K","lock","back"],["L AE1 K","back","lock"]]){
            const q=await SoundSearch.run("lakh",{kind:"Words",range:0,pron:String(readings.indexOf(reading))});
            if(!q.rows.some(r=>r.word===yes&&r.strength===100)||q.rows.some(r=>r.word===no&&r.strength===100))throw Error("Lakh variant "+reading);
          }
          if(W.info.get("braai").prons.map(p=>p.join(" ")).join("|")!=="B R AY1")throw Error("Braai guess retained");
        }""",{w:REVIEWED_WORDS[w] for w in terms})
        row=page.locator('#results [data-w="duppy"]')
        row.tap(timeout=30000)
        expect(row).to_contain_text("Caribbean English")
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("ghost or spirit")
        expect(box.get_by_role("link",name=re.compile("Collins English Dictionary"))).to_have_attribute("href",REVIEWED_WORDS["duppy"]["url"])
        page.locator("#q").fill("lakh")
        page.locator("#q").press("Enter")
        expect(page.locator("#status strong")).to_have_text("lakh",timeout=30000)
        expect(page.locator("#pron option").filter(has_text="Documented long A reading")).to_have_count(1)
        expect(page.locator("#pron option").filter(has_text="Documented short A reading")).to_have_count(1)
        original="A lakh at the dhaba\nTiffin and a braai\nDuppy and a kiasu"
        page.tap("#t-pad")
        page.fill("#pad",original)
        data=page.evaluate("""async text=>(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()""",original)
        assert "\n".join(r["text"] for r in data["lines"])==original
        assert all(w["known"] for row in data["lines"] for w in row["words"])
        expect(page.locator("#pad")).to_have_value(original)

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_association_relevance_filters_stale_sounds_and_grammar(browser, site_url, engine, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=people")
        expect(page.locator("#status strong")).to_have_text("people",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        # Association shards are downloaded on demand, not part of the initial shell.
        # Load the requested shards once, then verify the same searches offline.
        page.evaluate("""async ()=>{for(const q of ["people","read","love","heart","death","world","go","snow","company","mark","john","fields"]){if(!await soundData().assocEnsure(q))throw Error("Initial association download "+q)}}""")
        context.set_offline(True)
        examples={
            "people":(["id"],["equal"]),
            "read":(["id","however","therefore"],["lead"]),
            "love":(["thus"],["above"]),
            "heart":(["cannot"],["apart"]),
            "death":(["nevertheless","nonetheless","hence","however","therefore"],["breath"]),
            "world":(["furthermore"],["word"]),
            "go":(["moreover"],["show"]),
            "snow":([],["glow","cold"]),
        }
        for query,(excluded,positive) in examples.items():
            result=page.evaluate("""async query=>{
              const {assocEnsure,relatedCore,relatedSet,tail,W,strip,isV}=soundData();
              if(!await assocEnsure(query))throw Error("Offline association index missing "+query);
              const data=relatedCore(query,1e9,null,0);
              const anchors=p=>p.map(ph=>tail(ph).find(isV)).filter(Boolean).map(strip);
              const target=new Set(anchors(W.info.get(query).prons));
              const bad=data.related.filter(r=>r.tier==="assonant"&&!anchors(W.info.get(r.word).prons).some(v=>target.has(v)));
              const themed=relatedSet(query);
              const expected=new Set([...data.associations,...data.related.map(r=>r.word)]);
              if(bad.length||themed.size!==expected.size||[...themed].some(w=>!expected.has(w)))throw Error("Unverified topical match "+query);
              return data.related.map(r=>[r.word,r.tier]);
            }""",query)
            expected=engine.related(query,limit=100000,phrases=0)
            assert result==[[r["word"],r["tier"]] for r in expected["related"]],query
            words={w for w,_ in result}
            assert not set(excluded)&words and set(positive)<=words,query
        page.evaluate("""async ()=>{
          const {assocEnsure,relatedSet,relatedCore}=soundData();
          for(const [q,blocked] of [["company","ceo"],["mark","mike"],["john","joe"]]){
            if(!await assocEnsure(q)||relatedSet(q).has(blocked))throw Error("Raw association bypass "+q);
          }
          const sounds=await SoundSearch.run("bus",{kind:"Words",range:0});
          if(!sounds.rows.some(r=>r.word==="thus"&&r.strength===100))throw Error("Unrelated usage filter removed an ordinary exact rhyme");
          if(!await assocEnsure("fields")||!relatedCore("fields",0,null,0).associations.includes("farmland"))throw Error("Valid semantic association lost");
        }""")

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_possible_rhyme_combinations_offline_and_optional(browser, site_url, engine, scope):
    text="[Verse]\nseed\nread\nred\nbed\nneed\nzzqxnight\n\ncat\ncap\nmat\n\nnight\nnight"
    expected=engine.analyze(text,combinations=True)["rhyme_combinations"]
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=night")
        expect(page.locator("#status strong")).to_have_text("night",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        data=page.evaluate("""async text=>{
            const analyze=async body=>(await(await fetch("api/analyze",{method:"POST",body:JSON.stringify(body)})).json());
            return {ordinary:await analyze({text}), opt:await analyze({text,combinations:true}),
              get:await(await fetch("api/analyze?"+new URLSearchParams({text,combinations:"1"}))).json(),
              chosen:await analyze({text:"seed\\nread\\nred\\nneed",combinations:true,readings:{1:{0:{norm:"read",phones:"R EH1 D"}}}}),
              reduced:await analyze({text:"to\\nwho\\nduh\\n\\na\\nsay",combinations:true}),
              long:await analyze({text:Array.from({length:405},(_,i)=>i%2?"night":"light").join("\\n"),combinations:true})}
        }""",text)
        assert "rhyme_combinations" not in data["ordinary"]
        assert data["opt"]["rhyme_combinations"]==data["get"]["rhyme_combinations"]==expected
        assert data["opt"]["scheme"]==engine.analyze(text)["scheme"]
        assert "\n".join(l["text"] for l in data["opt"]["lines"])==text
        groups=data["chosen"]["rhyme_combinations"]
        assert [g["lines"] for g in groups]==[
            [{"line":1,"word":"seed"},{"line":4,"word":"need"}],
            [{"line":2,"word":"read"},{"line":3,"word":"red"}]]
        assert len(data["long"]["rhyme_combinations"])==1
        assert len(data["long"]["rhyme_combinations"][0]["lines"])==405
        assert data["reduced"]["rhyme_combinations"]==engine.analyze("to\nwho\nduh\n\na\nsay",combinations=True)["rhyme_combinations"]
        page.tap("#t-pad")
        expect(page.locator("#combinationBox")).not_to_have_attribute("open","")
        page.fill("#pad",text)
        expect(page.locator("#scheme")).to_contain_text(engine.analyze(text)["scheme"],timeout=30000)
        page.tap("#combinationBox summary")
        expect(page.locator("#combinationStatus")).to_have_text("4 possible sound groups",timeout=30000)
        expect(page.locator("#combinationList li")).to_have_count(4)
        expect(page.locator("#combinationList li").nth(0)).to_contain_text("Line 3: read")
        expect(page.locator("#combinationList")).not_to_contain_text("zzqxnight")
        expect(page.locator("#pad")).to_have_value(text)
        many="\n\n".join(["cat\ncap\nmat"]*15)
        page.fill("#pad",many)
        expect(page.locator("#combinationStatus")).to_have_text("30 possible sound groups",timeout=30000)
        expect(page.locator("#combinationList li")).to_have_count(12)
        page.tap("#combinationMore")
        expect(page.locator("#combinationList li")).to_have_count(24)
        page.tap("#combinationMore")
        expect(page.locator("#combinationList li")).to_have_count(30)
        expect(page.locator("#combinationMore")).to_be_hidden()
        expect(page.locator("#pad")).to_have_value(many)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.fill("#pad","night\n\nlight")
        expect(page.locator("#combinationStatus")).to_have_text("No verified combinations yet.",timeout=30000)
        expect(page.locator("#combinationList li")).to_have_count(0)

@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("width", [320,360,412])
def test_near_rhyme_marker_contrast_and_combination_keyboard_access(browser, site_url, scope, width):
    with browser.new_context(viewport={"width":width,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=night")
        expect(page.locator("#status strong")).to_have_text("night",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        text="cat\ncap\nmat"
        for dark in (False,True):
            page.tap("#t-rhymes")
            if not page.locator("#filters").evaluate("e=>e.open"):
                page.tap("#filters summary")
            page.locator("#night").set_checked(dark)
            page.locator("#large").check()
            page.tap("#filters summary")
            page.locator("#t-pad").focus()
            page.keyboard.press("Enter")
            expect(page.locator("#tab-pad")).to_be_visible()
            page.fill("#pad",text)
            marker=page.locator("#padLines .let.m-near")
            expect(marker).to_have_count(1,timeout=30000)
            expect(marker).to_be_visible()
            check=marker.evaluate("""async old=>{
                // Exercise the real asynchronous analysis redraw. A handle
                // captured before painting can become detached and CSSOM then
                // returns an empty color (P220 hosted failure).
                // The requested analysis can itself be superseded by the
                // tab/hash/details events. Observe the real redraw rather
                // than assuming completion of that one promise implies it.
                await new Promise((resolve,reject)=>{
                  const parent=document.querySelector('#padLines');
                  let timer;
                  const observer=new MutationObserver(done);
                  function finish(error){
                    clearTimeout(timer);observer.disconnect();
                    error ? reject(error) : resolve();
                  }
                  function done(){if(!old.isConnected)finish();}
                  observer.observe(parent,{childList:true,subtree:true});
                  timer=setTimeout(()=>finish(Error('No real analysis redraw after 5 seconds')),5000);
                  // Two overlapping requests intentionally exercise the
                  // stale-request guard without relying on host timing.
                  Promise.all([padAnalyze(),padAnalyze()]).then(done,finish);
                  done();
                });
                const detached=!old.isConnected, oldColor=getComputedStyle(old).color;
                await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
                const matches=document.querySelectorAll('#padLines .let.m-near');
                if(matches.length!==1)throw Error('Expected exactly one rendered near marker');
                const el=matches[0];
                if(!el.isConnected||!el.getClientRects().length)throw Error('Near marker not rendered');
                // CSSOM may serialize colors as rgb(), rgba(), or color(srgb ...).
                const canvas=document.createElement('canvas');canvas.width=canvas.height=1;
                const ctx=canvas.getContext('2d',{willReadFrequently:true});
                const rgba=s=>{
                  if(!CSS.supports('color',s))throw Error('Unsupported computed color: '+s);
                  ctx.clearRect(0,0,1,1);ctx.fillStyle=s;ctx.fillRect(0,0,1,1);
                  return [...ctx.getImageData(0,0,1,1).data];
                };
                const blend=(foreground,background)=>foreground.slice(0,3).map((v,i)=>
                  v*(foreground[3]/255)+background[i]*(1-foreground[3]/255));
                const lum=a=>a.slice(0,3).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
                  .reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
                const style=getComputedStyle(el), layers=[];
                for(let p=el;p;p=p.parentElement)layers.unshift(getComputedStyle(p).backgroundColor);
                const bg=layers.reduce((color,layer)=>blend(rgba(layer),color),[255,255,255]);
                const fg=blend(rgba(style.color),bg);
                return {ratio:(Math.max(lum(fg),lum(bg))+.05)/(Math.min(lum(fg),lum(bg))+.05),
                  border:style.borderTopStyle,text:el.textContent,description:el.title,
                  fg,bg,layers,foreground:style.color,detached,oldColor};
            }""")
            assert check["detached"] and check["oldColor"]=="",check
            assert check["ratio"]>=4.5 and check["border"]=="dashed" and check["text"] and "rhyme" in check["description"],check
            summary=page.locator("#combinationBox summary")
            if page.locator("#combinationBox").evaluate("e=>e.open"):
                summary.focus()
                page.keyboard.press("Enter")
            summary.focus()
            page.keyboard.press("Enter")
            expect(page.locator("#combinationStatus")).to_have_text("2 possible sound groups",timeout=30000)
            expect(summary).to_be_focused()
            expect(page.locator("#pad")).to_have_value(text)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.keyboard.press("Space")
            assert not page.locator("#combinationBox").evaluate("e=>e.open")

@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("width", [320,412])
def test_filter_focus_reveals_controls_under_sticky_form(browser, site_url, scope, width):
    with browser.new_context(viewport={"width":width,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        assert page.locator("#f").evaluate("e=>getComputedStyle(e).position")=="sticky"
        page.tap("#filters summary")
        page.locator("#large").check()
        assert page.locator("#f").evaluate("e=>getComputedStyle(e).position")=="relative"
        for selector in ("#minl","#maxl"):
            # Same scroll position that used to put the controls behind
            # the sticky search, including keyboard focus without native scroll.
            before=page.evaluate("""sel=>{
                const target=document.querySelector(sel);
                target.blur();
                const r=target.getBoundingClientRect();
                scrollTo(0,scrollY+r.top-12);
                const bar=document.querySelector("#f").getBoundingClientRect(),now=target.getBoundingClientRect();
                target.focus({preventScroll:true});
                return {top:now.top,barBottom:bar.bottom};
            }""",selector)
            assert before["top"]>=0 and before["barBottom"]<=before["top"],before
            page.wait_for_function("""sel=>{
                const e=document.querySelector(sel),r=e.getBoundingClientRect();
                if(document.activeElement!==e||r.top<0||r.bottom>innerHeight)return false;
                return [0.2,0.5,0.8].every(f=>document.elementFromPoint(r.x+r.width/2,r.y+r.height*f)===e);
            }""",arg=selector,timeout=5000)
            expect(page.locator(selector)).to_be_focused()
        rare=page.locator("#rare")
        sizes=rare.evaluate("""e=>({input:[e.offsetWidth,e.offsetHeight],label:e.closest("label").offsetHeight})""")
        assert min(sizes["input"])>=24 and sizes["label"]>=48,sizes
        rare.tap()
        expect(rare).to_be_checked()
        rare.tap()
        expect(rare).not_to_be_checked()
        page.tap("#filters summary")
        assert page.locator("#f").evaluate("e=>getComputedStyle(e).position")=="sticky"
        expect(page.locator("#status strong")).to_have_text("forget")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_numeric_search_and_rank_ui_offline(browser, site_url, scope):
    with browser.new_context(viewport={"width": 360, "height": 800}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + scope + "?w=forget")
        expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.fill("#q", "3.14")
        page.press("#q", "Enter")
        expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
        expect(page.locator("#q")).to_have_value("3.14")
        assert page.evaluate("""async () => {
            const summary = x => Object.fromEntries(
                ['end', 'tier', 'syllables', 'syllable_diff', 'multi', 'internal']
                .map(k => [k, x[k]]));
            const rank = async (line, lines) => (await (await fetch('api/rank_lines',
                {method:'POST', body:JSON.stringify({line,lines})})).json());
            const a=await rank("Wait till 8",["I am late","The 8","Wait till 4"]);
            const b=await rank("Wait till eight",["I am late","The eight","Wait till four"]);
            return a.end==="eight" && a.syllables===3 &&
                JSON.stringify(a.lines.map(summary).sort((x,y)=>x.end.localeCompare(y.end))) ===
                JSON.stringify(b.lines.map(summary).sort((x,y)=>x.end.localeCompare(y.end)));
        }""")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_collection_recovery_preserves_other_tabs_after_failed_write(browser, site_url, scope):
    key = "phone-song-collections" if scope else "song-collections"
    with browser.new_context(viewport={"width":360,"height":800}, has_touch=True) as ctx:
        a,b=ctx.new_page(),ctx.new_page()
        for p in (a,b):
            p.goto(site_url+scope+"?w=forget")
            expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
            p.wait_for_function("!!navigator.serviceWorker.controller")
            p.locator("#bankBox summary").tap()
        ctx.set_offline(True)
        a.fill("#collection","Original")
        a.tap("#store")
        expect(a.get_by_role("button",name="Load Original (0)")).to_be_visible()
        # A's collection storage write fails, but other storage and B remain usable.
        a.evaluate("""key=>{
          window.collectionWrite=Storage.prototype.setItem;
          Storage.prototype.setItem=function(k,v){
            if(k===key)throw new DOMException("Full","QuotaExceededError");
            return window.collectionWrite.call(this,k,v);
          }
        }""",key)
        a.fill("#collection","Pending A")
        a.tap("#store")
        expect(a.get_by_role("button",name="Load Pending A (0)")).to_be_visible()
        b.fill("#collection","Saved B")
        b.tap("#store")
        expect(b.get_by_role("button",name="Load Saved B (0)")).to_be_visible()
        a.evaluate("()=>{Storage.prototype.setItem=window.collectionWrite}")
        # Retrying should merge only the pending edit, not a stale whole array.
        a.fill("#collection","Pending A")
        a.once("dialog", lambda dialog: dialog.accept())
        a.tap("#store")
        a.wait_for_function("""key=>{
          const data=new Map(JSON.parse(localStorage.getItem(key)||"[]"));
          return ["Original","Pending A","Saved B"].every(k=>data.has(k));
        }""",arg=key,timeout=5000)
        assert a.evaluate("key=>new Map(JSON.parse(localStorage.getItem(key))).size",key)==3


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_collection_simultaneous_tabs_conflict_preserves_both(browser, site_url, scope):
    key = "phone-song-collections" if scope else "song-collections"
    bank = "phone-rhymer-bank" if scope else "rhymer-bank"
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True,accept_downloads=True) as ctx:
        a,b=ctx.new_page(),ctx.new_page()
        for p in (a,b):
            p.goto(site_url+scope+"?w=forget")
            expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
            p.wait_for_function("!!navigator.serviceWorker.controller")
            p.locator("#bankBox summary").tap()
        ctx.set_offline(True)

        def hold():
            a.evaluate("""key=>{
              window.collectionHeld=false;
              navigator.locks.request("collection-edit:"+key,()=>new Promise(resolve=>{
                window.collectionRelease=resolve;window.collectionHeld=true;
              }));
            }""",key)
            a.wait_for_function("window.collectionHeld")
        def queue(page,name,text):
            page.fill("#collection",name)
            page.evaluate("""([key,text])=>{
              localStorage.setItem(key,JSON.stringify([{text,kind:"word"}]));
              document.querySelector("#store").click();
            }""",[bank,text])
            expect(page.locator("#store")).to_be_disabled()
        def read():
            return a.evaluate("key=>Object.fromEntries(JSON.parse(localStorage.getItem(key)||'[]'))",key)
        hold()
        queue(a,"A","regret")
        queue(b,"B","debt")
        assert read()=={}
        a.evaluate("window.collectionRelease()")
        expect(a.get_by_role("button",name="Load A (1)")).to_be_visible()
        expect(b.get_by_role("button",name="Load B (1)")).to_be_visible()
        a.wait_for_function("key=>new Map(JSON.parse(localStorage.getItem(key))).size===2",arg=key)
        assert read()=={"A":[{"text":"regret","kind":"word"}],"B":[{"text":"debt","kind":"word"}]}

        hold()
        queue(a,"Shared","light")
        queue(b,"Shared","night")
        a.evaluate("window.collectionRelease()")
        expect(a.locator("#collectionStatus")).to_contain_text("Saved")
        expect(b.locator("#collectionStatus")).to_contain_text("changed elsewhere")
        assert read()["Shared"]==[{"text":"light","kind":"word"}]
        expect(b.locator("#collectionPending")).to_be_visible()
        b.tap("#retryCollections")
        expect(b.locator("#collectionStatus")).to_contain_text("changed elsewhere")
        assert read()["Shared"]==[{"text":"light","kind":"word"}]
        with b.expect_download() as dl:
            b.tap("#downloadCollections")
        assert json.loads(dl.value.path().read_text())==[{"name":"Shared","items":[{"text":"night","kind":"word"}],"delete":False}]
        b.get_by_role("button",name="Load Shared (1)").tap()
        expect(b.locator("#bankList .banktxt")).to_have_text("night")
        b.tap("#undoCollection")
        expect(b.locator("#collectionPending")).to_be_hidden()
        expect(b.locator("#collectionStatus")).to_contain_text("Undid unsaved edit")
        assert read()["Shared"]==[{"text":"light","kind":"word"}]
        b.fill("#collection","Shared B")
        b.tap("#store")
        expect(b.get_by_role("button",name="Load Shared B (1)")).to_be_visible()
        assert read()["Shared B"]==[{"text":"night","kind":"word"}]
        expect(b.locator("#collectionPending")).to_be_hidden()
        assert read()["Shared"]==[{"text":"light","kind":"word"}]
        assert set(read())=={"A","B","Shared","Shared B"}


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_collection_denied_read_recovers_without_overwriting_existing_name(browser, site_url, scope):
    key = "phone-song-collections" if scope else "song-collections"
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        p=ctx.new_page()
        p.goto(site_url+scope+"?w=forget")
        expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
        p.wait_for_function("!!navigator.serviceWorker.controller")
        p.locator("#bankBox summary").tap()
        ctx.set_offline(True)
        p.evaluate("""key=>{
            localStorage.setItem(key,JSON.stringify([["Existing",[{text:"old"}]]]));
            window.savedGet=Storage.prototype.getItem;
            Storage.prototype.getItem=function(k){
              if(k===key) throw new DOMException("Denied","SecurityError");
              return window.savedGet.call(this,k);
            };
        }""",key)
        p.fill("#collection","Existing")
        p.tap("#store")
        expect(p.locator("#collectionPending")).to_be_visible()
        p.evaluate("()=>{Storage.prototype.getItem=window.savedGet}")
        p.tap("#retryCollections")
        expect(p.locator("#collectionStatus")).to_contain_text("changed elsewhere")
        assert p.evaluate("key=>Object.fromEntries(JSON.parse(localStorage.getItem(key)))",key)=={"Existing":[{"text":"old"}]}
        p.fill("#collection","New")
        p.tap("#store")
        expect(p.get_by_role("button",name="Load New (0)")).to_be_visible()
        assert p.evaluate("key=>Object.fromEntries(JSON.parse(localStorage.getItem(key)))",key)=={"Existing":[{"text":"old"}],"New":[]}
        p.once("dialog",lambda d:d.accept())
        p.tap("#discardCollections")
        expect(p.get_by_role("button",name="Load Existing (1)")).to_be_visible()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_collection_without_lock_keeps_pending_and_recovers(browser, site_url, scope):
    key = "phone-song-collections" if scope else "song-collections"
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        p=ctx.new_page()
        p.goto(site_url+scope+"?w=forget")
        expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
        p.wait_for_function("!!navigator.serviceWorker.controller")
        p.locator("#bankBox summary").tap()
        ctx.set_offline(True)
        p.evaluate("""()=>{
          window.originalCollectionLocks=navigator.locks;
          Object.defineProperty(navigator,"locks",{configurable:true,value:undefined});
        }""")
        p.fill("#collection","Fallback")
        p.tap("#store")
        expect(p.locator("#collectionStatus")).to_contain_text("Safe cross-tab saving is unavailable")
        expect(p.get_by_role("button",name="Load Fallback (0)")).to_be_visible()
        assert p.evaluate("key=>localStorage.getItem(key)",key) is None
        p.evaluate("""()=>{Object.defineProperty(navigator,"locks",{configurable:true,value:window.originalCollectionLocks})}""")
        p.tap("#retryCollections")
        expect(p.locator("#collectionPending")).to_be_hidden()
        assert p.evaluate("key=>Object.fromEntries(JSON.parse(localStorage.getItem(key)))",key)=={"Fallback":[]}


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_collection_waiting_lock_times_out_without_losing_edit(browser, site_url, scope):
    key = "phone-song-collections" if scope else "song-collections"
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as ctx:
        a,b=ctx.new_page(),ctx.new_page()
        for p in (a,b):
            p.goto(site_url+scope+"?w=forget")
            expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
            p.wait_for_function("!!navigator.serviceWorker.controller")
            p.locator("#bankBox summary").tap()
        ctx.set_offline(True)
        a.evaluate("""key=>{
          window.lockHeld=false;
          navigator.locks.request("collection-edit:"+key,()=>new Promise(resolve=>{
            window.releaseCollection=resolve;window.lockHeld=true;
          }));
        }""",key)
        a.wait_for_function("window.lockHeld")
        b.fill("#collection","Waiting")
        b.tap("#store")
        expect(b.locator("#store")).to_be_disabled()
        expect(b.locator("#collectionPending")).to_be_visible(timeout=9000)
        expect(b.locator("#store")).to_be_enabled()
        expect(b.locator("#collectionStatus")).to_contain_text("this tab only")
        assert b.evaluate("key=>localStorage.getItem(key)",key) is None
        assert b.evaluate("document.documentElement.scrollWidth<=innerWidth")
        a.evaluate("window.releaseCollection()")
        b.tap("#retryCollections")
        expect(b.locator("#collectionPending")).to_be_hidden()
        assert b.evaluate("key=>Object.fromEntries(JSON.parse(localStorage.getItem(key)))",key)=={"Waiting":[]}


def _personal_bank_search(page, text, *, query="night"):
    page.tap("#t-pad")
    page.fill("#pad",text)
    page.tap("#t-rhymes")
    page.fill("#q",query)
    page.press("#q","Enter")
    expect(page.locator("#status strong")).to_have_text(query)
    if not page.locator("#filters").evaluate("e=>e.open"):
        page.tap("#filters summary")
    page.select_option("#kind","My lyric lines")
    page.tap("#filters summary")
    expect(page.locator("#status")).to_have_attribute("data-state","done")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_personal_bank_retains_long_lines_across_offline_visits_and_reload(browser, site_url, scope):
    line = ("I heard the words again and again " * 8) + "until the light"
    assert len(line)>200
    key = "phone-rhymer-bank" if scope else "rhymer-bank"
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        p=ctx.new_page()
        p.goto(site_url+scope+"?w=night")
        expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
        p.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        _personal_bank_search(p,line)
        star=p.locator("#results .star[data-kind=line]")
        expect(star).to_have_count(1)
        star.tap()
        expect(star).to_have_attribute("aria-pressed","true")
        p.wait_for_function("""([key,line])=>JSON.parse(localStorage.getItem(key)||"[]")
            .some(item=>item.kind==="line"&&item.text===line)""",arg=[key,line],timeout=5000)
        p.tap("#t-pad")
        p.fill("#pad","Another light")
        p.tap("#t-rhymes")
        expect(p.locator("#results")).not_to_contain_text(line)
        p.locator("#bankBox summary").tap()
        expect(p.locator("#bankList .banktxt")).to_have_text(line)
        p.fill("#q","rain")
        p.press("#q","Enter")
        expect(p.locator("#status strong")).to_have_text("rain")
        p.go_back()
        expect(p.locator("#status strong")).to_have_text("night")
        expect(p.locator("#bankList .banktxt")).to_have_text(line)
        p.reload()
        expect(p.locator("#bankCount")).to_have_text("1",timeout=30000)
        expect(p.locator("#bankList .banktxt")).to_have_text(line)
        assert p.evaluate("key=>JSON.parse(localStorage.getItem(key))",key)==[{"text":line,"kind":"line"}]
        p.tap("#t-pad")
        p.fill("#pad","")
        if not p.locator("#padBankBox").evaluate("e=>e.open"):
            p.tap("#padBankBox summary")
        p.locator("#padBank .bins").tap()
        expect(p.locator("#pad")).to_have_value(line)
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_personal_bank_failed_write_merges_other_tab_and_reloads(browser, site_url, scope):
    key = "phone-rhymer-bank" if scope else "rhymer-bank"
    lines = ["I wait for light","We fight","The sky is bright"]
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        a,b=ctx.new_page(),ctx.new_page()
        for p in (a,b):
            p.goto(site_url+scope+"?w=night")
            expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
            p.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        for p in (a,b):
            _personal_bank_search(p,"\n".join(lines))
            expect(p.locator("#results .star[data-kind=line]")).to_have_count(3)
        a.evaluate("""key=>{
          window.savedBankWrite=Storage.prototype.setItem;
          Storage.prototype.setItem=function(k,v){
            if(k===key)throw new DOMException("Full","QuotaExceededError");
            return window.savedBankWrite.call(this,k,v);
          }
        }""",key)
        def save(p,line):
            star=p.locator(f'#results .star[data-save="{line}"]')
            star.tap()
            expect(star).to_have_attribute("aria-pressed","true")
        save(a,lines[0])
        save(b,lines[1])
        b.wait_for_function("""([key,line])=>JSON.parse(localStorage.getItem(key)||"[]").some(x=>x.text===line)""",arg=[key,lines[1]])
        a.evaluate("()=>{Storage.prototype.setItem=window.savedBankWrite}")
        save(a,lines[2])
        a.wait_for_function("""([key,lines])=>{
          const saved=JSON.parse(localStorage.getItem(key)||"[]");
          return saved.length===3&&lines.every(line=>saved.some(x=>x.text===line&&x.kind==="line"));
        }""",arg=[key,lines],timeout=5000)
        for p in (a,b):
            p.reload()
            expect(p.locator("#bankCount")).to_have_text("3",timeout=30000)
            assert set(p.locator("#bankList .banktxt").all_text_contents())==set(lines)


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_personal_bank_simultaneous_saves_and_exact_case_identity(browser, site_url, scope):
    key = "phone-rhymer-bank" if scope else "rhymer-bank"
    lines=["I wait for light","I WAIT FOR LIGHT","We fight"]
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as ctx:
        a,b=ctx.new_page(),ctx.new_page()
        for p in (a,b):
            p.goto(site_url+scope+"?w=night")
            expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
            p.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        for p in (a,b):
            _personal_bank_search(p,"\n".join(lines))
            expect(p.locator("#results .star[data-kind=line]")).to_have_count(3)
        a.evaluate("""key=>{
          window.bankLockHeld=false;
          navigator.locks.request("word-bank-edit:"+key,()=>new Promise(resolve=>{
            window.bankRelease=resolve;window.bankLockHeld=true;
          }));
        }""",key)
        a.wait_for_function("window.bankLockHeld")
        for p,line in ((a,lines[0]),(b,lines[1]),(b,lines[2])):
            star=p.locator(f'#results .star[data-save="{line}"]')
            star.tap()
            expect(star).to_have_attribute("aria-pressed","true")
        assert a.evaluate("key=>localStorage.getItem(key)",key) is None
        a.evaluate("window.bankRelease()")
        a.wait_for_function("""([key,lines])=>{
          const stored=JSON.parse(localStorage.getItem(key)||"[]");
          return stored.length===3&&lines.every(line=>stored.some(x=>x.text===line&&x.kind==="line"));
        }""",arg=[key,lines])
        for p in (a,b):
            expect(p.locator("#bankCount")).to_have_text("3")
        # Stale undo cannot erase favorites saved by a different tab.
        a.locator("#bankBox summary").tap()
        a.tap("#undoSave")
        expect(a.locator("#collectionStatus")).to_contain_text("changed elsewhere")
        assert len(a.evaluate("key=>JSON.parse(localStorage.getItem(key))",key))==3
        # Removing one case variant must not remove the other.
        a.locator(f'#results .star[data-save="{lines[0]}"]').tap()
        expect(b.locator(f'#results .star[data-save="{lines[1]}"]')).to_have_attribute("aria-pressed","true")
        b.wait_for_function("""([key,line])=>!JSON.parse(localStorage.getItem(key)||"[]").some(x=>x.text===line)""",arg=[key,lines[0]])
        expect(b.locator("#bankCount")).to_have_text("2")
        p=b
        p.reload()
        expect(p.locator("#bankCount")).to_have_text("2",timeout=30000)
        assert set(p.locator("#bankList .banktxt").all_text_contents())==set(lines[1:])


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_personal_bank_pending_export_and_retry_when_storage_denied(browser, site_url, scope):
    key = "phone-rhymer-bank" if scope else "rhymer-bank"
    line="I hear the truth tonight"
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True,accept_downloads=True) as ctx:
        p=ctx.new_page()
        p.goto(site_url+scope+"?w=light")
        expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
        p.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        _personal_bank_search(p,line,query="light")
        p.evaluate("""key=>{
          window.bankSavedGet=Storage.prototype.getItem;
          Storage.prototype.getItem=function(k){
            if(k===key)throw new DOMException("Denied","SecurityError");
            return window.bankSavedGet.call(this,k);
          }
        }""",key)
        p.locator("#results .star[data-kind=line]").tap()
        expect(p.locator("#bankCount")).to_have_text("1")
        p.locator("#bankBox summary").tap()
        expect(p.locator("#bankBox [data-bank-status]")).to_contain_text("this tab only")
        with p.expect_download() as download:
            p.locator("#bankBox [data-bank-download]").tap()
        data=json.loads(download.value.path().read_text())
        assert data["bank"]==[{"text":line,"kind":"line"}]
        assert data["pending"][0]["next"]=={"text":line,"kind":"line"}
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        p.evaluate("()=>{Storage.prototype.getItem=window.bankSavedGet}")
        p.locator("#bankBox [data-bank-retry]").tap()
        expect(p.locator("#bankBox [data-bank-pending]")).to_be_hidden()
        p.wait_for_function("""([key,line])=>JSON.parse(localStorage.getItem(key)||"[]").some(x=>x.text===line)""",arg=[key,line])
        p.reload()
        expect(p.locator("#bankCount")).to_have_text("1",timeout=30000)
        expect(p.locator("#bankList .banktxt")).to_have_text(line)


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_word_bank_stale_collection_load_does_not_overwrite_newer_tab(browser, site_url, scope):
    key = "phone-rhymer-bank" if scope else "rhymer-bank"
    collection_key = "phone-song-collections" if scope else "song-collections"
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True,accept_downloads=True) as ctx:
        a,b=ctx.new_page(),ctx.new_page()
        for p in (a,b):
            p.goto(site_url+scope+"?w=night")
            expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
            p.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        a.evaluate("""key=>localStorage.setItem(key,JSON.stringify([["Draft",[{text:"Old line",kind:"line"}]]]))""",collection_key)
        b.locator("#bankBox summary").tap()
        expect(b.get_by_role("button",name="Load Draft (1)")).to_be_visible()
        a.evaluate("""key=>{
          window.bankHeld=false;
          navigator.locks.request("word-bank-edit:"+key,()=>new Promise(resolve=>{
            window.bankUnlock=resolve;window.bankHeld=true;
          }));
        }""",key)
        a.wait_for_function("window.bankHeld")
        a.locator("#results .star").first.tap()
        saved_word=a.locator("#results .star").first.get_attribute("data-save")
        expect(a.locator("#bankCount")).to_have_text("1")
        b.get_by_role("button",name="Load Draft (1)").tap()
        expect(b.locator("#bankList .banktxt")).to_have_text("Old line")
        a.evaluate("window.bankUnlock()")
        expect(b.locator("#bankBox [data-bank-status]")).to_contain_text("changed elsewhere")
        expect(b.locator("#bankBox [data-bank-pending]")).to_be_visible()
        assert b.evaluate("key=>JSON.parse(localStorage.getItem(key))",key)==[{"text":saved_word,"kind":"word"}]
        with b.expect_download() as download:
            b.locator("#bankBox [data-bank-download]").tap()
        assert json.loads(download.value.path().read_text())["bank"]==[{"text":"Old line","kind":"line"}]
        b.once("dialog",lambda d:d.accept())
        b.locator("#bankBox [data-bank-discard]").tap()
        expect(b.locator("#bankBox [data-bank-pending]")).to_be_hidden()
        expect(b.locator("#bankList .banktxt")).to_have_text(saved_word)
        b.reload()
        expect(b.locator("#bankList .banktxt")).to_have_text(saved_word,timeout=30000)


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_long_plan_notes_and_density_through_2000_lines(browser, site_url, engine, scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        p=ctx.new_page()
        p.goto(site_url+scope+"?w=forget")
        expect(p.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
        p.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        text=("night\ncat\nlight\nhat\n"*500).rstrip().ljust(60000)
        for plan in ("ABAB","AAAA"):
            actual=p.evaluate("""async ([text,plan])=>{
              const response=await fetch("api/analyze",{method:"POST",body:JSON.stringify({text,plan})});
              if(!response.ok)throw Error(await response.text());
              const data=await response.json();
              return {scheme:data.scheme,plan_notes:data.plan_notes,rhyme_density:data.rhyme_density,
                rhyme_length_distribution:data.rhyme_length_distribution,rhyme_coverage:data.rhyme_coverage,
                total_lines:data.total_lines,total_syllables:data.total_syllables,
                marks:data.lines.map(x=>x.plan)};
            }""",[text,plan])
            wanted=engine.analyze(text,plan=plan)
            assert actual=={k:wanted[k] for k in ("scheme","plan_notes","rhyme_density","rhyme_length_distribution","rhyme_coverage","total_lines","total_syllables")}|{"marks":[r["plan"] for r in wanted["lines"]]}
        assert p.evaluate("""async text=>(await fetch("api/analyze",{
          method:"POST",body:JSON.stringify({text,plan:"A1"})})).status""",text)==400


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_pending_word_bank_survives_immediate_reload(browser, site_url, scope):
    key="phone-rhymer-bank" if scope else "rhymer-bank"
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        owner,editor=ctx.new_page(),ctx.new_page()
        for p in (owner,editor):
            p.goto(site_url+scope+"?w=forget")
            expect(p.locator("#status strong")).to_have_text("forget",timeout=30000)
        for removing in (False,True):
            owner.evaluate("""key=>{
                window.bankHeld=false;
                navigator.locks.request("word-bank-edit:"+key,()=>new Promise(resolve=>{
                    window.bankUnlock=resolve;window.bankHeld=true;
                }));
            }""",key)
            owner.wait_for_function("window.bankHeld")
            star=editor.locator('#results .star[data-save="regret"]').first
            expect(star).to_have_attribute("aria-pressed","true" if removing else "false")
            star.tap()
            expect(editor.locator("#bankCount")).to_have_text("0" if removing else "1")
            editor.reload()
            expect(editor.locator("#status strong")).to_have_text("forget",timeout=30000)
            expect(editor.locator("#bankCount")).to_have_text("0" if removing else "1")
            owner.evaluate("window.bankUnlock()")
            editor.wait_for_function("""([key,removing])=>
                JSON.parse(localStorage.getItem(key)||"[]").some(x=>x.text==="regret")!==removing
            """,arg=[key,removing])
            expect(editor.locator("#bankBox [data-bank-pending]")).to_be_hidden()
            assert editor.evaluate("key=>sessionStorage.getItem(key+':pending-v1')",key) is None
            expect(owner.locator("#bankCount")).to_have_text("0" if removing else "1")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_unknown_and_alternate_line_reading_review(browser, site_url, engine, scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        p=ctx.new_page()
        p.goto(site_url+scope+"?w=forget")
        expect(p.locator("#status strong")).to_have_text("forget",timeout=30000)
        ctx.set_offline(True)
        p.locator("#t-pad").tap()
        for text in ["seed\nread\nred", "read\nseed\n\nread\nred",
                     "wind\nmind\nsinned", "night\nzzqxnight\nlight",
                     "zzqxnight\nzzqxnight\nlight", "zzqx motion\nocean",
                     "I will faaaall\nDown the wall\nSay goooodbyeee\nTouch the sky\nLet it goooo\nFalling snow",
                     "night\nzzqxné\nlight", "night vlog light\nzzqxlight"]:
            p.fill("#pad",text)
            want=engine.analyze(text)
            expect(p.locator("#padLines li")).to_have_count(len(text.split("\n")),timeout=30000)
            actual=p.evaluate("""async text=>(await fetch("api/analyze",{
                method:"POST",body:JSON.stringify({text})})).json()""",text)
            assert actual==want, text
            for row in actual["lines"]:
                for word in row["words"]:
                    if not word["known"]:
                        assert word["stress"]=="?"*word["syllables"]
            expect(p.locator("#pad")).to_have_value(text)
        p.fill("#pad","seed\nread\nred")
        expect(p.locator("#scheme")).to_have_text("Scheme AAB")
        expect(p.locator("#padStats")).to_contain_text("Scheme may use alternative dictionary readings")
        p.fill("#pad","zzqxnight\nlight")
        expect(p.locator("#scheme")).to_have_text("Scheme AB")
        expect(p.locator("#padStats")).to_contain_text("Unknown sounds do not count toward rhyme matches")
        expect(p.locator("#density")).to_contain_text("0.00")
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("width",[320,360,412])
def test_single_vowel_embedded_results_render_and_expand(browser,site_url,width):
    with browser.new_context(viewport={"width":width,"height":800},has_touch=True) as ctx:
        page=ctx.new_page()
        page.goto(site_url+"?w=see")
        expect(page.locator("#status strong")).to_have_text("see",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        page.locator("#filters summary").tap()
        page.select_option("#focusSound","Embedded")
        expect(page.locator("#status")).to_contain_text("results",timeout=30000)
        expect(page.locator("#status")).to_have_attribute("data-state","done")
        import re
        assert int(re.search(r"(\d+) results",page.locator("#status").inner_text())[1])>1000
        visible=page.locator("#results .w")
        expect(visible).to_have_count(32)
        initial=visible.evaluate_all("els=>els.map(x=>x.dataset.w)")
        more=page.get_by_role("button",name="Show more",exact=True)
        # Approaching the sentinel triggers automatic append, moving the button.
        more.evaluate("el=>el.scrollIntoView({block:'end'})")
        page.wait_for_function("document.querySelectorAll('#results .w').length>32")
        expanded=visible.evaluate_all("els=>els.map(x=>x.dataset.w)")
        assert len(expanded)>len(initial) and expanded[:len(initial)]==initial
        assert len(expanded)==len(set(expanded))
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_full_closed_compound_audit_offline(browser, site_url, engine, scope):
    import json
    from pathlib import Path
    from build_index import REVIEWED_WORDS
    rows = json.loads((Path(__file__).resolve().parents[1] / "docs/closed-compound-review-p192.json").read_text())
    with browser.new_context(viewport={"width": 320, "height": 780}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + scope + "?w=club")
        expect(page.locator("#status strong")).to_have_text("club", timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        actual = page.evaluate("""async rows => {
            const W = soundData().W;
            return Promise.all(rows.map(async r => {
                const word=r.closed, info=W.info.get(word), ref=W.info.get(r.hyphen);
                const s=await (await fetch("api/suggest?verified_words=1&limit=100&q="+word)).json();
                const entry=W.lex.reviewedWords.get(word);
                return {word, prons: info.prons, reference: ref.prons, pos: info.pos,
                    eligible:s.suggestions.includes(word), source:entry?.url, meaning:entry?.meaning};
            }));
        }""", rows)
        for row, out in zip(rows, actual):
            word = row["closed"]
            assert out["word"] == word
            # Browser index stores the same CMU readings as arrays of phones.
            normalize = lambda p: [" ".join(x) if isinstance(x,list) else x for x in p]
            assert normalize(out["prons"]) == row["expected_readings"], word
            assert normalize(out["reference"]) == row["reference_readings"], word
            assert set(out["pos"]) == set(row["expected_pos"]), word
            assert out["eligible"] == (row["decision"] != "withhold"), word
            if row["decision"] == "admit":
                assert out["source"] == REVIEWED_WORDS[word]["url"] and out["meaning"]
        for row in rows:
            if row["decision"] == "withhold" or row["expected_readings"] != row["reference_readings"]:
                continue
            pair = [row["closed"], row["hyphen"]]
            found = page.evaluate("""async ([a,b]) => {
                const r=await SoundSearch.run(a,{kind:"Words",range:0});
                return r.rows.filter(x=>x.word===b && x.strength===100).length;
            }""",pair[::-1])
            assert found==1, pair
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_closed_compound_source_details_offline(browser, site_url, scope):
    with browser.new_context(viewport={"width": 320, "height": 780}, has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=ping-pong")
        expect(page.locator("#status strong")).to_have_text("ping-pong", timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        for query, word, phrase in [
            ("ping-pong", "pingpong", "Trademark noun"),
            ("mix-up", "mixup", "Closed compound variant"),
        ]:
            page.fill("#q", query)
            page.press("#q", "Enter")
            expect(page.locator("#status strong")).to_have_text(query, timeout=30000)
            row=page.locator(f'#results [data-w="{word}"]')
            expect(row).to_have_count(1, timeout=20000)
            row.tap()
            box=row.locator("..").locator(".senses")
            expect(row).to_contain_text(phrase)
            expect(box).to_contain_text("back and forth" if word=="pingpong" else "misunderstanding")
            expect(box.get_by_role("link",name=re.compile("Cambridge Dictionary|Wiktionary"))).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_contextual_noun_verb_readings_offline(browser, site_url, engine, scope):
    from build_index import CONTEXTUAL_READINGS
    from pathlib import Path
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=browse")
        expect(page.locator("#status strong")).to_have_text("browse",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        license_link=page.locator("footer a[href='data/CMUdict-LICENSE.txt']")
        expect(license_link).to_be_visible()
        expected_license=(Path(__file__).resolve().parents[1]/"data/CMUdict-LICENSE.txt").read_text()
        assert page.evaluate("async ()=>(await fetch('data/CMUdict-LICENSE.txt')).text()")==expected_license
        assert page.evaluate("soundData().W.lex.contextual.constructor === undefined")
        for word, entry in CONTEXTUAL_READINGS.items():
            result=page.evaluate("""async word => {
                const W=soundData().W, data=await SoundSearch.run(word,{kind:"Words",range:0});
                const api=await (await fetch("api/rhymes?limit=5000&word="+word)).json();
                return {prons:data.variants.map(p=>p.join(" ")), sources:W.lex.contextual[word],
                    examples:W.lex.examples[word], api:api.pronunciations, perfect:api.perfect.map(x=>x.word)};
            }""",word)
            assert result["prons"] == result["api"] == engine.info[word]["prons"], word
            assert set(result["examples"])==set(result["prons"])
            assert result["sources"]==entry
            assert result["perfect"]==[x["word"] for x in engine.rhymes(word,limit=5000)["perfect"]]
        for word, positive, negative, phone in [
            ("grease","freeze","peace","G R IY1 Z"),("grease","peace","freeze","G R IY1 S"),
            ("mouse","browse","louse","M AW1 Z"),("mouse","louse","browse","M AW1 S"),
            ("house","browse","grouse","HH AW1 Z"),("house","grouse","browse","HH AW1 S"),
            ("export","port",None,"IH0 K S P AO1 R T"),("consort","sort",None,"K AH0 N S AO1 R T"),
            ("overlap","lap",None,"OW2 V ER0 L AE1 P"),
        ]:
            index=engine.info[word]["prons"].index(phone)
            rows=page.evaluate("""async ([word,i]) => {
                const r=await SoundSearch.run(word,{kind:"Words",range:0,pron:String(i)});
                return r.rows.filter(x=>x.strength===100).map(x=>x.word);
            }""",[word,index])
            assert positive in rows and (negative is None or negative not in rows),(word,phone,positive,negative)
            assert len(rows)==len(set(rows))
        row=page.locator('#results [data-w="mouse"]')
        row.tap(timeout=30000)
        info=row.locator("..").locator(".info")
        expect(info).to_contain_text("mouse for rodents")
        expect(info).to_contain_text("Supplemental reading")
        expect(info.get_by_role("link",name="Pronunciation reference · American Heritage Dictionary")).to_be_visible()
        page.tap("#filters summary")
        page.select_option("#kind","Words")
        page.fill("#q","a mouse")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("a mouse",timeout=30000)
        expect(page.locator("#pron option").nth(1)).to_contain_text("a little mouse")
        expect(page.locator("#pron option").nth(2)).to_contain_text("mouse for rodents")
        page.select_option("#pron","1")
        expect(page.locator('#results [data-w="browse"]')).to_be_visible(timeout=30000)
        page.fill("#q","instructor")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("instructor",timeout=30000)
        constructor=page.locator('#results [data-w="constructor"]')
        constructor.tap(timeout=30000)
        detail=constructor.locator("..").locator(".info")
        expect(detail).to_contain_text("CMUdict")
        expect(detail.get_by_role("link",name=re.compile("Pronunciation reference"))).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_explicit_double_contraction_performance_offline(browser,site_url,engine,scope):
    from build_index import PERFORMANCE_READINGS
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=shouldntve")
        expect(page.locator("#status strong")).to_have_text("shouldntve",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        for word, entry in PERFORMANCE_READINGS.items():
            data=page.evaluate("""async ([word,entry])=>{
                const W=soundData().W;
                const ordinary=await SoundSearch.run(word,{kind:"Words",range:0});
                const chosen=[];
                for(const choice of ordinary.performanceChoices){
                    const result=await SoundSearch.run(word,{kind:"Words",range:0,pron:choice.value});
                    chosen.push({value:result.activePerformance?.value,phones:result.activePerformance?.phones,
                        used:result.rows.every(r=>r.original.join(" ")===choice.phones.join(" ")),
                        count:SoundSearch.stress(choice.phones).length});
                }
                const invalid=await SoundSearch.run(word,{kind:"Words",range:0,pron:"performance:other:compress-no-v"});
                const read=await SoundSearch.run("we "+word,{kind:"Words",range:0,pron:ordinary.performanceChoices[3].value});
                const analyze=async readings=>(await (await fetch("api/analyze",{method:"POST",body:JSON.stringify({text:[word,word].join(String.fromCharCode(10)),readings,combinations:true})})).json());
                const normal=await analyze(undefined);
                const changed=await analyze({0:{0:{norm:word,phones:entry.choices[3].phones}}});
                const forged=await analyze({0:{0:{norm:word,phones:"K AE1 T"}}});
                const defaults=ordinary.rows.map(x=>[x.word,x.strength,x.original.join(" ")]);
                return {prons:W.info.get(word).prons.map(p=>p.join(" ")),
                    choices:ordinary.performanceChoices,selected:ordinary.activePerformance||null,
                    defaults,invalid:invalid.rows.map(x=>[x.word,x.strength,x.original.join(" ")]),
                    chosen,read:read.activePerformance?.phones,normal,changed,forged};
            }""",[word,entry])
            assert data["prons"]==engine.info[word]["prons"]
            assert data["selected"] is None and data["defaults"]==data["invalid"]
            assert len(data["choices"])==len(data["chosen"])==4
            for choice,out,record in zip(data["choices"],data["chosen"],entry["choices"]):
                assert choice["phones"]==record["phones"].split()
                assert out["value"]==choice["value"] and out["phones"]==choice["phones"] and out["used"]
            assert [r["count"] for r in data["chosen"]]==[3,3,2,2]
            assert data["read"][-len(entry["choices"][3]["phones"].split()):]==entry["choices"][3]["phones"].split()
            assert data["normal"]["total_syllables"]==data["forged"]["total_syllables"]==6
            assert data["changed"]["total_syllables"]==5
            assert data["changed"]["lines"][0]["text"]==word and data["changed"]["lines"][1]["text"]==word
            assert data["changed"]["lines"][0]["words"][0]["selected"]==5
        page.tap("#filters summary")
        page.select_option("#kind","Words")
        page.select_option("#pron","performance:shouldn't've:compress-no-v")
        expect(page.locator("#status")).to_contain_text("2 syll.")
        expect(page.locator("#status")).to_contain_text("Performance only")
        expect(page.get_by_role("link",name="Pronunciation evidence")).to_be_visible()
        expect(page.locator("#q")).to_have_value("shouldntve")
        page.reload()
        expect(page.locator("#status")).to_contain_text("Performance only",timeout=30000)
        expect(page.locator("#pron")).to_have_value("performance:shouldn't've:compress-no-v")
        if not page.locator("#pron").is_visible(): page.tap("#filters summary")
        page.select_option("#pron","")
        expect(page.locator("#status")).to_contain_text("3 syll.")
        expect(page.locator("#status")).not_to_contain_text("Performance only")
        result=page.evaluate("""async ()=>{
            const q="shouldn't've",line="couldn't've",choice={norm:line,phones:"K UH1 D N AH0"};
            const args={kind:"My lyric lines",range:0,lyrics:line,lyricReadings:{0:{0:choice}}};
            const ordinary=await SoundSearch.run(q,args);
            const performed=await SoundSearch.run(q,{...args,pron:"performance:"+q+":compress-no-v"});
            return {ordinary:ordinary.rows.map(r=>r.word),performed:performed.rows.filter(r=>r.strength===100).map(r=>r.word)};
        }""")
        assert result["ordinary"]==[] and result["performed"]==["couldn't've"]
        page.tap("#t-pad")
        page.fill("#pad","shouldn't've\ncouldn't've")
        page.locator("#padReadings summary").tap()
        page.select_option("#readingLine","0")
        expect(page.locator("#readingSound option").last).to_contain_text("2 counted vowels")
        page.select_option("#readingSound",index=page.locator("#readingSound option").count()-1)
        expect(page.locator("#pad")).to_have_value("shouldn't've\ncouldn't've")
        # The chosen exact phones must remain selected across reload.
        page.reload()
        page.tap("#t-pad")
        page.locator("#padReadings summary").tap()
        page.select_option("#readingLine","0")
        expect(page.locator("#readingSound")).to_have_value(json.dumps({"norm":"shouldn't've","phones":"SH UH1 D N AH0"},separators=(",",":")))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_bare_informal_choices_preserve_names_and_words(browser,site_url,engine,scope):
    from build_index import INFORMAL_SPELLING_CHOICES
    with browser.new_context(viewport={"width":320,"height":790},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=statin")
        expect(page.locator("#status strong")).to_have_text("statin",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        for word,ref in INFORMAL_SPELLING_CHOICES.items():
            got=page.evaluate("""async ([word,ref])=>{
                const base=await SoundSearch.run(word,{kind:"Words",range:0});
                const alt=await SoundSearch.run(word,{kind:"Words",range:0,readAs:ref.target});
                const phrase=await SoundSearch.run("keep "+word,{kind:"Words",range:0});
                const api=async choice=>(await (await fetch("api/analyze",{method:"POST",body:JSON.stringify({text:word,readings:choice?{0:{0:{norm:ref.target,phones:choice}}}:undefined})})).json());
                return {base:base.variants.map(p=>p.join(" ")),alt:alt.variants.map(p=>p.join(" ")),
                    choice:base.spellingChoices,reset:alt.spellingChoices,phrase:phrase.spellingChoices,
                    self:alt.rows.some(x=>[word,ref.target].includes(x.word)),
                    raw:(await api(null)).lines[0].words[0].norm,selected:(await api(alt.variants[0].join(" "))).lines[0].words[0].norm};
            }""",[word,ref])
            assert got["base"]==engine.info[word]["prons"],word
            assert got["alt"]==engine.info[ref["target"]]["prons"],word
            assert got["choice"][0]["value"]==ref["target"] and got["choice"][0]["source"]==ref["url"],word
            assert got["reset"][0]["reset"] and got["phrase"][0]["value"]=="keep "+ref["target"],word
            assert not got["self"] and got["raw"]==word and got["selected"]==ref["target"],word
        button=page.get_by_role("button",name="Read as statin'")
        expect(button).to_be_visible()
        expect(page.get_by_role("link",name="Spelling reference")).to_have_attribute("href",INFORMAL_SPELLING_CHOICES["statin"]["url"])
        expect(page.locator("#status")).to_contain_text("medication")
        button.tap()
        expect(page.locator("#status")).to_contain_text("Read as statin'")
        expect(page.locator("#q")).to_have_value("statin")
        expect(page.locator('#results [data-w="waitin\'"]')).to_be_visible(timeout=30000)
        page.reload()
        expect(page.get_by_role("button",name="Use original reading")).to_be_visible(timeout=30000)
        page.get_by_role("button",name="Use original reading").tap()
        expect(page.get_by_role("button",name="Read as statin'")).to_be_visible(timeout=30000)
        page.evaluate("""async ()=>{
            for(const word of ["singin","payin","shootin","losin","dyin","breathin","writin"]){
                const a=await SoundSearch.run(word,{kind:"Words",range:0}),b=await SoundSearch.run(word+"'",{kind:"Words",range:0});
                if(JSON.stringify(a.variants)!==JSON.stringify(b.variants)||a.last!==b.last)throw Error(word);
            }
            const a=await SoundSearch.run("fuckin",{kind:"Words",range:100,clean:true});
            if(a.rows.some(r=>SoundSearch.hasProfanity(r.word)))throw Error("Clean filter");
        }""")
        page.tap("#t-pad")
        original="statin\nwaitin'"
        page.fill("#pad",original)
        expect(page.locator("#scheme")).not_to_have_text("Scheme AA")
        page.locator("#padReadings summary").tap()
        page.select_option("#readingLine","0")
        target=page.locator("#readingSound option").last
        expect(target).to_contain_text("statin'")
        page.select_option("#readingSound",index=page.locator("#readingSound option").count()-1)
        expect(page.locator("#scheme")).to_have_text("Scheme AA",timeout=30000)
        page.reload()
        page.tap("#t-pad")
        expect(page.locator("#pad")).to_have_value(original)
        expect(page.locator("#scheme")).to_have_text("Scheme AA",timeout=30000)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_rare_regional_readings_offline(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=orange")
        expect(page.locator("#status strong")).to_have_text("orange",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async () => {
          const {W,verifiedResultWord}=soundData();
          const exact=async (word, reading) => {
            const prons=W.info.get(word).prons.map(p=>p.join(" "));
            if(reading&&!prons.includes(reading))throw Error("Missing "+reading);
            const q=await SoundSearch.run(word,{kind:"Words",range:0,...(reading?{pron:String(prons.indexOf(reading))}:{})});
            return new Set(q.rows.filter(r=>r.strength===100).map(r=>r.word));
          };
          for(const w of ["gorringe","sporange","hirple","impurple","bepurple","hacksilver"])
            if(!verifiedResultWord(w))throw Error("Missing reviewed word "+w);
          if(!(await exact("orange","AA1 R IH0 N JH")).has("gorringe"))throw Error("UK surname match absent");
          for(const p of ["AO1 R AH0 N JH","AO1 R IH0 N JH"])
            if((await exact("orange",p)).has("gorringe"))throw Error("UK surname forced into US choice");
          if(!(await exact("gorringe")).has("orange"))throw Error("Missing reverse surname match");
          if((await exact("orange")).has("sporange"))throw Error("Jocular sporange forced into strict results");
          if(!(await exact("hirple","HH ER1 P AH0 L")).has("purple")||
             (await exact("hirple","HH IH1 R P AH0 L")).has("purple"))throw Error("Hirple regional readings collapsed");
          const purple=await exact("purple");
          for(const w of ["curple","empurple","impurple","bepurple","hirple"])
            if(!purple.has(w))throw Error("Missing purple match "+w);
          if((await exact("month")).has("chinthe"))throw Error("Unverified month match");
          const silver=await exact("silver");
          for(const w of ["chilver","quicksilver"])
            if(!silver.has(w))throw Error("Original silver match lost");
        }""")
        row=page.locator('#results [data-w="gorringe"]')
        expect(row).to_be_visible()
        row.tap()
        expect(row.locator("..").locator(".info")).to_contain_text("Documented UK reading")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_zero_stress_source_cohort_offline(browser, site_url, scope):
    with open(os.path.join(ROOT,"docs/reduced-source-review-p197.json")) as source:
        rows=json.load(source)["rows"]
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=the")
        expect(page.locator("#status strong")).to_have_text("the",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        outcomes=page.evaluate("""async rows => {
          const {W}=soundData(); let selected=0, alias=0;
          for(const row of rows){
            const records=W.info.get(row.word).prons.map(p=>p.join(" "));
            const index=records.indexOf(row.phones);
            if((index>=0)!==row.in_final_index)throw Error("Inventory "+row.entry);
            if(index<0)continue;
            const q=await SoundSearch.run(row.word,{kind:"Words",range:0,pron:String(index)});
            if(!q.variants.some(p=>p.join(" ")===row.phones)){
              alias++;
              continue; // separate spelling alias; raw dictionary inventory still checked
            }
            selected++;
            if(q.rows.some(r=>r.strength===100))throw Error("Unstressed perfect "+row.entry);
            if(!row.phones.split(" ").some(p=>p.endsWith("0"))){
              const a=await SoundSearch.run(row.word,{kind:"Words",focus:"Assonance",pron:String(index)});
              if(a.rows.length)throw Error("Vowelless assonance "+row.entry);
            }
          }
          // The preview previously classified identical weak tails as perfect.
          // Test matching thresholds and a real stress-shift pair in both UIs.
          const get=async(word,other,range,pron) => (await SoundSearch.run(word,{kind:"Words",range,pron})).rows.find(r=>r.word===other);
          for(const range of [15,16,100]){
            const match=await get("the","be",range,"2");
            if(range===15 ? !!match : match?.strength!==84||match.type!=="Unstressed ending")
              throw Error("Weak-ending threshold "+range);
          }
          for(const range of [44,45,100]){
            const match=await get("can","fun",range,"1");
            if(range===44 ? !!match : match?.strength!==55||match.type!=="Stress shift"||!match.reducedShift)
              throw Error("Weak stress-shift threshold "+range);
          }
          return {selected,alias};
        }""",rows)
        assert outcomes=={"selected":91,"alias":0},outcomes
        print(scope or "primary",outcomes)
        page.locator('#results [data-w="be"]').tap()
        expect(page.locator("#results .info").first).to_contain_text("No stressed vowel in either reading")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_occurrence_server_analysis_parity_and_personal_matches(browser,site_url,engine,scope):
    cases=[
        {"text":"read\nseed\nread\nred","readings":{"0":{"0":{"norm":"read","phones":"R IY1 D"}},"2":{"0":{"norm":"read","phones":"R EH1 D"}}}},
        {"text":"read red seed","readings":{"0":{"0":{"norm":"read","phones":"R IY1 D"}}}},
        {"text":"fire fire night\nill\nstyle","readings":{"0":{"1":{"norm":"fire","phones":"F AY1 R"}},"1":{"0":{"norm":"i'll","phones":"AY1 L"}}}},
        {"text":"shouldn't've\ncouldn't've","readings":{"0":{"0":{"norm":"shouldn't've","phones":"SH UH1 D N AH0"}},"1":{"0":{"norm":"couldn't've","phones":"K UH1 D N AH0"}}}},
        {"text":"read\nseed","readings":{"0":{"0":{"norm":"read","phones":"FAKE"},"1":{"norm":"seed","phones":"S IY1 D"}}}},
        {"text":"[Chorus]\nread seed\nred","readings":{}},
        {"text":"read\nseed","readings":{"0":[{"norm":"read","phones":"R IY1 D"}]}},
    ]
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=seed")
        expect(page.locator("#status strong")).to_have_text("seed",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        for case in cases:
            result=page.evaluate("""async c=>(await(await fetch("api/analyze",{method:"POST",body:JSON.stringify({...c,combinations:true})})).json())""",case)
            expected=engine.analyze(**case,combinations=True)
            assert result==expected,(scope,case)
        page.evaluate("""async () => {
          for(const readings of [[], "invalid", 42]){
            const response=await fetch("api/analyze",{method:"POST",body:JSON.stringify({text:"read",readings})});
            if(response.status!==400||!(await response.json()).error.includes("choices"))throw Error("Invalid choice container");
          }
        }""")
        page.evaluate("""async () => {
          const lyrics="I read\\nI read", read={norm:"read",phones:"R EH1 D"}, reed={norm:"read",phones:"R IY1 D"};
          for(const [q,index] of [["seed",2],["red",1]]){
            const result=await SoundSearch.run(q,{kind:"My lyric lines",range:0,lyrics,lyricReadings:{0:{1:read},1:{1:reed}}});
            if(result.rows.length!==1||result.rows[0].record.lineNumber!==index)throw Error("Repeated occurrence "+q);
          }
        }""")


def test_occurrence_choices_are_isolated_between_preview_and_primary(browser,site_url):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        primary=context.new_page()
        preview=context.new_page()
        for page,scope in ((primary,""),(preview,"phone/")):
            page.goto(site_url+scope+"?w=seed")
            expect(page.locator("#status strong")).to_have_text("seed",timeout=30000)
            page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        for page,index in ((primary,1),(preview,2)):
            page.tap("#t-pad")
            page.fill("#pad","read\nseed\nred")
            expect(page.locator("#padReadings")).to_be_visible()
            page.locator("#padReadings summary").tap()
            page.select_option("#readingSound",index=index)
            expect(page.locator("#readingCount")).to_contain_text("1 chosen")
        expected={"rhymer-pad-readings":"R EH1 D","phone-rhymer-pad-readings":"R IY1 D"}
        assert primary.evaluate("""keys=>Object.fromEntries(keys.map(k=>[k,JSON.parse(localStorage.getItem(k))["0"].words["0"].phones]))""",list(expected))==expected
        for page,scheme in ((primary,"Scheme ABA"),(preview,"Scheme AAB")):
            page.reload()
            expect(page.locator("#scheme")).to_have_text(scheme,timeout=30000)
            expect(page.locator("#pad")).to_have_value("read\nseed\nred")
            expect(page.locator("#readingCount")).to_contain_text("1 chosen")
        preview.fill("#pad","")
        expect(preview.locator("#padReadings")).to_be_hidden()
        assert primary.evaluate("localStorage.getItem('phone-rhymer-pad-readings')") is None
        assert primary.evaluate("JSON.parse(localStorage.getItem('rhymer-pad-readings'))['0'].words['0'].phones")=="R EH1 D"


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_stanza_reading_evidence_and_manual_choice_offline(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=read")
        expect(page.locator("#status strong")).to_have_text("read",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        results=page.evaluate("""async ()=>{
          const analyze=async (text,readings,plan)=>(await(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text,readings,plan})})).json());
          const cases=[
            ["read\\nseed\\nred\\nbed",0,"",null,"R EH1 D"],
            ["bed\\nred\\nseed\\nread",3,"",null,"R EH1 D"],
            ["read\\nseed\\nred",0,"",null,null],
            ["read\\nseed\\nred\\nred\\nred",0,"",null,null],
            ["read\\nseed\\n\\nred\\nbed",0,"",null,"R IY1 D"],
            ["read\\nseed\\n[Chorus]\\nred\\nbed",0,"",null,"R EH1 D"],
            ["read\\nlead",0,"",null,null],
            ["read\\nlead",0,"",{1:{0:{norm:"lead",phones:"L IY1 D"}}},"R IY1 D"],
            ["read\\nzzzxqpl",0,"",null,null],
            ["ill\\nstyle\\nwhile\\nstill",0,"",null,null],
            ["wind\\nmind\\npinned\\nsinned",0,"",null,"W IH1 N D"],
            ["read\\nseed\\nred\\nbed",0,"AABB",null,"R IY1 D"],
            ["read\\nseed\\nred\\nbed",0,"ABAB",null,null],
            ["read\\nbeg\\nseed",0,"",null,"R IY1 D"],
            ["read\\nI read\\nseed",0,"",null,"R IY1 D"]
          ];
          const report=[];
          for(const [text,line,plan,readings,expected] of cases){
            const original=await analyze(text,readings,plan||undefined);
            const idx=original.lines[line].words.length-1;
            const advice=StanzaReadingReview.compare(original.lines,line,idx,plan);
            if(advice.preferred!==expected)throw Error(JSON.stringify({text,plan,expected,advice}));
            const unchanged=await analyze(text,readings,plan||undefined);
            if(JSON.stringify(unchanged)!==JSON.stringify(original))throw Error("Advisory altered analysis");
            let selectedScheme=null;
            if(advice.preferred){
              const norm=original.lines[line].words[idx].base||original.lines[line].words[idx].norm;
              selectedScheme=(await analyze(text,{...(readings||{}),[line]:{[idx]:{norm,phones:advice.preferred}}},plan||undefined)).scheme;
            }
            report.push({text,line,plan,original:original.scheme,explicit:selectedScheme,advice});
          }
          const review=report[0].advice, eh=review.candidates.find(c=>c.phones==="R EH1 D"),iy=review.candidates.find(c=>c.phones==="R IY1 D");
          if(eh.certainExact!==2||iy.certainExact!==1||eh.exactLines.join()!=="3,4")throw Error("Future evidence");
          if(report[3].advice.candidates.some(c=>c.certainExact!==1))throw Error("Repeated ending counted as independent");
          if(report[6].advice.candidates.some(c=>c.certainExact||c.possibleExact!==1))throw Error("Unchosen peer treated as definite");
          if(report[12].advice.candidates.find(c=>c.phones==="R EH1 D").conflicts!==1)throw Error("Plan conflict hidden");
          const internal=await analyze("I read tonight\\nseed");
          if(StanzaReadingReview.compare(internal.lines,0,1).status!=="not-ending") throw Error("Internal word forced into ending evidence");
          const long=await analyze(["read",...Array(999).fill("red"),...Array(1000).fill("seed")].join("\\n"));
          const start=performance.now(), max=StanzaReadingReview.compare(long.lines,0,0);
          if(max.peers!==2||max.preferred!==null||max.candidates.some(c=>c.certainExact!==1))throw Error("Long repeated stanza");
          return {report,milliseconds:performance.now()-start};
        }""")
        assert results["report"][0]["original"]=="AABB"
        assert results["report"][0]["explicit"]=="ABAA"
        print(scope or "primary","2000-line comparison milliseconds",results["milliseconds"])
        print("Stanza outcomes",json.dumps([(r["original"],r["explicit"],r["advice"]["preferred"]) for r in results["report"]]))
        page.tap("#t-pad")
        text="read\nseed\nred\nbed"
        page.fill("#pad",text)
        expect(page.locator("#scheme")).to_have_text("Scheme AABB")
        page.locator("#padReadings summary").tap()
        review=page.get_by_role("region",name="Stanza reading comparison")
        expect(review).to_contain_text("Whole-stanza comparison")
        expect(review).to_contain_text("Stronger rhyme evidence")
        expect(review).to_contain_text("Nothing is changed automatically")
        toggle=review.get_by_role("button",name="Compare all readings")
        details=review.locator("#readingReviewDetails")
        expect(toggle).to_have_attribute("aria-expanded","false")
        expect(details).to_be_hidden()
        toggle.tap()
        expect(details).to_contain_text("Definite exact: 2 (lines 3, 4)")
        expect(toggle).to_have_attribute("aria-expanded","true")
        expect(details).to_be_visible()
        toggle.tap()
        expect(toggle).to_have_attribute("aria-expanded","false")
        expect(details).to_be_hidden()
        expect(page.locator("#readingSound")).to_have_value("")
        expect(page.locator("#readingCount")).to_have_text("")
        expect(page.locator("#pad")).to_have_value(text)
        page.select_option("#readingSound",value='{"norm":"read","phones":"R EH1 D"}')
        expect(page.locator("#scheme")).to_have_text("Scheme ABAA")
        toggle.tap()
        chosen=details.locator("strong").filter(has_text="R EH1 D")
        expect(chosen).to_contain_text(" · chosen")
        toggle.tap()
        page.select_option("#readingSound",value="")
        expect(page.locator("#scheme")).to_have_text("Scheme AABB")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.fill("#pad","I read tonight\nseed")
        expect(review).to_contain_text("internal word")

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_constrained_first_result_ignores_optional_stall(browser, site_url, scope):
    """Measure actual visible result and a post-render frame under 4x CPU.

    The theme remains unavailable until after the observed first paint.
    This is a browser CPU proxy, not physical phone timing.
    """
    page = browser.new_page(service_workers="block", viewport={"width": 320, "height": 740}, has_touch=True)
    page.add_init_script("""(() => {
      window.reviewTasks=[];
      new PerformanceObserver(list=>window.reviewTasks.push(...list.getEntries().map(t=>t.duration)))
        .observe({type:'longtask',buffered:true});
      const wait=setTimeout;
      window.setTimeout=(fn,ms,...args)=>wait(fn,ms===4000?60000:ms,...args);
    })()""")
    cdp = page.context.new_cdp_session(page)
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    held=[]
    page.route("**/data/themes.json", lambda route: held.append(route))
    page.goto(site_url + scope + "?w=forget", wait_until="domcontentloaded")
    expect(page.locator('#results [data-w="regret"]').first).to_be_visible(timeout=45000)
    assert len(held)==1
    metrics=page.evaluate("""async ()=> {
      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
      return {result_frame_ms:performance.now(),long_tasks:window.reviewTasks,
        rows:document.querySelectorAll('#results .w').length,
        themes:Object.keys(soundData().W.themes).length};
    }""")
    assert metrics["rows"]>0 and metrics["themes"]==0
    print("P200 first-result", scope or "primary", json.dumps(metrics), flush=True)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("window.p200SamePage = true")
    held[0].continue_()
    page.unroute("**/data/themes.json")
    page.locator("#themebar .switch").tap()
    expect(page.locator('#theme option[value="love"]')).to_have_count(1)
    assert page.evaluate("window.p200SamePage")
    cdp.detach()
    page.close()

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_offline_pack_manifest_repair_without_reload(browser, site_url, scope):
    page = browser.new_page(viewport={"width":320,"height":740},has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.wait_for_function("navigator.serviceWorker.controller !== null",timeout=30000)
    expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
    pack=page.locator("#pack")
    state=page.locator("#packState")
    prefix="phone-rhymer-" if scope else "rhymer-"
    page.locator("#devicePanel summary").tap()
    expect(pack).to_be_enabled()
    pack.tap()
    expect(state).to_contain_text("Saved for offline",timeout=60000)
    # Preserve filenames, syntax and one valid row but remove all others.
    # A checksum of the manifest itself must be required, not just its rows.
    page.evaluate("""async prefix=>{
      const cache=await caches.open((await caches.keys()).find(k=>new RegExp("^"+prefix+"[0-9a-f]{12}$").test(k)));
      const manifest=await (await cache.match("offline-files.json")).json();
      await cache.put("offline-files.json",new Response(JSON.stringify(manifest.slice(0,1))));
      const r=await cache.match("data/definitions/z.json");
      const bytes=new Uint8Array(await r.arrayBuffer());bytes[0]^=1;
      await cache.put("data/definitions/z.json",new Response(bytes));
      window.p200PackSamePage=true;
      window.p200ExpectedRows=manifest.length;
    }""",prefix)
    page.locator("#q").fill("unsent draft")
    page.context.set_offline(True)
    page.wait_for_function("navigator.onLine === false")
    session=page.context.new_cdp_session(page)
    session.send("Network.enable")
    session.send("Network.clearBrowserCache")
    # Offline emulation must actually block a new, explicitly uncached
    # request. A cached HTTP connection is not proof of pack recovery.
    assert page.evaluate("""async () => {
      try {
        await fetch("offline-files.json?offline-probe="+Date.now(),{cache:"no-store"});
        return false;
      } catch { return true; }
    }""")
    session.detach()
    pack.tap()
    expect(state).to_contain_text("Offline data incomplete",timeout=15000)
    expect(pack).to_be_enabled()
    page.context.set_offline(False)
    page.route("**/offline-files.json",lambda route:route.fulfill(json=[]))
    pack.tap()
    expect(state).to_contain_text("Offline data incomplete",timeout=15000)
    page.unroute("**/offline-files.json")
    pack.tap()
    expect(state).to_contain_text("Saved for offline",timeout=60000)
    page.context.set_offline(True)
    assert page.evaluate("""async prefix=>{
      const cache=await caches.open((await caches.keys()).find(k=>new RegExp("^"+prefix+"[0-9a-f]{12}$").test(k)));
      const rows=await (await cache.match("offline-files.json")).json();
      const checked=await Promise.all(rows.map(async ([path,size,hash])=>{
        const data=await (await cache.match(path)).arrayBuffer();
        const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",data)),x=>x.toString(16).padStart(2,"0")).join("");
        return data.byteLength===size && digest===hash;
      }));
      return window.p200PackSamePage && rows.length===window.p200ExpectedRows && checked.every(Boolean);
    }""",prefix)
    expect(page.locator("#q")).to_have_value("unsent draft")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_offline_pack_manifest_pinned_to_shell_and_worker(site_url, scope):
    import base64, hashlib
    from pathlib import Path
    root=Path(ROOT)/"site"/scope
    manifest=(root/"offline-files.json").read_bytes()
    digest="sha256-"+base64.b64encode(hashlib.sha256(manifest).digest()).decode("ascii")
    assert f'data-pack-integrity="{digest}"' in (root/"index.html").read_text()
    assert digest in (root/"sw.js").read_text()
    rows=json.loads(manifest)
    seen=set()
    for path,size,sha in rows:
        assert path not in seen
        seen.add(path)
        data=(root/path).read_bytes()
        assert len(data)==size and hashlib.sha256(data).hexdigest()==sha,path
    assert len(rows)>=103 and sum(size for _,size,_ in rows)>26_000_000

@pytest.mark.parametrize("scope", ["", "phone/"])
def test_line_helper_theme_failure_never_drops_requested_filter(browser, site_url, scope):
    page=browser.new_page(service_workers="block",viewport={"width":320,"height":740},has_touch=True)
    page.route("**/assoc/q-*.bin",lambda route:route.abort())
    page.goto(site_url+scope+"#line")
    page.evaluate("RHYME_READY")
    page.locator("#themebar .switch").tap()
    page.locator("#theme").select_option("related")
    page.locator("#themeOnly").check()
    prev,cur="I walk alone at night","I search"
    page.fill("#prevLine",prev);page.fill("#curLine",cur)
    page.tap("#lineGo")
    expect(page.locator("#lineStatus")).to_contain_text("Related data unavailable")
    retry=page.get_by_role("button",name="Retry line helper")
    expect(retry).to_be_visible()
    expect(page.locator("#lineOut .sugw")).to_have_count(0)
    assert retry.bounding_box()["height"]>=48
    page.evaluate("window.lineRetryPage=true")
    page.unroute("**/assoc/q-*.bin")
    retry.tap()
    expect(page.locator("#lineOut .sugw").first).to_be_visible(timeout=15000)
    assert page.evaluate("""()=>[...document.querySelectorAll('#lineOut .sugw')].every(b=>b.classList.contains('on')) && window.lineRetryPage""")
    expect(page.locator("#prevLine")).to_have_value(prev)
    expect(page.locator("#curLine")).to_have_value(cur)
    expect(page.locator("#themeOnly")).to_be_checked()
    expect(retry).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_line_helper_optional_related_retry_preserves_draft_and_newer_request(browser, site_url, scope):
    page=browser.new_page(service_workers="block",viewport={"width":360,"height":780},has_touch=True)
    page.add_init_script("""const wait=setTimeout;
      window.setTimeout=(fn,ms,...args)=>wait(fn,ms===30000?3500:ms,...args);""")
    held=[]
    page.route("**/assoc/q-*.bin",lambda route:held.append(route))
    page.goto(site_url+scope+"#line")
    page.evaluate("RHYME_READY")
    page.locator("#themebar .switch").tap()
    page.locator("#theme").select_option("related")
    prev,cur="I walk alone at night","I search"
    page.fill("#prevLine",prev);page.fill("#curLine",cur)
    page.tap("#lineGo")
    retry=page.get_by_role("button",name="Retry line helper")
    for attempt in (1,2):
        expect(retry).to_be_visible(timeout=12000)
        expect(page.locator("#lineStatus")).to_contain_text("Showing sound matches without the optional related ranking")
        expect(page.locator("#lineOut .sugw").first).to_be_visible()
        assert len(held)==attempt
        held[-1].abort()
        if attempt==1:
            page.fill("#curLine","unsent revisions")
            retry.tap()
    page.unroute("**/assoc/q-*.bin")
    retry.tap()
    expect(retry).to_have_count(0)
    expect(page.locator("#lineStatus")).to_contain_text("night")
    expect(page.locator("#curLine")).to_have_value("unsent revisions")
    # A delayed optional response for an older submission cannot overwrite a
    # newer one. Use a different ending whose query shard is not yet loaded.
    held.clear()
    page.route("**/assoc/q-*.bin",lambda route:held.append(route))
    page.fill("#prevLine","A memory I will forget")
    page.fill("#curLine","I search")
    page.tap("#lineGo")
    # The source vocabulary puts night in q-00 and forget in q-02.
    for _ in range(50):
        if held:break
        page.wait_for_timeout(100)
    assert any("/q-02.bin" in req.request.url for req in held)
    page.fill("#prevLine","A different ending in light")
    page.locator("#themebar .switch").tap()
    expect(page.locator("#lineStatus")).to_contain_text("light")
    before=page.locator("#lineStatus").inner_text()
    for req in held:req.continue_()
    page.unroute("**/assoc/q-*.bin")
    page.wait_for_timeout(800)
    expect(page.locator("#lineStatus")).to_have_text(before)
    expect(retry).to_have_count(0)
    page.close()


@pytest.mark.parametrize("scope",["","phone/"])
def test_repeated_related_eviction_under_pressure(browser,site_url,scope):
    page=browser.new_page(viewport={"width":360,"height":780},has_touch=True)
    page.goto(site_url+scope+"?w=night")
    page.evaluate("navigator.serviceWorker.ready.then(r=>r.scope)")
    page.wait_for_function("navigator.serviceWorker.controller!==null")
    expect(page.locator("#status strong")).to_have_text("night",timeout=30000)
    page.select_option("#mode","Related words only")
    words=page.locator("#results .w")
    expect(words.first).to_be_visible(timeout=15000)
    original=words.all_inner_texts()
    prefix="phone-rhymer-" if scope else "rhymer-"
    cdp=page.context.new_cdp_session(page);cdp.send("Network.enable")
    for fault in ("evicted","corrupt","evicted"):
        cdp.send("Memory.simulatePressureNotification",{"level":"critical"})
        affected=page.evaluate("""async ([prefix,fault])=>{
          const cache=await caches.open((await caches.keys()).find(k=>new RegExp("^"+prefix+"[0-9a-f]{12}$").test(k)));
          const requests=(await cache.keys()).filter(r=>r.url.includes('/assoc/q-'));
          if(!requests.length)throw Error("No association data cached");
          for(const req of requests){
            if(fault==="evicted")await cache.delete(req);
            else {
                const bytes=new Uint8Array(await (await cache.match(req)).arrayBuffer());
                bytes[0]^=1;await cache.put(req,new Response(bytes));
            }
          }
          return requests.length;
        }""",[prefix,fault])
        assert affected>0
        cdp.send("Network.clearBrowserCache")
        page.context.set_offline(True);page.reload()
        expect(page.locator("#empty")).to_contain_text("could not load",timeout=30000)
        expect(words).to_have_count(0)
        page.evaluate("window.repeatRecovery=true")
        page.locator("#q").fill("draft not submitted")
        page.context.set_offline(False)
        page.get_by_role("button",name="Retry search").tap()
        expect(words.first).to_be_visible(timeout=15000)
        assert words.all_inner_texts()==original
        expect(page.locator("#q")).to_have_value("draft not submitted")
        assert page.evaluate("window.repeatRecovery")
        page.context.set_offline(True);page.reload()
        expect(words.first).to_be_visible(timeout=30000)
        assert words.all_inner_texts()==original
        page.context.set_offline(False)
    cdp.detach();page.close()


@pytest.mark.parametrize("scope",["","phone/"])
@pytest.mark.parametrize("theme",["love","related"])
def test_static_line_helper_required_theme_api(browser,site_url,scope,theme,engine):
    page=browser.new_page(service_workers="block")
    page.goto(site_url+scope)
    actual=page.evaluate("""async theme=>{
        const response=await fetch('api/line?'+new URLSearchParams({
          prev:'I walk alone at night',line:'I search',theme,theme_only:'1'}));
        if(!response.ok)throw Error('HTTP '+response.status);
        return response.json();
    }""",theme)
    expected=engine.line_help("I walk alone at night","I search",theme=theme,theme_only=True)
    rows=[row for tier in actual["suggestions"].values() for row in tier]
    assert rows and all(row["themed"] for row in rows)
    # Preview may rank some identical matches differently; strict membership
    # and verified theme labels may not differ.
    assert {x["word"] for x in rows}=={x["word"] for tier in expected["suggestions"].values() for x in tier}
    assert actual["theme"]==theme
    page.close()


@pytest.mark.parametrize("scope",["","phone/"])
def test_direct_rhyme_api_reports_optional_and_required_theme_failures(browser,site_url,scope):
    page=browser.new_page(service_workers="block")
    page.route("**/assoc/q-*.bin",lambda route:route.abort())
    page.goto(site_url+scope)
    page.evaluate("RHYME_READY")
    cases=page.evaluate("""async ()=>{
      const urls=['api/rhymes?word=night&theme=related&limit=20',
        'api/rhymes?word=night&theme=related&theme_only=1&limit=20','api/related?word=night'];
      const replies=[];
      for(const url of urls){const r=await fetch(url);replies.push([r.status,await r.json()]);}
      return replies;
    }""")
    assert cases[0][0]==200 and cases[0][1]["related_unavailable"] is True
    assert cases[0][1]["perfect"]
    assert all(status==503 and "Related data unavailable" in result["error"] for status,result in cases[1:])
    page.unroute("**/assoc/q-*.bin")
    result=page.evaluate("""async ()=>{
      const r=await fetch('api/rhymes?word=night&theme=related&theme_only=1&limit=20');
      return [r.status,await r.json()];
    }""")
    assert result[0]==200 and not result[1].get("related_unavailable")
    rows=result[1]["perfect"]+result[1]["near"]+result[1]["slant"]
    assert rows and all(row["themed"] for row in rows)
    page.close()


@pytest.mark.parametrize("scope",["","phone/"])
def test_common_generated_review_cohort_offline(browser,site_url,scope):
    from pathlib import Path
    cohort=json.loads((Path(ROOT)/"docs/generated-reading-cohort-p202.json").read_text())["cohort"]
    audit=json.loads((Path(ROOT)/"docs/generated-reading-audit-p202.json").read_text())["records"]
    deltas=json.loads((Path(ROOT)/"docs/generated-reading-p252-delta.json").read_text())
    compound_deltas=json.loads((Path(ROOT)/"docs/generated-reading-p262-delta.json").read_text())
    assert [r["word"] for r in compound_deltas]==["quran"]
    loanword_deltas=json.loads((Path(ROOT)/"docs/generated-reading-p267-delta.json").read_text())
    assert [r["word"] for r in loanword_deltas]==["quran"]
    omission_deltas=json.loads((Path(ROOT)/"docs/generated-reading-p318-delta.json").read_text())
    assert {r["word"] for r in omission_deltas}=={"ncaa","ucla"}
    grammar_deltas=json.loads((Path(ROOT)/"docs/generated-reading-p327-delta.json").read_text())
    assert [r["word"] for r in grammar_deltas]==["quran"]
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=mix")
        expect(page.locator("#status strong")).to_have_text("mix",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        outcome=page.evaluate("""async ([cohort,audit,deltas,compoundDeltas,loanwordDeltas,omissionDeltas,grammarDeltas])=>{
          const {W,verifiedResultWord}=soundData();
          const byWord=new Map(audit.map(row=>[row.word,row]));
          const byDelta=new Map(deltas.map(row=>[row.word,row]));
          const byCompoundDelta=new Map(compoundDeltas.map(row=>[row.word,row]));
          const byLoanwordDelta=new Map(loanwordDeltas.map(row=>[row.word,row]));
          const byOmissionDelta=new Map(omissionDeltas.map(row=>[row.word,row]));
          const byGrammarDelta=new Map(grammarDeltas.map(row=>[row.word,row]));
          let admitted=0,alias=0,withheld=0,receiver=0;
          for(const row of cohort){
            const w=row.word,record=byWord.get(w),info=W.info.get(w);
            if(info.conf!==record.after_confidence || verifiedResultWord(w)!==record.verified_result_eligible ||
                JSON.stringify(info.prons.map(p=>p.join(" ")))!==JSON.stringify(record.after_phones))
              throw Error("Index differs "+w);
            const response=await fetch("api/rhymes?"+new URLSearchParams({word:w,verified_words:"1",limit:"1"}));
            const exact=await response.json();
            let expected=record.after_verified_exact_query_count;
            const delta=byDelta.get(w);
            if(delta){
              if(delta.before!==expected||delta.added.join()!=="beignet"||delta.removed.length)throw Error("Unexpected delta "+w);
              expected=delta.after;
              const all=await(await fetch("api/rhymes?"+new URLSearchParams({word:w,verified_words:"1",limit:"5000"}))).json();
              if(!all.perfect.some(row=>row.word==="beignet"))throw Error("Missing reviewed addition "+w);
            }
            const cd=byCompoundDelta.get(w);
            if(cd){
              if(cd.before!==expected||cd.added.join()!=="head-on"||cd.removed.length)throw Error("Unexpected compound delta "+w);
              expected=cd.after;
              const all=await(await fetch("api/rhymes?"+new URLSearchParams({word:w,verified_words:"1",limit:"5000"}))).json();
              if(!all.perfect.some(row=>row.word==="head-on"))throw Error("Missing reviewed compound "+w);
            }
            const ld=byLoanwordDelta.get(w);
            if(ld){
              if(ld.before!==expected||ld.added.join()!=="balagan"||ld.removed.length)throw Error("Unexpected loanword delta "+w);
              expected=ld.after;
              const all=await(await fetch("api/rhymes?"+new URLSearchParams({word:w,verified_words:"1",limit:"5000"}))).json();
              if(!all.perfect.some(row=>row.word==="balagan"))throw Error("Missing reviewed loanword "+w);
            }
            const od=byOmissionDelta.get(w);
            if(od){
              if(od.before!==expected||od.added.join()!=="piquet"||od.removed.length)throw Error("Unexpected P318 delta "+w);
              expected=od.after;
              const all=await(await fetch("api/rhymes?"+new URLSearchParams({word:w,verified_words:"1",limit:"5000"}))).json();
              if(!all.perfect.some(row=>row.word==="piquet"))throw Error("Missing reviewed piquet "+w);
            }
            const gd=byGrammarDelta.get(w);
            if(gd){
              if(gd.before!==expected||gd.added.join()!=="upon"||gd.removed.length)throw Error("Unexpected P327 delta "+w);
              expected=gd.after;
              const all=await(await fetch("api/rhymes?"+new URLSearchParams({word:w,verified_words:"1",limit:"5000"}))).json();
              if(!all.perfect.some(row=>row.word==="upon"))throw Error("Missing reviewed upon "+w);
            }
            if(exact.perfect_total!==expected)throw Error("Verified query differs "+w);
            if(row.decision==="admit_source_reviewed"){
              const q=await SoundSearch.run(w,{kind:"Words",range:0});
              if(q.estimated||q.missing.length||!q.variants.some(p=>p.join(" ")===row.source_recorded_phones[0]))
                 throw Error("Search did not use source reading "+w);
              if(W.lex.reviewedWords.get(w).url!==row.source)throw Error("Missing source "+w);
              const r=await fetch("api/suggest?"+new URLSearchParams({q:w,verified_words:"1",limit:"100"}));
              if(!(await r.json()).suggestions.includes(w))throw Error("No verified autocomplete "+w);
              if(record.verified_receiver_query){
                const reciprocal=await(await fetch("api/rhymes?"+new URLSearchParams({word:record.verified_receiver_query,verified_words:"1",limit:"5000"}))).json();
                if(!reciprocal.perfect.some(item=>item.word===w))throw Error("Lost reciprocal strict source match "+w);
                receiver++;
              }
              admitted++;
            }else if(row.decision==="retain_input_alias"){
              if(W.lex.aliases.get(w)!==row.existing_alias||verifiedResultWord(w)||exact.confidence==="g2p")
                throw Error("Alias damage "+w);
              alias++;
            }else{
              if(verifiedResultWord(w)||info.conf!=="g2p"||exact.perfect_total!==0)throw Error("Promoted uncertain item "+w);
              withheld++;
            }
          }
          const word="remix",readings=W.info.get(word).prons.map(p=>p.join(" "));
          const noun=await SoundSearch.run(word,{kind:"Words",range:0,pron:String(readings.indexOf("R IY1 M IH0 K S"))});
          const verb=await SoundSearch.run(word,{kind:"Words",range:0,pron:String(readings.indexOf("R IY2 M IH1 K S"))});
          if(noun.rows.some(r=>r.word==="six"&&r.strength===100)||!verb.rows.some(r=>r.word==="six"&&r.strength===100))
            throw Error("Incorrect noun/verb remix stress");
          for(const w of ["nigga","niggas","nigger","niggers"])if(!SoundSearch.hasProfanity(w))throw Error("Clean filter failed");
          for(const w of ["snigger","niggardly","class"])if(SoundSearch.hasProfanity(w))throw Error("False substring ban");
          const text=cohort.map(row=>row.word).join("\\n");
          const analysis=await(await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json();
          if(analysis.lines.map(line=>line.text).join("\\n")!==text)throw Error("Changed original lyrics");
          return {admitted,alias,withheld,receiver};
        }""",[cohort,audit,deltas,compound_deltas,loanword_deltas,omission_deltas,grammar_deltas])
        assert outcome=={"admitted":36,"alias":13,"withheld":8,"receiver":25}
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

@pytest.mark.parametrize("scope",["","phone/"])
def test_remix_source_detail_and_explicit_stress_choice(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=six")
        row=page.locator('#results [data-w="remix"]').first
        expect(row).to_be_visible(timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        row.tap()
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("modified version of a recording")
        expect(box.get_by_role("link",name=re.compile("Cambridge Dictionary"))).to_have_attribute("href","https://dictionary.cambridge.org/us/dictionary/english/remix")
        page.locator("#q").fill("remix")
        page.locator("#q").press("Enter")
        expect(page.locator("#status strong")).to_have_text("remix")
        expect(page.locator("#pron option").filter(has_text="Noun · first-syllable stress")).to_have_count(1)
        expect(page.locator("#pron option").filter(has_text="Verb · final-syllable stress")).to_have_count(1)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_review_partial_compound_boundaries_offline(browser, site_url, scope):
    from pathlib import Path
    import json
    ledger = json.loads((Path(__file__).resolve().parents[1] / "docs/compound-boundary-review-p203.json").read_text())
    index = int(bool(scope))
    baseline = ledger["baseline_formats"][index]["rows"]
    expected = ledger["verified_formats"][index]["rows"]
    page = browser.new_page(viewport={"width": 320, "height": 740}, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
    page.context.set_offline(True)
    page.evaluate("""async ({baseline,expected})=>{
      const compact=x=>x?{strength:x.strength,type:x.type,score:x.score,m:x.m,
        cross:x.crossWord??null,mosaic:x.mosaic??null,
        partialCross:x.partialCrossWord??null,partialMosaic:x.partialMosaic??null,
        uncertain:x.uncertainBoundary??null,query:x.original.join(" "),
        candidate:x.raw.join(" "),finalStart:x.record.finalStart??null}:null;
      for(let i=0;i<expected.length;i++){
        const e=expected[i], old=baseline[i], opts={kind:"My lyric lines",lyrics:e.c,range:100,readAs:e.readAs||undefined};
        const lookup=async extra=>compact((await SoundSearch.run(e.q,{...opts,...extra})).rows.find(x=>x.word===e.c));
        const actual=await lookup({});
        const eq=(a,b,label)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(e.q+"/"+e.c+" "+label+" "+JSON.stringify(a)+" != "+JSON.stringify(b));};
        eq(actual,e.base,"base");
        if(actual)for(const key of ["score","strength","m","query","candidate"])eq(actual[key],old.base[key],key);
        eq(await lookup({range:0}),e.strict,"strict");
        for(const cls of ["Compound","Cross-word","Mosaic","Stress shift","Secondary stress","Family","Identical"])
          eq(await lookup({classification:cls}),e.filters[cls]||null,cls);
        if(actual?.strength<100&&(actual.partialCross||actual.partialMosaic)){
          if(actual.cross||actual.mosaic||e.filters.Compound||e.strict)throw Error("Partial promoted to strict");
        }
      }
    }""", {"baseline":baseline, "expected":expected})
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_partial_compound_detail_and_filter_offline(browser, site_url, scope):
    page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
    page.context.set_offline(True)
    page.tap("#t-pad")
    page.locator("#pad").fill("sometime")
    page.tap("#t-rhymes")
    page.tap("#filters summary")
    page.select_option("#kind", "My lyric lines")
    page.locator("#range").press("End")
    page.fill("#q", "some time")
    page.press("#q", "Enter")
    expect(page.locator("#status strong")).to_have_text("some time")
    row=page.locator('#results .w[data-w="sometime"]')
    row.tap(timeout=10000)
    expect(page.locator("#results .info").first).to_contain_text("Partial boundary overlap")
    expect(page.locator("#results .info").first).to_contain_text("not a strict compound rhyme")
    page.select_option("#classification", "Compound")
    expect(row).to_have_count(0)
    page.select_option("#classification", index=0)
    page.locator("#range").press("Home")
    expect(row).to_have_count(0)
    expect(page.locator("#pad")).to_have_value("sometime")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_review_selected_stress_labels_offline(browser, site_url, scope):
    from pathlib import Path
    import json
    ledger=json.loads((Path(__file__).resolve().parents[1]/"docs/stress-label-review-p204.json").read_text())
    expected=ledger["verified"][int(bool(scope))]["rows"]
    page=browser.new_page(viewport={"width":320,"height":780},has_touch=True)
    page.goto(site_url+scope+"?w=forget")
    expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
    page.context.set_offline(True)
    page.evaluate("""async expected=>{
      const {strip}=soundData();
      for(const e of expected) {
        const r=await SoundSearch.run(e.q,{kind:"My lyric lines",lyrics:e.c,range:100,...e.opts});
        const x=r.rows.find(x=>x.word===e.c);
        const base=x?{strength:x.strength,type:x.type,score:x.score,query:x.original.join(" "),result:x.raw.join(" "),
          adjustedQuery:x.adjustedQuery.join(" "),adjustedResult:x.adjustedWord.join(" "),
          queryStress:SoundSearch.stress(x.original),resultStress:SoundSearch.stress(x.raw),reduced:!!x.reducedShift,
          emphasized:!!x.emphasized,detail:StressReview.detail(x,strip),emphasis:StressReview.emphasis(x)}:null;
        const actual={q:e.q,c:e.c,opts:e.opts,base,variant:r.variants?.map(p=>p.join(" "))||null,performance:r.activePerformance?.label||null};
        if(JSON.stringify(actual)!==JSON.stringify(e))throw Error(JSON.stringify({expected:e,actual}));
        if(x?.strength===100&&(base.detail||base.emphasis))throw Error("False performance hint on strict result");
      }
    }""",expected)
    page.tap("#t-pad")
    page.locator("#pad").fill("internet")
    page.tap("#t-rhymes")
    page.tap("#filters summary")
    page.select_option("#kind","My lyric lines")
    page.locator("#range").press("End")
    page.locator('#results .w[data-w="internet"]').tap(timeout=10000)
    info=page.locator("#results .info").first
    expect(info).to_contain_text("EH: search primary, result secondary")
    expect(info).to_contain_text("not a confirmed performed rhyme")
    page.select_option("#classification","Perfect")
    expect(page.locator('#results .w[data-w="internet"]')).to_have_count(0)
    page.select_option("#classification","")
    page.locator("#emphasize").set_checked(True)
    page.locator('#results .w[data-w="internet"]').tap(timeout=10000)
    expect(info).to_contain_text("Stress the last syllable of this result")
    expect(info).to_contain_text("94/100")
    page.locator("#range").press("Home")
    expect(page.locator('#results .w[data-w="internet"]')).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_contextual_and_masked_suggestion_filter_offline(browser, site_url, scope):
    from pathlib import Path
    import json
    ledger=json.loads((Path(__file__).resolve().parents[1]/"docs/suggestion-language-review-p205.json").read_text())
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=luck")
        expect(page.locator("#status strong")).to_have_text("luck",timeout=30000)
        context.set_offline(True)
        page.evaluate("""expected=>{
            for(const [group,items] of Object.entries(expected))
              for(const {text,hidden} of items)
                if(SoundSearch.hasProfanity(text)!==hidden)throw Error(group+"/"+text);
        }""",ledger["expected"])
        page.tap("#filters summary")
        clean=page.locator("#clean")
        expect(clean).not_to_be_checked()
        query=page.locator("#q")
        query.fill("dic")
        expect(page.locator('#sug [data-w="dictionary"]')).to_be_visible()
        expect(page.locator('#sug [data-w="dick"]')).to_be_visible()
        query.press("Escape")
        clean.check()
        expect(page.get_by_text("Word-based preference:",exact=False)).to_be_visible()
        query.fill("dic")
        expect(page.locator('#sug [data-w="dictionary"]')).to_be_visible()
        expect(page.locator('#sug [data-w="dick"]')).to_have_count(0)
        query.press("Escape")
        page.tap("#t-pad")
        draft="[Verse]\nI say f*ck when out of luck\nA shitake mushroom\nA bloody wound"
        page.locator("#pad").fill(draft)
        page.tap("#t-line")
        page.fill("#prevLine","luck")
        page.fill("#curLine","")
        page.tap("#lineGo")
        expect(page.locator('#lineOut [data-w="duck"]')).to_be_visible()
        expect(page.locator('#lineOut [data-w="fuck"]')).to_have_count(0)
        page.tap("#t-rhymes")
        if not page.locator("#filters").evaluate("el=>el.open"):
            page.tap("#filters summary")
        clean.uncheck()
        page.tap("#t-line")
        expect(page.locator('#lineOut [data-w="fuck"]')).to_be_visible()
        expect(page.locator("#pad")).to_have_value(draft)
        expect(page.locator("#prevLine")).to_have_value("luck")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_masked_ai_candidates_restore_without_request(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        calls=[]
        masked="I said f*ck and now I'm stuck"
        regional="Bloody hell I had no luck"
        neutral="I watch a little duck"
        neutral_context="The bloody wound left me stuck"
        replies=[[masked,regional.replace("luck","duck"),neutral,neutral_context],
                 [masked, "I saw sh!t and now I'm stuck"]]
        def mock_worker(route):
            if route.request.method=="OPTIONS":
                return route.fulfill(status=204,headers={"Access-Control-Allow-Origin":"*",
                    "Access-Control-Allow-Methods":"POST","Access-Control-Allow-Headers":"Content-Type"})
            assert route.request.method=="POST"
            calls.append(json.loads(route.request.post_data))
            return route.fulfill(status=200,content_type="application/json",
                headers={"Access-Control-Allow-Origin":"*"},
                body=json.dumps({"lines":replies[min(len(calls)-1,1)],"model":"synthetic-fixture"}))
        page.route("https://rhymer-ai.mock.invalid/**",mock_worker)
        page.goto(site_url+scope+"?w=luck")
        expect(page.locator("#status strong")).to_have_text("luck",timeout=30000)
        assert page.evaluate("window.RHYMER_AI_BASE")== "https://rhymer-ai.mock.invalid/"
        page.tap("#filters summary")
        clean=page.locator("#clean")
        clean.check()
        page.tap("#t-pad")
        draft="[Verse]\nI wrote f*ck and sh!t\nI was completely out of luck"
        pad=page.locator("#pad")
        pad.fill(draft)
        page.tap("#t-line")
        prev="I was completely out of luck"
        page.fill("#prevLine",prev)
        page.tap("#aiGo")
        ai=page.locator("#aiLine")
        expect(ai).to_have_attribute("data-state","done",timeout=30000)
        expect(ai.locator(".ail").filter(has_text=neutral)).to_be_visible()
        expect(ai.locator(".ail").filter(has_text=neutral_context)).to_be_visible()
        expect(ai.locator(".ail").filter(has_text=masked)).not_to_be_visible()
        expect(ai.locator(".ail").filter(has_text="Bloody hell")).not_to_be_visible()
        expect(ai).to_contain_text("hidden by word filter")
        assert len(calls)==1
        page.tap("#t-rhymes")
        if not page.locator("#filters").evaluate("el=>el.open"):page.tap("#filters summary")
        clean.uncheck()
        page.tap("#t-line")
        expect(ai.locator(".ail").filter(has_text=masked)).to_be_visible()
        expect(ai.locator(".ail").filter(has_text="Bloody hell")).to_be_visible()
        assert len(calls)==1
        expect(page.locator("#prevLine")).to_have_value(prev)
        page.tap("#t-rhymes")
        if not page.locator("#filters").evaluate("el=>el.open"):page.tap("#filters summary")
        clean.check()
        page.tap("#t-pad")
        pad.evaluate("el=>el.setSelectionRange(el.value.length,el.value.length)")
        page.tap("#padAI")
        pad_ai=page.locator("#aiPad")
        expect(pad_ai).to_have_attribute("data-state","done",timeout=30000)
        expect(pad_ai).to_contain_text("hidden by word filter")
        expect(pad_ai.locator(".ail:not([hidden])")).to_have_count(0)
        expect(pad_ai.locator(".aistatus")).to_contain_text("Showing 0 from 2 returned AI candidates · no visible ranking scores")
        assert len(calls)==2
        expect(pad).to_have_value(draft)
        page.tap("#t-rhymes")
        if not page.locator("#filters").evaluate("el=>el.open"):page.tap("#filters summary")
        clean.uncheck()
        page.tap("#t-pad")
        expect(pad_ai.locator(".ail").filter(has_text=masked)).to_be_visible()
        expect(pad_ai.locator(".ail").filter(has_text="sh!t")).to_be_visible()
        assert len(calls)==2
        expect(pad).to_have_value(draft)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("width",[320,360,412])
def test_pwa_local_manifest_and_offline_start_urls(browser,site_url,width):
    """Local eligibility diagnostics, not an OS-level install claim."""
    from urllib.parse import urljoin
    with browser.new_context(viewport={"width":width,"height":780},is_mobile=True,has_touch=True) as context:
        for scope in ("","phone/"):
            base=site_url+scope
            page=context.new_page()
            page.goto(base)
            page.evaluate("window.RHYME_READY")
            page.evaluate("navigator.serviceWorker.ready")
            page.reload()
            page.wait_for_function("!!navigator.serviceWorker.controller")
            report=context.new_cdp_session(page).send("Page.getAppManifest")
            assert report["errors"]==[]
            parsed=report["manifest"]
            assert parsed["id"]==urljoin(base,"/words-that-kind-of-sound-similar-test" if scope else "/")
            assert parsed["scope"]==parsed["startUrl"]==base
            assert parsed["display"]=="kStandalone"
            result=page.evaluate("""async()=>{const manifest=(await (await fetch('manifest.webmanifest')).json());
              const icons=[];
              for(const i of manifest.icons){const response=await fetch(i.src);
                const image=await createImageBitmap(await response.blob());
                icons.push({size:image.width+'x'+image.height,purpose:i.purpose,status:response.status});
                image.close();}
              return {secure:isSecureContext,controller:navigator.serviceWorker.controller.scriptURL,
                icons,scope:(await navigator.serviceWorker.getRegistration()).scope};
            }""")
            assert result["secure"] and result["scope"]==base
            assert result["controller"]==urljoin(base,"sw.js")
            assert {(x["size"],x["purpose"],x["status"]) for x in result["icons"]}=={
                ("192x192","any",200),("512x512","any",200),
                ("192x192","maskable",200),("512x512","maskable",200)}
            page.close()
        context.set_offline(True)
        for scope in ("","phone/"):
            page=context.new_page()
            page.goto(site_url+scope)
            page.evaluate("window.RHYME_READY")
            page.fill("#q","forget")
            page.press("#q","Enter")
            expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
            expect(page.locator('#results [data-w="regret"]')).to_be_visible()
            assert page.evaluate("!!navigator.serviceWorker.controller")
            page.close()


@pytest.fixture
def isolated_core_site(site_url, tmp_path, scope):
    """Serve independent mutable upgrade fixtures; shared build stays immutable."""
    from pathlib import Path
    import shutil
    source=Path(ROOT)/"site"/scope
    directory=tmp_path/"rhyme-app"/scope
    directory.mkdir(parents=True)
    for path in source.iterdir():
        if path.name in ("sw.js","app.css"):
            shutil.copy2(path,directory/path.name)
        else:
            (directory/path.name).symlink_to(path.resolve(),target_is_directory=path.is_dir())
    class NoConditional(SimpleHTTPRequestHandler):
        def log_message(self,*_): pass
        def send_head(self):
            # Same-second fixture edits must not produce a stale 304.
            for header in ("If-Modified-Since","If-None-Match"):
                if header in self.headers: del self.headers[header]
            return super().send_head()
        def end_headers(self):
            self.send_header("Cache-Control","no-store")
            super().end_headers()
    server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(NoConditional,directory=str(tmp_path)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/rhyme-app/"+scope,directory
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_verified_core_upgrade_repairs_corrupted_shards(browser, isolated_core_site, scope):
    import hashlib
    from pathlib import Path
    base,directory=isolated_core_site
    sw=directory/"sw.js"
    original=sw.read_text()
    version=original.split('const VERSION = "')[1].split('"')[0]
    prefix="phone-rhymer-" if scope else "rhymer-"
    core=[*(f"data/words-{i}.json" for i in range(8)), "app.js", "app.css", "manifest.webmanifest"]
    expected={path:hashlib.sha256((directory/path).read_bytes()).hexdigest() for path in core}
    with browser.new_context(viewport={"width":360,"height":800}) as context:
        page=context.new_page()
        page.goto(base+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.evaluate("navigator.serviceWorker.ready")
        page.reload()
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.evaluate("""async name=>{
            const c=await caches.open(name);
            const bad="data/words-0.json",old=await c.match(bad);
            const bytes=new Uint8Array(await old.arrayBuffer());
            bytes[0]^=1;
            await c.put(bad,new Response(bytes,{headers:{"Content-Type":"application/json"}}));
            await c.delete("data/words-1.json");
            const script=new Uint8Array(await (await c.match("app.js")).arrayBuffer());
            script[0]^=1;await c.put("app.js",new Response(script,{headers:{"Content-Type":"text/javascript"}}));
            await c.delete("app.css");
            // A same-named cache in a different scope must not qualify.
            const other=await caches.open("rhymer-unrelated-core-fixture");
            await other.put("/other/offline-files.json",new Response("[]"));
            await other.put("/other/data/words-2.json",new Response("wrong"));
        }""",prefix+version)
        next_version="p207-core-test"
        try:
            sw.write_text(original.replace('const VERSION = "'+version+'"','const VERSION = "'+next_version+'"'))
            page.evaluate("navigator.serviceWorker.getRegistration().then(r=>r.update())")
            page.evaluate("""async ([old,next,ver])=>{
                const deadline=Date.now()+60000;
                while(Date.now()<deadline){
                    const keys=await caches.keys();
                    if(keys.includes(next)&&!keys.includes(old)){
                        const current=await new Promise(resolve=>{
                            const messenger=navigator.serviceWorker;
                            const timer=setTimeout(()=>{messenger.removeEventListener("message",done);resolve(null)},500);
                            function done(e){if(e.data?.version){clearTimeout(timer);messenger.removeEventListener("message",done);resolve(e.data.version)}}
                            messenger.addEventListener("message",done);
                            messenger.controller?.postMessage("version");
                        });
                        if(current===ver&&(await (await caches.open(next)).keys()).length>=36)return true;
                    }
                    await new Promise(r=>setTimeout(r,200));
                }
                throw Error("Worker/cache did not activate: "+JSON.stringify(await caches.keys()));
            }""",[prefix+version,prefix+next_version,next_version])
            report=page.evaluate("""async ({name,paths})=>{
                const c=await caches.open(name), hashes={};
                for(const path of paths){
                  const r=await c.match(path);
                  if(!r?.ok)throw Error("missing "+path+" keys="+JSON.stringify((await c.keys()).map(r=>r.url))+" status="+r?.status);
                  const sha=await crypto.subtle.digest("SHA-256",await r.arrayBuffer());
                  hashes[path]=Array.from(new Uint8Array(sha),i=>i.toString(16).padStart(2,"0")).join("");
                }
                return {hashes,unrelated:await caches.has("rhymer-unrelated-core-fixture")};
            }""",{"name":prefix+next_version,"paths":list(expected)})
            assert report["hashes"]==expected and report["unrelated"]
            context.set_offline(True)
            page.goto(base+"?w=forget")
            expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
            expect(page.locator('#results [data-w="regret"]')).to_be_visible()
        finally:
            sw.write_text(original)


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_core_upgrade_downloads_new_digest(browser,isolated_core_site,scope):
    import hashlib,base64
    from pathlib import Path
    base,directory=isolated_core_site
    sw=directory/"sw.js"; original=sw.read_text()
    css=directory/"app.css"; before=css.read_bytes()
    after=before+b"\n/* isolated changed asset acceptance fixture */\n"
    sri=lambda x:"sha256-"+base64.b64encode(hashlib.sha256(x).digest()).decode("ascii")
    assert sri(before) in original
    version=original.split('const VERSION = "')[1].split('"')[0]
    prefix="phone-rhymer-" if scope else "rhymer-"
    next_version="p207-changed-core"
    with browser.new_context(viewport={"width":360,"height":800}) as context:
        page=context.new_page()
        page.goto(base+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.evaluate("navigator.serviceWorker.ready")
        page.reload()
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        try:
            css.write_bytes(after)
            sw.write_text(original.replace('const VERSION = "'+version+'"','const VERSION = "'+next_version+'"').replace(sri(before),sri(after)))
            page.evaluate("navigator.serviceWorker.getRegistration().then(r=>r.update())")
            digest=page.evaluate("""async ([old,next])=>{
                const deadline=Date.now()+60000;
                while(Date.now()<deadline){
                    const keys=await caches.keys();
                    if(keys.includes(next)&&!keys.includes(old)){
                        const c=await caches.open(next),r=await c.match("app.css");
                        if(r?.ok){
                            const d=await crypto.subtle.digest("SHA-256",await r.arrayBuffer());
                            return Array.from(new Uint8Array(d),x=>x.toString(16).padStart(2,"0")).join("");
                        }
                    }
                    await new Promise(r=>setTimeout(r,200));
                }
                throw Error("Changed core cache did not activate");
            }""",[prefix+version,prefix+next_version])
            assert digest==hashlib.sha256(after).hexdigest()
            context.set_offline(True)
            page.goto(base+"?w=forget")
            expect(page.locator('#results [data-w="regret"]')).to_be_visible(timeout=30000)
        finally:
            css.write_bytes(before);sw.write_text(original)


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_slow_link_transfer_deadlines_are_adaptive_and_bounded(browser, site_url, scope):
    page = browser.new_page(service_workers="block")
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
    values = page.evaluate("""() => {
      const test = (type,downlink) => {
        Object.defineProperty(navigator,"connection",{configurable:true,value:{effectiveType:type,downlink}});
        return [deviceHealth.transferTimeout(5000,2000000),deviceHealth.transferTimeout(30000,10000000)];
      };
      return {
        fast:test("4g",10), unknown:test(undefined,undefined),
        slow:test("4g",.5), threeG:test("3g",undefined),
        capped:test("slow-2g",.01)
      };
    }""")
    assert values["fast"] == values["unknown"] == [5000, 30000]
    assert values["slow"] == [58000, 250000]
    assert values["threeG"] == [44286, 181429]
    assert values["capped"] == [300000, 300000]
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_slow_association_deadline_includes_concurrent_batch_and_install(browser, site_url, scope):
    page = browser.new_page(service_workers="block")
    page.goto(site_url + scope + "?w=forget")
    expect(page.locator("#status strong")).to_have_text("forget", timeout=30000)
    evidence = page.evaluate("""async () => {
      const manifest=await (await fetch("data/manifest.json")).json();
      const core=Object.entries(manifest.bytes).reduce((sum,[path,size])=>
        sum+(/^data\\/(words-\\d+|lex|themes|expressions)\\.json$/.test(path)?size:0),0);
      Object.defineProperty(navigator,"connection",{configurable:true,value:{effectiveType:"4g",downlink:.5}});
      window.SW_REG={installing:{}};
      const calls=[],original=deviceHealth.transferTimeout;
      deviceHealth.transferTimeout=(normal,bytes)=>{
        calls.push({normal,bytes,deadline:original(normal,bytes)});
        return original(normal,bytes);
      };
      const result=await SoundSearch.run("forget",{mode:"Related words only",kind:"Words"});
      const assets=performance.getEntriesByType("resource").map(r=>new URL(r.name).pathname)
        .filter(path=>/data\\/assoc\\/[qgp]-/.test(path));
      const paths=[...new Set(assets.map(path=>path.slice(path.indexOf("data/assoc/"))))];
      const batch=paths.reduce((total,path)=>total+manifest.bytes[path],0);
      return {core,batch,paths,calls,rows:result.rows.length};
    }""")
    assert evidence["rows"] > 0
    assert len(evidence["paths"]) >= 3 and evidence["batch"] > 0
    calls = evidence["calls"]
    assert len(calls) >= 4
    assert all(call["bytes"] >= evidence["core"] + evidence["batch"] for call in calls[1:])
    assert all(5000 < call["deadline"] <= 300000 for call in calls)
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("width", [320, 360, 412])
def test_saved_word_direct_search_no_intermediate_screen(browser, site_url, scope, width):
    with browser.new_context(viewport={"width":width,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.locator('#results .star[data-save="regret"]').first.tap()
        page.tap("#t-pad")
        draft="Never sacrifice the original line"
        page.fill("#pad",draft)
        page.evaluate("bankToggle('unforgettable','word')")
        page.locator("#padBankBox summary").tap()
        bank=page.locator("#padBank")
        long=bank.get_by_role("button",name="Find rhymes for unforgettable",exact=True)
        expect(long).to_be_visible()
        assert long.evaluate("""el => el.scrollWidth <= el.clientWidth + 1 &&
          getComputedStyle(el).whiteSpace !== 'nowrap' &&
          getComputedStyle(el).textOverflow !== 'ellipsis'""")
        assert bank.locator(".bank-actions button").evaluate_all("els=>els.every(e=>e.getBoundingClientRect().height>=44)")
        saved=bank.get_by_role("button",name="Find rhymes for regret",exact=True)
        expect(saved).to_be_visible()
        assert saved.bounding_box()["height"]>=44
        history_before=page.evaluate("history.length")
        saved.tap()
        expect(page.locator("body")).to_have_attribute("data-tab","rhymes")
        expect(page.locator("#status strong")).to_have_text("regret",timeout=30000)
        assert page.evaluate("history.length")==history_before+1
        assert page.evaluate("document.querySelectorAll('[role=tabpanel]:not([hidden])').length")==1
        page.go_back()
        expect(page.locator("body")).to_have_attribute("data-tab","pad")
        expect(page.locator("#pad")).to_have_value(draft)
        expect(page.locator("#q")).to_have_value("forget")
        page.go_forward()
        expect(page.locator("body")).to_have_attribute("data-tab","rhymes")
        expect(page.locator("#status strong")).to_have_text("regret",timeout=30000)
        if not page.locator("#bankBox").evaluate("el=>el.open"):
            page.tap("#bankBox summary")
        history_before=page.evaluate("history.length")
        page.locator("#bankList").get_by_role("button",name="Find rhymes for regret",exact=True).tap()
        expect(page.locator("#status strong")).to_have_text("regret",timeout=30000)
        assert not page.locator("#bankBox").evaluate("el=>el.open")
        assert page.evaluate("history.length")==history_before
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_direct_draft_and_private_saved_line_navigation(browser, site_url, scope):
    line="A private lyric ends in light"
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=night")
        expect(page.locator("#status strong")).to_have_text("night",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.tap("#t-pad")
        page.fill("#pad",line)
        end=page.locator("#padLines .endw").first
        expect(end).to_have_text("light")
        prior=page.evaluate("history.length")
        end.tap()
        expect(page.locator("body")).to_have_attribute("data-tab","rhymes")
        expect(page.locator("#status strong")).to_have_text("light")
        assert page.evaluate("history.length")==prior+1
        page.go_back()
        expect(page.locator("body")).to_have_attribute("data-tab","pad")
        expect(page.locator("#pad")).to_have_value(line)
        expect(page.locator("#q")).to_have_value("night")
        _personal_bank_search(page,line)
        star=page.locator("#results .star[data-kind=line]")
        expect(star).to_have_count(1)
        star.tap()
        expect(star).to_have_attribute("aria-pressed","true")
        if not page.locator("#filters").evaluate("el=>el.open"):
            page.tap("#filters summary")
        page.select_option("#kind","Words")
        page.tap("#t-pad")
        if not page.locator("#padBankBox").evaluate("el=>el.open"):
            page.tap("#padBankBox summary")
        saved=page.locator("#padBank").get_by_role("button",name="Find rhymes for "+line,exact=True)
        expect(saved).to_be_visible()
        prior=page.evaluate("history.length")
        saved.tap()
        expect(page.locator("body")).to_have_attribute("data-tab","rhymes")
        expect(page.locator("#q")).to_have_value(line)
        expect(page.locator("#status strong")).to_have_text(line,timeout=30000)
        assert page.evaluate("history.length")==prior+1
        assert page.evaluate("location.search === '' && Object.keys(history.state).join(',') === 'visit'")
        page.go_back()
        expect(page.locator("body")).to_have_attribute("data-tab","pad")
        expect(page.locator("#pad")).to_have_value(line)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("width", [320,360,412])
def test_direct_routes_and_history_keep_focus_on_visible_tab(browser, site_url, scope, width):
    with browser.new_context(viewport={"width":width,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        # Keyboard navigation uses the active tab, not an invisible old panel.
        page.locator("#t-rhymes").focus()
        page.keyboard.press("ArrowRight")
        expect(page.locator("#t-line")).to_be_focused()
        expect(page.locator("#tab-line")).to_be_visible()
        page.keyboard.press("End")
        expect(page.locator("#t-pad")).to_be_focused()
        expect(page.locator("#tab-pad")).to_be_visible()
        page.fill("#pad","I remember the night")
        end=page.locator("#padLines .endw").first
        expect(end).to_have_text("night")
        end.focus()
        page.keyboard.press("Enter")
        expect(page.locator("#status strong")).to_have_text("night",timeout=30000)
        expect(page.locator("#t-rhymes")).to_be_focused()
        assert page.evaluate("document.activeElement.type !== 'search'")
        page.go_back()
        expect(page.locator("#t-pad")).to_be_focused()
        expect(page.locator("#pad")).to_have_value("I remember the night")
        page.go_forward()
        expect(page.locator("#t-rhymes")).to_be_focused()
        expect(page.locator("#status strong")).to_have_text("night",timeout=30000)
        page.locator('#results .star[data-save="light"]').first.tap()
        page.tap("#t-pad")
        if not page.locator("#padBankBox").evaluate("e=>e.open"):
            page.tap("#padBankBox summary")
        saved=page.locator("#padBank").get_by_role("button",name="Find rhymes for light",exact=True)
        saved.focus()
        page.keyboard.press("Enter")
        expect(page.locator("#status strong")).to_have_text("light",timeout=30000)
        expect(page.locator("#t-rhymes")).to_be_focused()
        page.go_back()
        expect(page.locator("#t-pad")).to_be_focused()
        assert page.evaluate("document.activeElement.closest('[role=tablist]')!==null")
        assert page.evaluate("document.querySelectorAll('[role=tab][aria-selected=true][tabindex=\"0\"]').length===1")
        expect(page.locator("#pad")).to_have_value("I remember the night")
        page.keyboard.press("Home")
        expect(page.locator("#t-rhymes")).to_be_focused()
        page.keyboard.press("ArrowLeft")
        expect(page.locator("#t-pad")).to_be_focused()
        page.keyboard.press("Home")
        expect(page.locator("#t-rhymes")).to_be_focused()
        if not page.locator("#bankBox").evaluate("el=>el.open"):
            page.tap("#bankBox summary")
        saved=page.locator("#bankList").get_by_role("button",name="Find rhymes for light",exact=True)
        saved.focus()
        page.keyboard.press("Enter")
        expect(page.locator("#status strong")).to_have_text("light")
        expect(page.locator("#t-rhymes")).to_be_focused()
        assert not page.locator("#bankBox").evaluate("el=>el.open")
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.closest('#tab-rhymes')!==null")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_result_recent_and_query_searches_keep_logical_keyboard_focus(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        row=page.locator('#results [data-w="regret"]').first
        row.focus()
        page.keyboard.press("Enter")
        action=page.locator('#results .info [data-search="regret"]')
        expect(action).to_be_visible()
        action.focus()
        page.keyboard.press("Enter")
        expect(page.locator("#status strong")).to_have_text("regret")
        expect(page.locator("#t-rhymes")).to_be_focused()
        if not page.locator("#historyBox").evaluate("e=>e.open"):
            page.tap("#historyBox summary")
        recent=page.locator('#historyList [data-history="forget"]')
        recent.focus()
        page.keyboard.press("Enter")
        expect(page.locator("#status strong")).to_have_text("forget")
        expect(page.locator("#t-rhymes")).to_be_focused()
        assert not page.locator("#historyBox").evaluate("e=>e.open")
        page.fill("#q","night")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("night")
        expect(page.locator("#t-rhymes")).to_be_focused()
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.closest('#tab-rhymes')!==null")


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("width", [320,360,412])
def test_mobile_lyrics_editor_visible_before_secondary_tools(browser, site_url, scope, width):
    with browser.new_context(viewport={"width":width,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"#pad")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#tab-pad")).to_be_visible()
        page.evaluate("scrollTo({top:0,behavior:'instant'})")
        metrics=page.evaluate("""() => {
          const pad=document.querySelector('#pad').getBoundingClientRect();
          return {top:pad.top,bottom:pad.bottom,height:pad.height,
            viewport:innerHeight,toolsTop:document.querySelector('.padtools').getBoundingClientRect().top,
            visible:Math.max(0,Math.min(pad.bottom,innerHeight)-Math.max(pad.top,0))};
        }""")
        print("writer-first",scope or "primary",width,metrics)
        assert metrics["top"]<350 and metrics["visible"]>=220,metrics
        assert metrics["toolsTop"]>=metrics["bottom"],metrics
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        context.set_offline(True)
        page.fill("#pad","I remember the night\nI see the light")
        expect(page.locator("#padSaved")).to_have_text("Saved")
        # The editor is immediately usable while the cold pronunciation index
        # initializes. Analysis completion is separately bounded, not a speed claim.
        expect(page.locator("#padLines .endw")).to_have_text(["night","light"],timeout=30000)
        for sel in ("#padAI","#padCopy","#padSuno","#padSunoDl","#padDownload","#padClear","#tagRow","#padPlan"):
            expect(page.locator(sel)).to_be_visible()
        expect(page.locator("#padAI")).to_have_attribute("aria-describedby","padAIPrivacy")
        expect(page.locator("#padAIPrivacy")).to_contain_text("only when requested")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("width", [320,360,412])
def test_line_helper_hides_inactive_theme_controls_and_keeps_inputs_visible(browser, site_url, scope, width):
    with browser.new_context(viewport={"width":width,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"#line")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#tab-line")).to_be_visible()
        page.evaluate("scrollTo({top:0,behavior:'instant'})")
        expect(page.locator("#themeToggle")).not_to_be_checked()
        metrics=page.evaluate("""() => ({
          prevTop:document.querySelector('#prevLine').getBoundingClientRect().top,
          nextBottom:document.querySelector('#curLine').getBoundingClientRect().bottom,
          goBottom:document.querySelector('#lineGo').getBoundingClientRect().bottom,
          themeVisible:getComputedStyle(document.querySelector('#theme')).display!=='none'
        })""")
        print("line-first",scope or "primary",width,metrics)
        expect(page.locator("#theme")).to_be_hidden()
        expect(page.locator("#themeOnly")).to_be_hidden()
        assert metrics["prevTop"]<350 and metrics["goBottom"]<780,metrics
        expect(page.locator("#aiGo")).to_have_attribute("aria-describedby","lineAIPrivacy")
        expect(page.locator("#lineAIPrivacy")).to_contain_text("only when requested")
        context.set_offline(True)
        page.locator("#themebar .switch").tap()
        expect(page.locator("#theme")).to_be_visible()
        expect(page.locator("#themeOnly")).to_be_visible()
        page.locator("#themebar .switch").tap()
        expect(page.locator("#theme")).to_be_hidden()
        page.locator("#lineSample").tap()
        expect(page.locator("#lineStatus")).to_contain_text("needs 3 more syllables",timeout=30000)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("width", [320,412])
def test_writer_first_layout_preserves_larger_text_and_touch_controls(browser, site_url, scope, width):
    with browser.new_context(viewport={"width":width,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.tap("#filters summary")
        page.locator("#large").check()
        page.tap("#t-pad")
        page.evaluate("scrollTo({top:0,behavior:'instant'})")
        rect=page.locator("#pad").bounding_box()
        assert rect["y"]<450 and min(780,rect["y"]+rect["height"])-max(0,rect["y"])>=180,rect
        page.fill("#pad","A line to keep")
        for sel in ("#padCopy","#padSuno","#padDownload","#padClear","#tagRow button"):
            target=page.locator(sel).first
            expect(target).to_be_visible()
            size=target.bounding_box()
            assert size["height"]>=44 and size["width"]>=44,(sel,size)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.tap("#t-line")
        expect(page.locator("#theme")).to_be_hidden()
        expect(page.locator("#themeOnly")).to_be_hidden()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_writer_first_desktop_keeps_editor_and_line_analysis_aligned(browser, site_url, scope):
    page=browser.new_page(viewport={"width":1024,"height":900})
    page.goto(site_url+scope+"#pad")
    page.wait_for_function("!!navigator.serviceWorker.controller")
    page.fill("#pad","The light\nThe night\nKeep writing")
    expect(page.locator("#padLines .endw")).to_have_text(["light","night","writing"],timeout=30000)
    editor=page.locator("#pad").bounding_box()
    analysis=page.locator("#padLines").bounding_box()
    tools=page.locator(".pad-editor-tools").bounding_box()
    assert abs(editor["y"]-analysis["y"])<2
    assert analysis["x"]>=editor["x"]+editor["width"]-1
    assert tools["y"]>=max(editor["y"]+editor["height"],analysis["y"]+analysis["height"])-1
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.close()


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("font", ["default", "DejaVu Sans"])
def test_readable_primary_result_rows_at_mobile_sizes(browser, site_url, scope, font):
    """Keep whole words and all metadata visible, including at increased text size."""
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        if font!="default":
            page.add_style_tag(content=f"body, #results .w, #results small {{font-family: {font}, sans-serif !important;}}")
        page.evaluate("""()=>{while(document.querySelector('#results .next'))
          document.querySelector('#results .next').click()}""")
        canonical=page.evaluate("""()=>[...document.querySelectorAll('#results .rhyme-row')].map(r=>
          [r.value,r.querySelector('.w').dataset.w,r.querySelector('.w').textContent])""")
        assert len(canonical)>=277 and [r[0] for r in canonical]==list(range(1,len(canonical)+1))
        for large in (False,True):
            for dark in (False,True):
                page.evaluate("""({large,dark})=>{
                  for(const [id,value] of [['large',large],['night',dark]]){
                    const el=document.getElementById(id);if(el.checked!==value)el.click();
                  }}""",{"large":large,"dark":dark})
                for width in (320,360,412,800):
                    page.set_viewport_size({"width":width,"height":780})
                    metrics=page.evaluate("""()=> {
                      const rows=[...document.querySelectorAll('#results .rhyme-row')];
                      const issues=[];let multiline=0;
                      for(const r of rows){
                        const w=r.querySelector('.w'), n=w.querySelector('span').firstChild,
                          count=w.querySelector(':scope > small'), b=w.getBoundingClientRect(),
                          c=count.getBoundingClientRect(), range=document.createRange();
                        range.selectNode(n);
                        const rects=[...range.getClientRects()];
                        if(rects.length>1)multiline++;
                        if(rects.length>1&&!/[ -]/.test(n.textContent))
                          issues.push(['split word',n.textContent]);
                        for(const a of rects){
                          if(a.right>c.left+1&&a.left<c.right-1&&a.bottom>c.top+1&&a.top<c.bottom-1)
                            issues.push(['overlapping count',n.textContent]);
                          if(a.left<b.left-1||a.right>b.right+1||a.bottom>b.bottom+1)
                            issues.push(['clipped word',n.textContent]);
                        }
                        if(c.left<b.left-1||c.right>b.right+1||c.bottom>b.bottom+1)
                          issues.push(['clipped count',n.textContent]);
                        for(const sel of ['.duplicate','.star']){
                          const a=r.querySelector(sel).getBoundingClientRect();
                          const horizontal=Math.min(a.right,b.right)-Math.max(a.left,b.left);
                          const vertical=Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top);
                          if(a.width<43.5||a.height<43.5||(horizontal>1&&vertical>1))
                            issues.push(['touch geometry',n.textContent,sel,a.width,a.height]);
                          const star=r.querySelector('.star').getBoundingClientRect(), copy=r.querySelector('.duplicate').getBoundingClientRect();
                          if(Math.min(star.right,copy.right)-Math.max(star.left,copy.left)>1&&
                             Math.min(star.bottom,copy.bottom)-Math.max(star.top,copy.top)>1)
                            issues.push(['action overlap',n.textContent]);

                        }
                      }
                      return {rows:rows.map(r=>[r.value,r.querySelector('.w').dataset.w,r.querySelector('.w').textContent]),
                        multiline,issues,overflow:document.documentElement.scrollWidth>innerWidth};
                    }""")
                    assert metrics["rows"]==canonical
                    assert not metrics["issues"] and not metrics["overflow"],(scope,width,large,dark,font,metrics["issues"][:10])
                    print("readable rows",scope or "primary",width,large,dark,len(canonical),metrics["multiline"])
        page.set_viewport_size({"width":320,"height":780})
        word=page.locator('#results .w[data-w="videocassette"]')
        expect(word).to_be_visible()
        assert word.evaluate("""e=>{
          const row=e.parentElement,wr=e.getBoundingClientRect();
          return ['.duplicate','.star'].every(s=>row.querySelector(s).getBoundingClientRect().top>=wr.bottom-1)
        }""")
        assert page.locator('#results .w[data-w="regret"]').evaluate("""e=>{
          const wr=e.getBoundingClientRect(),cr=e.parentElement.querySelector('.duplicate').getBoundingClientRect();
          return Math.min(wr.bottom,cr.bottom)-Math.max(wr.top,cr.top)>5;
        }""")
        word.tap()
        expect(word).to_have_attribute("aria-expanded","true")
        info=word.locator("..").locator(".info")
        expect(info).to_be_visible()
        word.tap()
        expect(word).to_have_attribute("aria-expanded","false")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_mobile_search_groups_have_consistent_spacing(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        for large in (False,True):
            page.evaluate("""v=>{const e=document.getElementById('large');if(e.checked!==v)e.click()}""",large)
            for width in (320,360,412):
                page.set_viewport_size({"width":width,"height":780})
                for expanded in (False,True):
                    if page.locator("#filters").evaluate("e=>e.open")!=expanded:
                        page.locator("#filters summary").tap()
                    metrics=page.evaluate("""()=> {
                      const r=e=>e.getBoundingClientRect(), a=[...document.querySelectorAll('.result-views button')].map(r);
                      const theme=r(document.querySelector('#themebar')), drawer=r(document.querySelector('.drawer'));
                      const checks=[...document.querySelectorAll('#filters .fgrid .tick')].filter(e=>r(e).height>0);
                      const field=r(document.querySelector('#filters .fgrid'));
                      return {aligned:a.length===2&&Math.abs(a[0].top-a[1].top)<1&&Math.abs(a[0].bottom-a[1].bottom)<1,
                        buttonTargets:a.every(e=>e.width>=44&&e.height>=44),
                        separation:drawer.top-theme.bottom,
                        rowGap:parseFloat(getComputedStyle(document.querySelector('.drawer')).rowGap),
                        checks:checks.map(e=>{const x=r(e),input=r(e.querySelector('input'));
                          return {id:e.querySelector('input').id,width:x.width,height:x.height,
                            fullWidth:Math.abs(x.width-field.width)<1,
                            leading:input.left>=x.left&&input.right<x.left+40,
                            direction:getComputedStyle(e).flexDirection,
                            sentence:getComputedStyle(e).textTransform};
                        }),overflow:document.documentElement.scrollWidth>innerWidth};
                    }""")
                    assert metrics["aligned"] and metrics["buttonTargets"] and not metrics["overflow"],metrics
                    assert metrics["separation"]>=5.5 and metrics["rowGap"]>=5.5,metrics
                    if expanded:
                        assert len(metrics["checks"])>=6
                        for c in metrics["checks"]:
                            assert c["height"]>=44 and c["fullWidth"] and c["leading"] and c["direction"]=="row" and c["sentence"]=="none",c
                    print("spaced controls",scope or "primary",width,large,expanded,metrics["separation"])
        # Tap the caption, not just the small native checkbox; it must
        # still toggle the real labeled filter and leave search operable.
        clean=page.locator("#clean")
        prior=clean.is_checked()
        label=clean.locator("..")
        label.tap(position={"x":label.bounding_box()["width"]-12,"y":24})
        assert clean.is_checked()!=prior
        label.tap(position={"x":label.bounding_box()["width"]-12,"y":24})
        assert clean.is_checked()==prior
        page.locator("#filters summary").tap()
        page.fill("#q","night")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("night")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_primary_local_action_visual_hierarchy_both_palettes(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        for large in (False,True):
            for dark in (False,True):
                page.evaluate("""({large,dark})=>{
                    for(const [id,value] of [['large',large],['night',dark]]){
                      const el=document.getElementById(id);if(el.checked!==value)el.click();
                    }
                  }""",{"large":large,"dark":dark})
                for width in (320,360,412,800):
                    page.set_viewport_size({"width":width,"height":780})
                    for tab in ("rhymes","line","pad"):
                        page.locator("#t-"+tab).tap()
                        expect(page.locator("#tab-"+tab)).to_be_visible()
                        expect(page.locator("#t-"+tab)).to_have_attribute("aria-selected","true")
                        metrics=page.evaluate("""tab=>{
                          const get=id=>document.getElementById(id), s=id=>getComputedStyle(get(id)),
                            r=id=>get(id).getBoundingClientRect();
                          const canvas=document.createElement('canvas');canvas.width=canvas.height=1;
                          const ctx=canvas.getContext('2d',{willReadFrequently:true});
                          const lum=color=>{
                            ctx.clearRect(0,0,1,1);ctx.fillStyle=color;ctx.fillRect(0,0,1,1);
                            const a=[...ctx.getImageData(0,0,1,1).data].slice(0,3).map(x=>x/255);
                            return a.map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
                              .reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);
                          };
                          const ratio=id=>{
                            const a=lum(s(id).backgroundColor),b=lum(s(id).color);
                            return (Math.max(a,b)+.05)/(Math.min(a,b)+.05);
                          };
                          const id=tab==='rhymes'?'go':tab==='line'?'lineGo':'padAI';
                          const button=r(id);
                          return {primaryMatches:s('go').backgroundColor===s('lineGo').backgroundColor
                              &&s('go').color===s('lineGo').color,
                            secondaryDistinct:s('lineGo').backgroundColor!==s('aiGo').backgroundColor
                              &&s('go').backgroundColor!==s('padAI').backgroundColor,
                            secondaryConsistent:s('aiGo').backgroundColor===s('padAI').backgroundColor,
                            ratios:['go','lineGo','aiGo','padAI'].map(ratio),touch:button.width>=44&&button.height>=44,
                            visible:button.width>0&&button.height>0,
                            overflow:document.documentElement.scrollWidth>innerWidth,
                            editorFirst:tab!=='pad'||r('pad').top<r('padAI').top};
                        }""",tab)
                        assert metrics["primaryMatches"] and metrics["secondaryDistinct"] and metrics["secondaryConsistent"],metrics
                        assert all(v>=4.5 for v in metrics["ratios"]),metrics
                        assert metrics["touch"] and metrics["visible"] and metrics["editorFirst"] and not metrics["overflow"],metrics
                        if tab=="line":
                            expect(page.locator("#aiGo")).to_have_attribute("aria-describedby","lineAIPrivacy")
                            expect(page.locator("#lineAIPrivacy")).to_be_visible()
                        if tab=="pad":
                            expect(page.locator("#padAI")).to_have_attribute("aria-describedby","padAIPrivacy")
                            expect(page.locator("#padAIPrivacy")).to_be_visible()
        page.set_viewport_size({"width":320,"height":780})
        page.locator("#t-line").tap()
        page.fill("#prevLine","I seek the light")
        page.fill("#curLine","I still")
        page.tap("#lineGo")
        expect(page.locator("#lineStatus")).to_contain_text("needs",timeout=30000)
        page.locator("#t-pad").tap()
        page.fill("#pad","I remember the night")
        expect(page.locator("#padSaved")).to_have_text("Saved")
        expect(page.locator("#pad")).to_have_value("I remember the night")


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("font", ["default", "DejaVu Sans"])
def test_scaled_typography_keeps_four_digit_ranks_aligned(browser, site_url, scope, font):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=night")
        expect(page.locator("#status strong")).to_have_text("night",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        page.locator("#filters summary").tap()
        page.select_option("#kind","Words")
        page.locator("#range").press("End")
        expected=page.evaluate("""async ()=>(await SoundSearch.run('night',{kind:'Words',range:100})).rows.map(r=>r.word)""")
        assert len(expected)>1000
        expect(page.locator("#status")).to_contain_text(f"{len(expected)} results",timeout=60000)
        page.locator("#filters summary").tap()
        if font!="default":
            page.add_style_tag(content=f"body, #results .w, #results small {{font-family: {font}, sans-serif !important;}}")
        page.evaluate("""()=>{while(document.querySelector('#results .next'))document.querySelector('#results .next').click()}""")
        for large in (False,True):
            page.evaluate("""v=>{const e=document.getElementById('large');if(e.checked!==v)e.click()}""",large)
            for width in (320,360,412,800):
                page.set_viewport_size({"width":width,"height":780})
                metrics=page.evaluate("""()=>{
                  const rows=[...document.querySelectorAll('#results .rhyme-row')],issues=[];
                  const root=parseFloat(getComputedStyle(document.documentElement).fontSize);
                  const font=id=>getComputedStyle(document.querySelector(id));
                  const variants=[font('#results .rhyme-rank').fontVariantNumeric,font('#results .w > small').fontVariantNumeric];
                  const sizes=['#results .rhyme-rank','#results .w > small','#filters .fgrid label','#tab-line .fl','#t-line']
                    .map(id=>[id,parseFloat(font(id).fontSize)/root,font(id).textTransform]);
                  for(const row of rows){
                    const rank=row.querySelector('.rhyme-rank'), w=row.querySelector('.w'),
                      range=document.createRange();range.selectNodeContents(rank);
                    const t=range.getBoundingClientRect(), b=rank.getBoundingClientRect(), wb=w.getBoundingClientRect();
                    if(t.left<b.left-.5||t.right>b.right+.5||t.right>wb.left+.5)
                      issues.push([row.value,t.left,t.right,b.left,b.right,wb.left]);
                  }
                  return {rows:rows.map(row=>[row.value,row.querySelector('.w').dataset.w]),
                    issues,sizes,variants,rankDigits:getComputedStyle(document.querySelector('#results')).getPropertyValue('--rank-digits').trim(),
                    overflow:document.documentElement.scrollWidth>innerWidth};
                }""")
                assert metrics["rows"]==[[i,w] for i,w in enumerate(expected,1)]
                assert not metrics["issues"] and not metrics["overflow"],(scope,width,large,metrics["issues"][:5])
                assert metrics["rankDigits"]==str(len(str(len(expected))))
                assert all("tabular-nums" in v for v in metrics["variants"])
                for sel,relative,transform in metrics["sizes"]:
                    assert relative>=.81, (sel,relative)
                    if sel in ('#filters .fgrid label','#tab-line .fl'):
                        assert transform=="none"
        page.locator("#filters summary").tap()
        page.locator("#range").press("Home")
        expect(page.locator("#range")).to_have_value("0")
        page.locator("#filters summary").tap()
        page.get_by_role("button",name="30 common rhymes").tap()
        expect(page.locator("#results .rhyme-row")).to_have_count(30)
        assert page.evaluate("getComputedStyle(document.querySelector('#results')).getPropertyValue('--rank-digits').trim()")=="3"


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_unadorned_empty_and_ai_surfaces_keep_functional_controls(browser, site_url, scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        calls=[]
        def mock(route):
            if route.request.method=="OPTIONS":
                return route.fulfill(status=204,headers={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Methods":"POST","Access-Control-Allow-Headers":"Content-Type"})
            assert route.request.method=="POST"
            calls.append(route.request.post_data)
            route.fulfill(status=200,content_type="application/json",
                headers={"Access-Control-Allow-Origin":"*"},
                body='{"lines":["Our footprints fading as we go","The night is cold","The city sleeps in frozen light"],"model":"m"}')
        page.route("https://rhymer-ai.mock.invalid/**",mock)
        page.goto(site_url+scope+"?w=wonderful")
        expect(page.locator("#exploreSounds")).to_be_visible(timeout=60000)
        empty=page.locator("#results #empty")
        expect(empty).to_be_visible()
        original=empty.inner_text()
        assert "No matches" in original or "No end rhymes" in original
        for dark in (False,True):
            page.evaluate("""v=>{const e=document.getElementById('night');if(e.checked!==v)e.click()}""",dark)
            for width in (320,360,412):
                page.set_viewport_size({"width":width,"height":780})
                assert empty.evaluate("e=>getComputedStyle(e,'::before').content") in ("none","normal")
                assert empty.evaluate("e=>getComputedStyle(e).fontFamily===getComputedStyle(document.body).fontFamily")
                expect(empty).to_have_text(original)
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.locator("#exploreSounds").tap()
        expect(page.locator("#range")).to_have_value("100")
        expect(page.locator("#results .rhyme-row").first).to_be_visible()
        # Keep the app brand and the functional copy/save symbols.
        expect(page.locator(".brand .logo")).to_be_visible()
        row=page.locator("#results .rhyme-row").first
        expect(row.locator(".duplicate")).to_be_visible()
        star=row.locator(".star")
        expect(star).to_be_visible()
        was=star.get_attribute("aria-pressed")
        star.tap()
        assert star.get_attribute("aria-pressed")!=was
        page.locator("#t-line").tap()
        expect(page.locator("#aiGo")).to_have_text("AI write lines")
        expect(page.locator("#lineAIPrivacy")).to_be_visible()
        assert not calls
        page.fill("#prevLine","walking through the falling snow")
        page.locator("#aiGo").tap()
        expect(page.locator("#aiLine")).to_have_attribute("data-state","done",timeout=30000)
        expect(page.locator("#aiLine .aihead h2")).to_have_text("AI lines")
        expect(page.locator("#aiLine .ail").first).to_be_visible()
        assert len(calls)==1
        page.locator("#t-pad").tap()
        expect(page.locator("#padAI")).to_have_text("AI next line")
        expect(page.locator("#padAIPrivacy")).to_be_visible()
        page.fill("#pad","walking through the falling snow")
        page.locator("#padAI").tap()
        expect(page.locator("#aiPad")).to_have_attribute("data-state","done",timeout=30000)
        expect(page.locator("#aiPad .aihead h2")).to_have_text("AI lines")
        expect(page.locator("#aiPad .ail").first).to_be_visible()
        assert len(calls)==2
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_app_identity_uses_same_flat_mark_in_shell_and_install_assets(browser, site_url, scope):
    with browser.new_context(viewport={"width":360,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        result=page.evaluate("""async ()=>{
          const manifest=await (await fetch('manifest.webmanifest')).json();
          const svgText=await (await fetch('icons/icon.svg')).text();
          const svg=new DOMParser().parseFromString(svgText,'image/svg+xml');
          const headerPath=document.querySelector('.brand .logo path').getAttribute('d');
          const iconPath=svg.querySelector('path').getAttribute('d');
          const iconCircle=svg.querySelector('circle');
          const logoCircle=document.querySelector('.brand .logo circle');
          const icons=[...manifest.icons.map(i=>({src:i.src,purpose:i.purpose,size:Number(i.sizes.split('x')[0])})),
              {src:'icons/apple-touch-icon.png',purpose:'apple',size:180}];
          for(const icon of icons){
            const response=await fetch(icon.src), bitmap=await createImageBitmap(await response.blob());
            const canvas=document.createElement('canvas');canvas.width=bitmap.width;canvas.height=bitmap.height;
            const ctx=canvas.getContext('2d',{willReadFrequently:true});ctx.drawImage(bitmap,0,0);
            const {data}=ctx.getImageData(0,0,canvas.width,canvas.height);
            let markPixels=0,maxRadius=0;
            for(let y=0;y<canvas.height;y++)for(let x=0;x<canvas.width;x++){
              const i=(y*canvas.width+x)*4;
              if(data[i]<100&&data[i+1]<80&&data[i+2]<70&&data[i+3]>200){
                markPixels++;maxRadius=Math.max(maxRadius,Math.hypot(x+.5-canvas.width/2,y+.5-canvas.height/2));
              }
            }
            icon.actual=[canvas.width,canvas.height];
            icon.alphaCorner=data[3];
            icon.markFraction=markPixels/(canvas.width*canvas.height);
            icon.markRadius=maxRadius/canvas.width;
            icon.cream=[...ctx.getImageData(canvas.width/2,Math.floor(canvas.height*.1),1,1).data];
          }
          return {samePath:headerPath===iconPath,
            sameCircle:['cx','cy','r','stroke-width'].every(k=>iconCircle.getAttribute(k)===logoCircle.getAttribute(k)),
            flat:!svg.querySelector('linearGradient,radialGradient,text,image')&&!['http://','https://'].some(protocol=>svgText.replace('http://www.w3.org/2000/svg','').includes(protocol)),
            icons,brand:document.querySelector('h1').textContent};
        }""")
        assert result["samePath"] and result["sameCircle"] and result["flat"],result
        assert result["brand"]=="Words That Kind of Sound Similar . Com"
        for icon in result["icons"]:
            assert icon["actual"]==[icon["size"],icon["size"]]
            assert .02<icon["markFraction"]<.2 and icon["markRadius"]<.4,icon
            assert icon["cream"]==[238,227,209,255],icon
            assert icon["alphaCorner"]==(0 if icon["purpose"]=="any" else 255),icon
        print("consistent install identity",scope or "primary",result["icons"])


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_best_match_tradeoffs_are_bounded_and_inventory_unchanged(browser, site_url, scope):
    with browser.new_context(viewport={"width":360,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=never%20mind")
        expect(page.locator("#status strong")).to_have_text("never mind",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        result=page.evaluate("""async ()=>{
          const queries=['forget','night','light','fire','heart','glow','love','me','you','time','day','life','away','go','home','alone','free','sky','cold','fall','down','back','over','broken','feeling','sorrow','believe','again','begin','stay','through','soul','truth','rough','hell','well','walk','water','never','another','high','slow','snow','low','mind','kind','sun','run','set','debt','ice cream','right now','never mind','think of you','I remember the night','unspoken love'];
          let checked=0,rowsChecked=0,largestLoss=0,diversified=0;
          const end=x=>x.word.split(' ').at(-1), group=x=>x.strength===100?0:x.strength?1:2;
          let seed=271828, syntheticRows=0;
          const rnd=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/2**32);
          for(let k=0;k<1000;k++){
            const n=Math.floor(10+rnd()*150),rows=[];
            for(let j=0;j<n;j++){
              const strength=[69,79,89,100,100,100,0][Math.floor(rnd()*7)],phrase=rnd()<.8;
              rows.push({word:phrase?'phrase'+j+' end'+Math.floor(rnd()*12):'word'+j,
                strength,score:strength+rnd()*30-10,m:1+Math.floor(rnd()*3),
                raw:['AH1'],original:['AH1'],record:{conf:phrase?'phrase':'dict'}});
            }
            rows.sort((a,b)=>group(a)-group(b)||b.score-a.score||a.word.localeCompare(b.word));
            const before=[...rows];
            RhymeRankDiversity.apply(rows,()=> '1');
            if(new Set(rows).size!==rows.length||rows.some((r,i)=>r.strength!==before[i].strength||before[i].score-r.score>6+1e-8))
              throw Error('Synthetic rank bound failed '+k);
            syntheticRows+=n;
          }
          for(const q of queries)for(const range of [24,100]){
            const opts={range,sort:'score'},
                  actual=(await SoundSearch.run(q,opts)).rows,
                  strict=(await SoundSearch.run(q,{...opts,sort:'strength'})).rows;
            const pure=[...actual].sort((a,b)=>group(a)-group(b)||b.score-a.score||a.word.localeCompare(b.word));
            const canonical=rows=>JSON.stringify([...rows].sort((a,b)=>a.word.localeCompare(b.word)).map(r=>[r.word,r.strength,r.score,r.m]));
            if(canonical(actual)!==canonical(strict))throw Error('Ranking changed inventory or readings for '+q);
            if(strict.some((r,i)=>i&&strict[i-1].strength<r.strength))throw Error('Explicit strength order changed');
            for(let i=0;i<actual.length;i++){
              const r=actual[i],baseline=pure[i], loss=baseline.score-r.score;
              if(i&&group(actual[i-1])>group(r))throw Error('Exact/near/related order '+q);
              if(r.strength!==baseline.strength||loss>6+1e-8)
                throw Error('Unbounded tradeoff '+JSON.stringify({q,range,i,r:r.word,baseline:baseline.word,loss}));
              if(SoundSearch.ranking && i<20){
                const total=SoundSearch.ranking(r).reduce((n,x)=>n+x[1],0);
                if(Math.abs(total-r.score)>1e-6)throw Error('Explanation points differ '+q+' '+r.word);
              }
              largestLoss=Math.max(largestLoss,loss);
            }
            const shown=new Set(actual.slice(0,10).map(end)).size, original=new Set(pure.slice(0,10).map(end)).size;
            if(shown>original)diversified++;
            if(q==='never mind'&&shown<7)throw Error('Repeated behind phrases crowd opening');
            rowsChecked+=actual.length;checked++;
          }
          return {checked,rowsChecked,largestLoss,diversified,syntheticRows};
        }""")
        assert result["checked"]==112 and result["rowsChecked"]>10000 and result["largestLoss"]<=6+1e-8 and result["diversified"]>0 and result["syntheticRows"]>70000,result
        print("bounded rank review",scope or "primary",result)
        actual=page.evaluate("""async ()=>(await SoundSearch.run('never mind',{range:24,sort:'score'})).rows.slice(0,10).map(r=>r.word)""")
        visible=page.locator("#results .w").evaluate_all("els=>els.slice(0,10).map(e=>e.dataset.w)")
        assert visible==actual
        page.locator("#results .w").first.tap()
        expect(page.locator("#results .info")).to_contain_text("within six ranking points")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_import_artifacts_not_returned_and_spoken_idioms_preserved(browser, site_url, scope):
    from pathlib import Path
    with browser.new_context(viewport={"width":360,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=sky")
        expect(page.locator("#status strong")).to_have_text("sky",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        additions=json.loads(Path(ROOT,"docs/names-phrases-p253.json").read_text())["phrases_added"]
        assert set(additions)=={"bad debt","chess set","cold sweat","not yet"}
        delta=json.loads(Path(ROOT,"docs/expression-delta-p281.json").read_text())
        assert delta["before"]==12505+len(additions) and not delta["removed"]
        assert delta["added"]=={"camo up":"K AE1 M OW0 AH1 P","scrum up":"S K R AH1 M AH1 P"}
        next_delta=json.loads(Path(ROOT,"docs/expression-delta-p282.json").read_text())
        assert next_delta["before"]==delta["after"] and next_delta["before_sha256"]==delta["after_sha256"]
        assert not next_delta["removed"] and set(next_delta["added"])=={"polish a turd","you can't polish a turd","king shit of turd island"}
        informal_delta=json.loads(Path(ROOT,"docs/expression-delta-p286.json").read_text())
        assert informal_delta["before"]==next_delta["after"] and informal_delta["before_sha256"]==next_delta["after_sha256"]
        assert not informal_delta["removed"] and informal_delta["added"]=={"chillin' like a villain":"CH IH1 L IH0 N L AY1 K AH0 V IH1 L AH0 N"}
        clipped_delta=json.loads(Path(ROOT,"docs/expression-delta-p287.json").read_text())
        assert clipped_delta["before"]==informal_delta["after"] and clipped_delta["before_sha256"]==informal_delta["after_sha256"]
        assert not clipped_delta["removed"] and clipped_delta["added"]=={"whatcha know good":"W AH1 CH AH0 N OW1 G UH1 D"}
        repair_delta=json.loads(Path(ROOT,"docs/expression-delta-p292.json").read_text())
        assert repair_delta["before"]==clipped_delta["after"] and repair_delta["before_sha256"]==clipped_delta["after_sha256"]
        assert set(repair_delta["removed"])=={"party like it's","plus a change"} and set(repair_delta["added"])=={"party like it's nineteen ninety nine"}
        assert not repair_delta["changed"]
        canonical=json.loads(Path(ROOT,"docs/expression-delta-p369-inventory-p373.json").read_text())["formats"][scope or "primary"]
        assert canonical["before"]==repair_delta["after"] and canonical["before_sha256"]==repair_delta["after_sha256"]
        assert canonical["added"]=={"question mark":"K W EH1 S CH AH0 N M AA1 R K"}
        assert not canonical["removed"] and not canonical["changed"]
        assert canonical["after"]==canonical["before"]+len(canonical["added"])
        result=page.evaluate("""async ([additions,delta,nextDelta,informalDelta,clippedDelta,repairDelta,canonical])=>{
          const lex=await (await fetch('data/lex.json')).json(),data=await (await fetch('data/expressions.json')).json();
          const bad=['e mc','th commandment','th reason why','-ounce curls','-pound gorilla',...Object.keys(repairDelta.removed)];
          const restored=['e equals m c squared','eleventh commandment','thirteenth reason why','twelve ounce curls','eight hundred pound gorilla','fifteen minutes of fame'];
          const genuine=['x marks the spot','e ticket','john q public','f in the chat','on the q t','nudge nudge wink wink','nearly never bulled a cow','a closed mouth gathers no feet','minutes of fame',"there's nowt so queer as folk"];
          const result={count:Object.keys(data).length,missing:restored.concat(genuine).filter(w=>!data[w]),
             leaked:bad.filter(w=>data[w]),withheld:lex.withheld_expressions,cases:[]};
          for(const q of ['sick','mick','quick','thick','sky','high','amendment','girls','vanilla','name','shared','cared']){
            const rows=(await SoundSearch.run(q,{kind:'Phrases',range:100})).rows;
            result.cases.push({q,leaked:rows.filter(r=>bad.includes(r.word)).map(r=>r.word),
               restored:rows.filter(r=>restored.includes(r.word)).map(r=>r.word)});
          }
          result.added=Object.fromEntries(Object.keys(additions).map(w=>[w,data[w]]));
          result.reviewed=Object.fromEntries(Object.keys(delta.added).map(w=>[w,data[w]]));
          const ordered=Object.entries(data).sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0);
          async function digest(entries){
            const bytes=new TextEncoder().encode(JSON.stringify(entries));
            const hash=await crypto.subtle.digest("SHA-256",bytes);
            return Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,"0")).join("");
          }
          result.canonicalHash=await digest(ordered);
          result.canonicalReviewed=Object.fromEntries(Object.keys(canonical.added).map(w=>[w,data[w]]));
          const beforeCanonical=ordered.filter(([w])=>!Object.hasOwn(canonical.added,w));
          result.repairHash=await digest(beforeCanonical);
          result.repairReviewed=Object.fromEntries(Object.keys(repairDelta.added).map(w=>[w,data[w]]));
          const beforeRepair=beforeCanonical.filter(([w])=>!Object.hasOwn(repairDelta.added,w)).concat(Object.entries(repairDelta.removed)).sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0);
          result.clippedHash=await digest(beforeRepair);
          result.clippedReviewed=Object.fromEntries(Object.keys(clippedDelta.added).map(w=>[w,data[w]]));
          const beforeClipped=beforeRepair.filter(([w])=>!Object.hasOwn(clippedDelta.added,w));
          result.latestHash=await digest(beforeClipped);
          result.informalReviewed=Object.fromEntries(Object.keys(informalDelta.added).map(w=>[w,data[w]]));
          const beforeInformal=beforeClipped.filter(([w])=>!Object.hasOwn(informalDelta.added,w));
          result.currentHash=await digest(beforeInformal);
          result.nextReviewed=Object.fromEntries(Object.keys(nextDelta.added).map(w=>[w,data[w]]));
          const prior=beforeInformal.filter(([w])=>!Object.hasOwn(nextDelta.added,w));
          result.afterHash=await digest(prior);
          result.beforeHash=await digest(prior.filter(([w])=>!Object.hasOwn(delta.added,w)));
          const up=(await SoundSearch.run("cup",{kind:"Phrases",range:100})).rows;
          result.reviewedAvailable=up.filter(r=>Object.hasOwn(delta.added,r.word)).map(r=>r.word);
          return result;
        }""",[additions,delta,next_delta,informal_delta,clipped_delta,repair_delta,canonical])
        assert result["canonicalReviewed"]==canonical["added"] and result["canonicalHash"]==canonical["after_sha256"],result
        assert result["count"]==canonical["after"],result
        assert result["repairReviewed"]==repair_delta["added"] and result["repairHash"]==repair_delta["after_sha256"],result
        assert result["clippedReviewed"]==clipped_delta["added"] and result["clippedHash"]==clipped_delta["after_sha256"],result
        assert result["informalReviewed"]==informal_delta["added"] and result["latestHash"]==informal_delta["after_sha256"],result
        assert result["added"]==additions,result
        assert result["reviewed"]==delta["added"] and set(result["reviewedAvailable"])==set(delta["added"]),result
        assert result["nextReviewed"]==next_delta["added"] and result["currentHash"]==next_delta["after_sha256"],result
        assert result["beforeHash"]==delta["before_sha256"] and result["afterHash"]==delta["after_sha256"],result
        assert not result["missing"] and not result["leaked"] and delta["after"]==delta["before"]+len(delta["added"]),result
        assert next_delta["after"]==next_delta["before"]+len(next_delta["added"]),result
        assert informal_delta["after"]==informal_delta["before"]+len(informal_delta["added"]),result
        assert clipped_delta["after"]==clipped_delta["before"]+len(clipped_delta["added"]),result
        assert result["count"]-len(canonical["added"])==repair_delta["after"]==repair_delta["before"]+len(repair_delta["added"])-len(repair_delta["removed"]),result
        assert set(result["withheld"])=={"e mc","th commandment","th reason why","-ounce curls","-pound gorilla"}|set(repair_delta["removed"])
        assert not any(x["leaked"] for x in result["cases"])
        case={x["q"]:x["restored"] for x in result["cases"]}
        for q,phrase in {"sky":"thirteenth reason why","amendment":"eleventh commandment","girls":"twelve ounce curls",
                         "vanilla":"eight hundred pound gorilla","name":"fifteen minutes of fame"}.items():
            assert phrase in case[q],case
        assert "e equals m c squared" in case["shared"] or "e equals m c squared" in case["cared"],case
        # The dictionary repair must not censor or rewrite personal lyrics.
        page.locator("#t-pad").tap()
        original="e mc\nth commandment\nth reason why"
        page.fill("#pad",original)
        expect(page.locator("#padSaved")).to_have_text("Saved")
        expect(page.locator("#pad")).to_have_value(original)
        print("reviewed expression repairs",scope or "primary",result["count"],case)

@pytest.mark.parametrize("scope",["","phone/"])
def test_line_helper_proper_names_opt_in_and_lexical_priority_offline(browser,site_url,scope,engine):
    prev,cur="The waves were crashing at my feet","My heart was skipping"
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=feet")
        expect(page.locator("#status strong")).to_have_text("feet",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.tap("#t-line")
        page.fill("#prevLine",prev)
        page.fill("#curLine",cur)
        names=page.locator("#lineNames")
        expect(names).not_to_be_checked()
        page.tap("#lineGo")
        expect(page.locator("#lineStatus")).to_contain_text("needs 3 more syllables",timeout=30000)
        words=lambda:page.locator("#lineOut .sugw").evaluate_all("els=>els.map(e=>e.dataset.w)")
        assert words()[:2]==["incomplete","obsolete"]
        assert {"non-compete","marguerite"}<=set(words())
        assert not ({"mozambique","dominique","martinique"} & set(words()))
        assert names.locator("xpath=..").bounding_box()["height"]>=44
        names.check()
        expect(page.locator('#lineOut [data-w="mozambique"]')).to_be_visible(timeout=30000)
        assert {"mozambique","dominique","martinique"}<=set(words())
        names.uncheck()
        expect(page.locator('#lineOut [data-w="mozambique"]')).to_have_count(0,timeout=30000)
        assert not ({"mozambique","dominique","martinique"} & set(words()))
        expect(page.locator("#prevLine")).to_have_value(prev)
        expect(page.locator("#curLine")).to_have_value(cur)
        for enabled in (False,True):
            actual=page.evaluate("""async ({prev,cur,enabled})=>{
              const response=await fetch('api/line?'+new URLSearchParams({prev,line:cur,names:enabled?'1':'0'}));
              if(!response.ok)throw Error('HTTP '+response.status);
              return response.json();
            }""",{"prev":prev,"cur":cur,"enabled":enabled})
            expected=engine.line_help(prev,cur,include_names=enabled)
            assert actual==expected
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")

@pytest.mark.parametrize("scope",["","phone/"])
def test_held_recording_related_ranking_parity(browser,site_url,scope):
    page=browser.new_page(service_workers="block")
    page.goto(site_url+scope)
    actual=page.evaluate("""async ()=>{
      const held='Say goooodbyeee',plain='Say goodbye';
      const line=async prev=>{const r=await fetch('api/line?'+new URLSearchParams({prev,line:'I still',theme:'related',theme_only:'1'}));
        if(!r.ok)throw Error('line HTTP '+r.status);return r.json()};
      const rank=async (source,lines)=>{const r=await fetch('api/rank_lines',{method:'POST',body:JSON.stringify({line:source,lines})});
        if(!r.ok)throw Error('rank HTTP '+r.status);return r.json()};
      const a=await line(held),b=await line(plain);
      const x=await rank(held,['Touch the skyyyy','I wonder why']),y=await rank(plain,['Touch the sky','I wonder why']);
      const compact=o=>o.lines.map(({text,...row})=>row);
      return {held:a,plain:b,rankHeld:compact(x),rankPlain:compact(y)};
    }""")
    assert actual["held"]["end_word"]==actual["plain"]["end_word"]=="goodbye"
    assert actual["held"]["suggestions"]==actual["plain"]["suggestions"]
    rows=[row for tier in actual["held"]["suggestions"].values() for row in tier]
    assert rows and all(row["themed"] for row in rows)
    assert actual["rankHeld"]==actual["rankPlain"]
    assert actual["rankHeld"] and any(row["assoc"] is not None for row in actual["rankHeld"])
    page.close()

@pytest.mark.parametrize("scope",["","phone/"])
@pytest.mark.parametrize("width",[320,360,412])
def test_mobile_autocomplete_and_recovery_do_not_obscure_controls(browser,site_url,scope,width):
    with browser.new_context(viewport={"width":width,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        for dark in (False,True):
            if not page.locator("#filters").evaluate("el=>el.open"):page.tap("#filters summary")
            page.locator("#large").check()
            page.locator("#night").set_checked(dark)
            page.tap("#filters summary")
            page.fill("#q","oran")
            suggestion=page.locator('#sug [data-w="orange"]')
            expect(suggestion).to_be_visible(timeout=30000)
            page.wait_for_function("document.querySelector('#sug').getAnimations({subtree:true}).every(a=>a.playState!=='running')")
            geometry=page.evaluate("""()=>{const b=id=>document.getElementById(id).getBoundingClientRect();
                return {form:getComputedStyle(document.querySelector('#f')).position,
                    suggestion:getComputedStyle(document.querySelector('#sug')).position,
                    bottom:b('sug').bottom,mode:b('mode').top,go:b('go').height,
                    min:Math.min(...[...document.querySelectorAll('#sug [role=option]')].map(e=>e.getBoundingClientRect().height)),
                    overflow:document.documentElement.scrollWidth>innerWidth}
            }""")
            assert geometry["form"]=="relative" and geometry["suggestion"]=="static",geometry
            assert geometry["bottom"]<=geometry["mode"] and geometry["min"]>=48 and not geometry["overflow"],geometry
            # Selecting an accessible suggestion still works via keyboard.
            page.locator("#q").press("ArrowDown")
            page.locator("#q").press("Enter")
            expect(page.locator("#status strong")).to_be_visible(timeout=30000)
            expect(page.locator("#sug")).to_be_hidden()
            page.locator("#q").fill("goooo");page.locator("#q").press("Enter")
            held=page.get_by_role("button",name="Read as goo",exact=True)
            expect(held).to_be_visible(timeout=30000)
            held.focus()
            assert page.locator("#f").evaluate("e=>getComputedStyle(e).position")=="relative"
            held.blur()
            page.locator("#q").fill("forget");page.locator("#q").press("Enter")
            expect(page.locator("#status strong")).to_have_text("forget")
            word=page.locator('#results .w[data-w="regret"]')
            if word.get_attribute("aria-expanded")!="true":word.tap()
            options=page.get_by_role("button",name="Offline data options",exact=True)
            expect(options).to_be_visible(timeout=30000)
            options.tap()
            expect(page.locator("#devicePanel summary")).to_be_focused()
            assert page.locator("#f").evaluate("e=>getComputedStyle(e).position")=="relative"
            page.tap("#devicePanel summary")
            assert not page.locator("#devicePanel").evaluate("e=>e.open")
            assert page.locator("#f").evaluate("e=>getComputedStyle(e).position")=="sticky"


def test_shared_static_format_controls_and_api_parity(browser, site_url):
    from tools.audit_format_parity import snapshot
    primary, phone = [snapshot(browser, site_url, scope, 1) for scope in ("", "phone/")]
    assert len(primary["controls"]) >= 80
    assert primary["controls"] == phone["controls"]
    assert len(primary["api"]) == 20
    assert primary["api"] == phone["api"]


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("width", [320, 360, 412])
def test_mobile_writing_action_hierarchy_and_label_hit_area(browser, site_url, scope, width):
    with browser.new_context(viewport={"width":width,"height":780}, has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"#line")
        page.evaluate("window.RHYME_READY")
        for large in (False, True):
            page.eval_on_selector("html", "(el, large)=>el.style.fontSize=large?'130%':''", large)
            page.locator("#t-line").tap()
            button=page.locator("#lineGo").bounding_box()
            other=page.locator("#aiGo").bounding_box()
            sample=page.locator("#lineSample").bounding_box()
            assert button["height"]>=48 and other["height"]>=48 and sample["height"]>=48
            assert abs(other["y"]-sample["y"])<1
            assert abs(button["width"]-other["width"]-sample["width"]-8)<2
            assert other["y"]>=button["y"]+button["height"]
            names=page.locator("#lineNames")
            mark=names.bounding_box()
            label=names.locator("xpath=..")
            area=label.bounding_box()
            assert 19<=mark["height"]<=21 and area["height"]>=48
            before=names.is_checked()
            label.tap(position={"x":area["width"]-5,"y":area["height"]/2})
            assert names.is_checked()!=before
            names.focus();names.press("Space")
            assert names.is_checked()==before
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.locator("#t-pad").tap()
            page.locator("#pad").fill("Keep the night\nFind the light")
            expect(page.locator("#padSaved")).to_have_text("Saved")
            actions=page.locator(".pad-editor-tools .padtools button")
            visible=[el.bounding_box() for el in actions.all() if el.is_visible()]
            assert len(visible)>=6
            columns=page.locator(".pad-editor-tools .padtools").evaluate(
                "e=>getComputedStyle(e).gridTemplateColumns.split(/ +/).filter(x=>parseFloat(x)>0).length")
            assert columns in (1,2)
            if not large:
                assert columns==2
            if large and width==320:
                assert columns==1
            for i,rect in enumerate(visible):
                assert rect["height"]>=48 and rect["width"]>=44
                if columns==2 and i%2==1:
                    left=visible[i-1]
                    assert abs(rect["y"]-left["y"])<1 and abs(rect["width"]-left["width"])<1
                    assert rect["x"]>=left["x"]+left["width"]
                elif columns==1 and i:
                    assert rect["y"]>=visible[i-1]["y"]+visible[i-1]["height"]
            # Wider platform/font fallback metrics must not make a basic
            # action label break mid-word at enlarged text.
            for family in ("","DejaVu Sans","Arial"):
                page.locator("#padDownload").evaluate("(e,f)=>e.style.fontFamily=f",family)
                assert page.locator("#padDownload").evaluate("""e=>{
                    const r=document.createRange();r.selectNodeContents(e);
                    return r.getClientRects().length===1;
                }"""),"Download must not split across lines: "+family
            page.locator("#padDownload").evaluate("e=>e.style.fontFamily=''")
            tags=page.locator(".pad-editor-tools .tagrow").bounding_box()
            tools=page.locator(".pad-editor-tools .padtools").bounding_box()
            assert tags["y"]>=tools["y"]+tools["height"]+11
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            expect(page.locator("#pad")).to_have_value("Keep the night\nFind the light")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_rank_breakdown_matches_actual_points_and_is_visible_offline(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.get_by_role("button",name="30 common rhymes").tap()
        regret=page.locator('#results .w[data-w="regret"]')
        regret.tap()
        info=regret.locator("..").locator(".info")
        ranking=info.locator("details").filter(has_text="How this ranks")
        expect(ranking).to_have_attribute("open","")
        expect(ranking).to_contain_text("The common list selects")
        expect(ranking).to_contain_text("Sound strength +100")
        expect(ranking).to_contain_text("Same stress pattern +3")
        expect(ranking).to_contain_text("Best match points")
        ranking.locator("summary").tap()
        expect(ranking).not_to_have_attribute("open","")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        result=page.evaluate(r"""async()=>{
          const options=[{range:100},{range:0,kind:"Words"},{focus:"Beginning"},
            {focus:"Vowel echoes"},{kind:"My lyric lines",lyrics:"I still regret\nNever met\nBlue sky"}];
          let checked=0;
          for(const o of options){
            const {rows}=await SoundSearch.run("forget",o);
            for(const row of rows){
              if(!row.strength)continue;
              const factors=SoundSearch.ranking(row),sum=factors.reduce((total,[,pts])=>total+pts,0);
              if(Math.abs(sum-row.score)>1e-7||!factors.some(([n,v])=>n==="Sound strength"&&v===row.strength))
                throw Error("Ranking mismatch: "+row.word);
              checked++;
            }
          }
          return checked;
        }""")
        assert result>100


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_phrase_only_search_does_not_enumerate_word_dictionary(browser,site_url,scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async()=>{
          const W=soundData().W;
          const original=W.words;
          const fixtures=[
            ["forget",{range:100},"never met"],
            ["never met",{focus:"Vowel echoes"},"better yet"],
            ["cat",{focus:"Opening vowel"},null],
          ];
          // Warm the downloaded expression index, not the word candidate path.
          await SoundSearch.run("forget",{kind:"Phrases"});
          const scans=[];
          try{
            W.words=new Proxy(original,{get(target,property,receiver){
              if(property===Symbol.iterator||property==="forEach"||property==="map")
                scans.push(String(property));
              return Reflect.get(target,property,receiver);
            }});
            for(const [q,opts,expected] of fixtures){
              const {rows}=await SoundSearch.run(q,{...opts,kind:"Phrases"});
              if(rows.some(r=>r.record.conf!=="phrase")||
                 (expected&&!rows.some(r=>r.word===expected)))throw Error("Lost phrase "+q);
            }
            if(scans.length)throw Error("Phrase-only search enumerated dictionary: "+scans);
          } finally {W.words=original;}
        }""")


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("width", [320,412])
def test_empty_search_recovery_is_one_tap_and_preserves_writer_state(browser,site_url,scope,width):
    with browser.new_context(viewport={"width":width,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=cat")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.locator("#t-pad").tap()
        page.locator("#pad").fill("Keep the original verse")
        expect(page.locator("#padSaved")).to_have_text("Saved")
        page.locator("#t-rhymes").tap()
        page.locator('#results .star[data-save="hat"]').tap()
        expect(page.locator("#bankCount")).to_have_text("1")
        page.locator("#filters summary").tap()
        page.locator("#night").check()
        page.locator("#large").check()
        page.locator("#minl").fill("45")
        page.locator("#minl").press("Tab")
        page.locator("#maxl").fill("1")
        page.locator("#maxl").press("Tab")
        expect(page.locator("#status")).to_have_attribute("data-state","empty",timeout=30000)
        page.locator("#filters summary").tap()
        expect(page.locator("#resetSound")).to_be_hidden()
        recovery=page.locator("#recoverFilters")
        expect(recovery).to_be_visible()
        assert recovery.bounding_box()["height"]>=48
        recovery.tap()
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
        expect(page.locator("#recoverFilters")).to_have_count(0)
        expect(page.locator("#q")).to_have_value("cat")
        expect(page.locator("#t-rhymes")).to_be_focused()
        assert page.locator("#night").is_checked() and page.locator("#large").is_checked()
        expect(page.locator("#minl")).to_have_value("")
        expect(page.locator("#maxl")).to_have_value("")
        expect(page.locator("#bankCount")).to_have_text("1")
        page.locator("#t-pad").tap()
        expect(page.locator("#pad")).to_have_value("Keep the original verse")
        page.locator("#t-rhymes").tap()
        page.fill("#q","warmongering")
        page.press("#q","Enter")
        expect(page.locator("#status")).to_have_attribute("data-state","empty",timeout=30000)
        expect(page.locator("#recoverFilters")).to_have_count(0)
        page.get_by_role("button",name="30 common rhymes").tap()
        expect(page.locator("#recoverFullResults")).to_be_visible()
        page.locator("#recoverFullResults").tap()
        expect(page.locator('[data-rhyme-view="all"]')).to_have_attribute("aria-pressed","true")
        expect(page.locator("#recoverFullResults")).to_have_count(0)
        expect(page.locator("#q")).to_have_value("warmongering")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("font", ["default", "Arial", "DejaVu Sans"])
def test_rank_explanation_readable_at_phone_widths(browser, site_url, scope, font):
    """Real ranked detail, including numeric alignment and enlarged fallback text."""
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        if font!="default":
            page.add_style_tag(content=f'body,#results .info {{font-family:"{font}",sans-serif !important}}')
        page.get_by_role("button",name="30 common rhymes").tap()
        word=page.locator('#results .w[data-w="regret"]')
        word.tap()
        ranking=word.locator("..").locator(".rank-breakdown")
        expect(ranking).to_be_visible()
        expect(ranking).to_contain_text("Same stress pattern +3")
        original=ranking.inner_text()
        for large in (False,True):
            for dark in (False,True):
                page.evaluate("""({large,dark})=>{
                    for(const [id,value] of [['large',large],['night',dark]]){
                        const el=document.getElementById(id);if(el.checked!==value)el.click();
                    }}""",{"large":large,"dark":dark})
                for width in (320,360,412):
                    page.set_viewport_size({"width":width,"height":780})
                    metrics=ranking.evaluate("""e=>{
                        const bounds=e.getBoundingClientRect();
                        const rows=[...e.querySelectorAll('.rank-factors li,.rank-total')].map(row=>{
                            const [label,number]=row.children;
                            const l=label.getBoundingClientRect(),n=number.getBoundingClientRect();
                            const range=document.createRange();range.selectNodeContents(number);
                            return {right:n.right,left:l.left,labelRight:l.right,
                                numberLeft:n.left,lines:range.getClientRects().length,
                                numberWidth:n.width,scroll:number.scrollWidth,client:number.clientWidth};
                        });
                        return {left:bounds.left,right:bounds.right,rows,
                            overflow:document.documentElement.scrollWidth>innerWidth};
                    }""")
                    assert not metrics["overflow"],(scope,font,width,metrics)
                    rows=metrics["rows"]
                    assert len(rows)>=5
                    assert all(r["left"]>=metrics["left"]+9 and r["right"]<=metrics["right"]-9
                               and r["numberLeft"]>=r["labelRight"]+7
                               and r["lines"]==1 and r["scroll"]<=r["client"]+1 for r in rows),metrics
                    assert max(r["right"] for r in rows)-min(r["right"] for r in rows)<1,metrics
                    assert ranking.inner_text()==original
        ranking.locator("summary").tap()
        expect(ranking).not_to_have_attribute("open","")


@pytest.mark.parametrize("scope",["","phone/"])
def test_writer_insert_preserves_existing_punctuation_and_undo(browser,site_url,scope):
    """A saved/selected rhyme must not introduce embarrassing punctuation edits."""
    fixtures=[
        ("I remember the night.","night","I remember the regret."),
        ("I remember (night).","night","I remember (regret)."),
        ("I remember “night”.","night","I remember “regret”."),
        ('I remember "night".',"night",'I remember "regret".'),
        ("I remember night, then light","night","I remember regret, then light"),
        ("I remember night’s ending","night","I remember regret’s ending"),
        ("I remember night—then light","night","I remember regret—then light"),
        ("I remember the night","night","I remember the regret"),
        ("Keep original","","Keep original regret"),
        ('I said "night"',"",'I said "night" regret'),
        ("[Verse]\nI remember night!\nKeep the light","night","[Verse]\nI remember regret!\nKeep the light"),
    ]
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        row=page.locator('#results .w[data-w="regret"]')
        page.locator('#results .star[data-save="regret"]').tap()
        expect(page.locator("#bankCount")).to_have_text("1")
        for source in ("result","bank"):
            for original,selected,expected in fixtures:
                if page.locator("body").get_attribute("data-tab")!="pad":
                    page.locator("#t-pad").tap()
                pad=page.locator("#pad")
                pad.fill(original)
                expect(page.locator("#padSaved")).to_have_text("Saved")
                start=original.index(selected) if selected else len(original)
                pad.evaluate("(e,r)=>e.setSelectionRange(...r)",[start,start+len(selected)])
                if source=="result":
                    page.locator("#t-rhymes").tap()
                    if row.get_attribute("aria-expanded")!="true":
                        row.tap()
                    row.locator("..").locator('[data-insert="regret"]').tap()
                else:
                    if not page.locator("#padBankBox").evaluate("e=>e.open"):
                        page.locator("#padBankBox summary").tap()
                    page.locator('#padBank [data-insert="regret"]').tap()
                expect(pad).to_be_visible()
                expect(pad).to_have_value(expected)
                expect(page.locator("#padSaved")).to_have_text("Saved")
                page.get_by_role("button",name="Undo edit",exact=True).tap()
                expect(pad).to_have_value(original)
                expect(page.locator("#padSaved")).to_have_text("Saved")
        page.reload()
        expect(page.locator("#pad")).to_have_value(fixtures[-1][0],timeout=30000)
        expect(page.locator("#padBankCount")).to_have_text("1")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_homograph_sense_choice_directly_reachable_offline(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=does")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        for query,note,choices in (
            ("does","female deer", [("0","verb, stressed","buzz","rose"),
                                  ("2","female deer","rose","buzz")]),
            ("row","an argument",[("0","rowing or line of things","show","cow"),
                                ("1","argument","cow","show")])):
            page.fill("#q",query);page.press("#q","Enter")
            expect(page.locator("#status strong")).to_have_text(query)
            if not page.locator("#filters").evaluate("e=>e.open"):page.locator("#filters summary").tap()
            page.select_option("#kind","Words")
            page.locator("#range").press("Home")
            page.select_option("#pron","")
            page.locator("#filters summary").tap()
            expect(page.locator("#status")).to_contain_text(note)
            choose=page.get_by_role("button",name="Choose pronunciation",exact=True)
            for pron,label,hit,miss in choices:
                expect(choose).to_be_visible()
                assert choose.bounding_box()["height"]>=48
                choose.tap()
                expect(page.locator("#pron")).to_be_focused()
                expect(page.locator(f'#pron option[value="{pron}"]')).to_contain_text(label)
                page.select_option("#pron",pron)
                # Compare the complete exact set; do not rely on first-page rank.
                words=page.evaluate("""async ([q,pron])=>(await SoundSearch.run(q,{kind:"Words",range:0,pron})).rows.map(r=>r.word)""",[query,pron])
                assert hit in words and miss not in words,(query,pron,words)
                expect(choose).to_have_count(0)
                expect(page.locator("#q")).to_have_value(query)
                page.select_option("#pron","")
                page.locator("#filters summary").tap()
                expect(choose).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.locator("#t-pad").tap()
        page.locator("#pad").fill("does\nrow")
        page.locator("#padReadings summary").tap()
        page.select_option("#readingLine","0")
        expect(page.locator("#readingSound")).to_contain_text("female deer")
        expect(page.locator("#readingSound")).to_contain_text("verb, unstressed")
        page.select_option("#readingLine","1")
        expect(page.locator("#readingSound")).to_contain_text("argument")
        expect(page.locator("#pad")).to_have_value("does\nrow")


def test_compact_primary_and_phone_dictionary_bytes_match(site_url):
    import base64,hashlib
    from pathlib import Path
    root=Path(ROOT)/"site"
    primary=json.loads((root/"data/manifest.json").read_text())
    phone=json.loads((root/"phone/data/manifest.json").read_text())
    assert primary["phones"]==phone["phones"] and primary["words"]==phone["words"]
    assert primary["shards"]==phone["shards"]
    assert "|" not in primary["phones"] and " " not in primary["phones"]
    for index in range(primary["shards"]):
        name=f"data/words-{index}.json"
        data=(root/name).read_bytes()
        assert (root/"phone"/name).read_bytes()==data
        digest="sha256-"+base64.b64encode(hashlib.sha256(data).digest()).decode("ascii")
        assert primary["integrity"][name]==phone["integrity"][name]==digest
        assert primary["bytes"][name]==phone["bytes"][name]==len(data)


@pytest.mark.parametrize("scope",["","phone/"])
def test_echo_optimization_preserves_reference_results(browser,site_url,scope):
    import hashlib
    from pathlib import Path
    ledger=json.loads((Path(ROOT)/"docs/echo-optimization-p250.json").read_text())
    fmt="phone" if scope else "primary"
    reference=next(r for r in ledger["skip_keys"] if r["format"]==fmt and r["variant"]=="baseline" and r["width"]==320)
    pages=[(r["query"],r["options"]) for r in reference["rows"]]
    lexical=json.loads((Path(ROOT)/"docs/lexical-ranking-oracle-deltas-p343.json").read_text())["cases"]
    deltas={r["index"]:r for r in json.loads((Path(ROOT)/"docs/echo-p262-delta.json").read_text()) if r["format"]==fmt}
    assert set(deltas)=={4,5}
    review_deltas={r["index"]:r for r in json.loads((Path(ROOT)/"docs/echo-p274-delta.json").read_text()) if r["format"]==fmt}
    assert set(review_deltas)=={6}
    british_deltas={r["index"]:r for r in json.loads((Path(ROOT)/"docs/echo-p275-delta.json").read_text()) if r["format"]==fmt}
    assert set(british_deltas)=={5}
    inflection_deltas={r["index"]:r for r in json.loads((Path(ROOT)/"docs/echo-p279-delta.json").read_text()) if r["format"]==fmt}
    assert set(inflection_deltas)=={0,2,3,5,12}
    vocabulary_deltas={r["index"]:r for r in json.loads((Path(ROOT)/"docs/echo-p282-delta.json").read_text()) if r["format"]==fmt}
    assert set(vocabulary_deltas)=={6,11}
    reviewed_p285={r["index"]:r for r in json.loads((Path(ROOT)/"docs/echo-p285-delta.json").read_text()) if r["format"]==fmt}
    assert set(reviewed_p285)=={10}
    with browser.new_context(viewport={"width":320,"height":780},service_workers="block") as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
        result=page.evaluate("""async cases=>{
            const out=[];
            for(const [q,opts] of cases){
                const r=await SoundSearch.run(q,{focus:"Vowel echoes",...opts});
                out.push(r.rows.map(x=>[x.word,x.strength,x.score,x.raw,x.adjustedQuery,x.type]));
            }
            return out;
        }""",pages)
        for index,(observed,expected) in enumerate(zip(result,reference["rows"],strict=True)):
            # P339 deliberately aligned the two lexical score terms; invert only
            # its verified exact delta before replaying all older reference checks.
            if fmt=="phone":
                score_delta=lexical[f"echo|{index}"]
                assert score_delta["query"]==expected["query"] and score_delta["options"]=={"focus":"Vowel echoes",**expected["options"]}
                if not score_delta.get("unchanged"):
                    assert len(observed)==score_delta["count"]
                    assert hashlib.sha256(json.dumps(observed,ensure_ascii=False).encode()).hexdigest()==score_delta["new_py"]
                    assert sorted(score_delta["order"])==list(range(len(observed)))
                    observed=[observed[j][:] for j in score_delta["order"]]
                    for old_i,new_i,word,old_score,new_score,change in score_delta["scores"]:
                        assert score_delta["order"][old_i]==new_i and observed[old_i][0]==word and observed[old_i][2]==new_score
                        assert change in (-10,6) and abs(new_score-old_score-change)<1e-8
                        observed[old_i][2]=old_score
                    assert hashlib.sha256(json.dumps(observed,ensure_ascii=False).encode()).hexdigest()==score_delta["old_py"]
            updated=reviewed_p285.get(index)
            if updated:
                assert updated["query"]==expected["query"]=="water" and updated["options"]==expected["options"]
                assert updated["before"]==expected["count"]==updated["after"]==len(observed)
                assert updated["original_digest"]==expected["sha256"]
                assert [x["row"][0] for x in updated["prior_rows"]]==["footballer"]
                assert [x["row"][0] for x in updated["current_rows"]]==["footballer"]
                assert all(observed[r["index"]]==r["row"] for r in updated["current_rows"])
                assert hashlib.sha256(json.dumps(observed,ensure_ascii=False).encode()).hexdigest()==updated["current_digest"]
                positions={r["index"] for r in updated["current_rows"]}
                observed=[r for j,r in enumerate(observed) if j not in positions]
                for r in updated["prior_rows"]:observed.insert(r["index"],r["row"])
            vocabulary=vocabulary_deltas.get(index)
            if vocabulary:
                assert vocabulary["query"]==expected["query"] and vocabulary["options"]==expected["options"]
                prior=review_deltas.get(index)
                assert vocabulary["before"]==(prior["after"] if prior else expected["count"])
                assert vocabulary["original_digest"]==(prior["current_digest"] if prior else expected["sha256"])
                assert not vocabulary["prior_rows"]
                inserted=vocabulary["current_rows"]
                assert [r["row"][0] for r in inserted]==["cookery" if index==6 else "batsman"]
                assert len(observed)==vocabulary["after"] and all(observed[r["index"]]==r["row"] for r in inserted)
                assert hashlib.sha256(json.dumps(observed,ensure_ascii=False).encode()).hexdigest()==vocabulary["current_digest"]
                positions={r["index"] for r in inserted}
                observed=[r for j,r in enumerate(observed) if j not in positions]
            inflection=inflection_deltas.get(index)
            if inflection:
                assert inflection["query"]==expected["query"] and inflection["options"]==expected["options"]
                prior=british_deltas.get(index)
                assert inflection["before"]==(prior["after"] if prior else expected["count"])
                assert inflection["original_digest"]==(prior["current_digest"] if prior else expected["sha256"])
                assert not inflection["prior_rows"]
                inserted=inflection["current_rows"]
                assert [r["row"][0] for r in inserted]==["criticising" if index==5 else "remastering"]
                assert len(observed)==inflection["after"] and all(observed[r["index"]]==r["row"] for r in inserted)
                assert hashlib.sha256(json.dumps(observed,ensure_ascii=False).encode()).hexdigest()==inflection["current_digest"]
                positions={r["index"] for r in inserted}
                observed=[r for j,r in enumerate(observed) if j not in positions]
            british=british_deltas.get(index)
            if british:
                assert british["query"]==expected["query"] and british["options"]==expected["options"]
                assert british["before"]==deltas[index]["after"] and british["original_digest"]==deltas[index]["current_digest"]
                assert not british["prior_rows"]
                inserted=british["current_rows"]
                assert [r["row"][0] for r in inserted]==["organising","analysing"]
                assert len(observed)==british["after"] and all(observed[r["index"]]==r["row"] for r in inserted)
                assert hashlib.sha256(json.dumps(observed,ensure_ascii=False).encode()).hexdigest()==british["current_digest"]
                positions={r["index"] for r in inserted}
                observed=[r for j,r in enumerate(observed) if j not in positions]
            review=review_deltas.get(index)
            if review:
                assert review["query"]==expected["query"] and review["options"]==expected["options"]
                assert review["before"]==expected["count"] and review["original_digest"]==expected["sha256"]
                assert not review["prior_rows"]
                inserted=review["current_rows"]
                assert [r["row"][0] for r in inserted]==["cybersecurity","positivity","cryptocurrency"]
                assert len(observed)==review["after"]
                assert all(observed[r["index"]]==r["row"] for r in inserted)
                assert hashlib.sha256(json.dumps(observed,ensure_ascii=False).encode()).hexdigest()==review["current_digest"]
                positions={r["index"] for r in inserted}
                observed=[r for j,r in enumerate(observed) if j not in positions]
            delta=deltas.get(index)
            if delta:
                assert delta["query"]==expected["query"] and delta["options"]==expected["options"]
                assert delta["before"]==expected["count"] and delta["original_digest"]==expected["sha256"]
                assert not delta["removed"] and len(delta["added"])==1
                added=delta["added"][0]
                assert added["row"][0]==({4:"good-for-nothing",5:"drive-in"}[index])
                assert len(observed)==delta["after"] and observed[added["index"]]==added["row"]
                assert hashlib.sha256(json.dumps(observed,ensure_ascii=False).encode()).hexdigest()==delta["current_digest"]
                observed=observed[:added["index"]]+observed[added["index"]+1:]
            digest=hashlib.sha256(json.dumps(observed,ensure_ascii=False).encode()).hexdigest()
            assert len(observed)==expected["count"] and digest==expected["sha256"],(scope,expected["query"],expected["options"])


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_forget_loanwords_offline(browser,site_url,scope):
    fixtures={
        "briquette":"B R IH0 K EH1 T", "coquette":"K OW0 K EH1 T",
        "cuvette":"K Y UW0 V EH1 T", "galette":"G AH0 L EH1 T",
        "raclette":"R AE0 K L EH1 T", "soubrette":"S UW0 B R EH1 T",
        "noisette":"N W AH0 Z EH1 T", "beignet":"B EH2 N Y EY1",
    }
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        result=page.evaluate("""async fixtures=>{
          const {W}=soundData();
          const opts={range:0,mode:"Rhymes only",focus:"End rhyme",kind:"Words"};
          const words=await SoundSearch.run("forget",opts);
          const exact=new Set(words.rows.map(r=>r.word));
          for(const [w,reading] of Object.entries(fixtures)){
            const record=W.info.get(w);
            if(!record||record.conf!=="dict"||!record.prons.some(p=>p.join(" ")===reading))
              throw Error("Unverified reading "+w);
            if(exact.has(w)!==(w!=="beignet"))throw Error("Strict membership "+w);
            const reverse=await SoundSearch.run(w,opts);
            if(reverse.rows.some(r=>r.word==="forget")!==(w!=="beignet"))
              throw Error("Reverse strict membership "+w);
          }
          return exact.size;
        }""",fixtures)
        assert result>=7
        page.locator("#filters summary").tap()
        page.select_option("#kind","Words")
        page.select_option("#sort","alpha")
        page.locator("#range").press("Home")
        page.locator("#filters summary").tap()
        row=page.locator('#results [data-w="cuvette"]')
        expect(row).to_be_visible(timeout=30000)
        row.tap()
        expect(row.locator("..").locator(".info")).to_contain_text("Merriam-Webster")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_names_and_phrase_omissions_offline(browser,site_url,scope):
    phrases={"bad debt","cold sweat","chess set","not yet"}
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async phrases=>{
          const words=await SoundSearch.run("forget",{kind:"Words",range:0,mode:"Rhymes only"});
          const names=await SoundSearch.run("forget",{kind:"Words",range:0,mode:"Rhymes only",names:true});
          for(const w of ["annette","babette"]){
            if(words.rows.some(r=>r.word===w)||!names.rows.some(r=>r.word===w&&r.strength===100))
              throw Error("Name opt-in "+w);
            const {W}=soundData();
            if(!W.lex.caseOnly.has(w)||!W.lex.reviewedWords.get(w).names_only)throw Error("Name classification "+w);
          }
          const exact=await SoundSearch.run("forget",{kind:"Phrases",range:0,mode:"Rhymes only"});
          for(const w of phrases){
            if(!exact.rows.some(r=>r.word===w&&r.strength===100))throw Error("Phrase "+w);
            const reverse=await SoundSearch.run(w,{kind:"Words",range:0,mode:"Rhymes only"});
            if(!reverse.rows.some(r=>r.word==="forget"&&r.strength===100))throw Error("Reverse "+w);
          }
        }""",sorted(phrases))
        page.locator("#filters summary").tap()
        page.select_option("#kind","Words")
        page.select_option("#sort","alpha")
        page.locator("#range").press("Home")
        page.check("#names")
        row=page.locator('#results [data-w="annette"]')
        expect(row).to_be_visible(timeout=30000)
        expect(row).to_contain_text("Annette")
        expect(row).to_contain_text("Proper name")
        row.tap()
        expect(row.locator("..").locator(".info")).to_contain_text("Oxford Learner’s Dictionaries")
        page.uncheck("#names")
        expect(row).to_have_count(0)
        page.select_option("#kind","Phrases")
        expect(page.locator('#results [data-w="bad debt"]')).to_be_visible(timeout=30000)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_ai_pad_stale_suggestion_cannot_insert_into_changed_vocabulary(browser,site_url,scope):
    calls=[]
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        def mock_worker(route):
            calls.append(json.loads(route.request.post_data))
            route.fulfill(status=200,content_type="application/json",
                headers={"Access-Control-Allow-Origin":"*"},
                body=json.dumps({"lines":["Our footprints fading as we go"],"model":"synthetic-fixture",**({"sense":[9]} if len(calls)==1 else {})}))
        page.route("https://rhymer-ai.mock.invalid/**",mock_worker)
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.evaluate("""()=>{
          window.rankRequests=[];
          const original=window.fetch;
          window.fetch=(url,init)=>{
            if(String(url).includes("api/rank_lines"))window.rankRequests.push(JSON.parse(init.body));
            return original(url,init);
          };
        }""")
        page.tap("#t-pad")
        pad=page.locator("#pad")
        original="[Verse]\nI ain't ashamed of my vernacular\nwalking through the falling snow"
        pad.fill(original)
        pad.evaluate("el=>el.setSelectionRange(el.value.length,el.value.length)")
        page.tap("#padAI")
        ai=page.locator("#aiPad")
        expect(ai).to_have_attribute("data-state","done",timeout=30000)
        expect(pad).to_have_value(original)
        assert len(calls)==1 and calls[0]["context"]=="[Verse]\nI ain't ashamed of my vernacular"
        assert "snapshot" not in calls[0] and "anchor" not in calls[0]
        assert page.evaluate("window.rankRequests.at(-1).sense")==[9]
        button=ai.locator(".ins").first
        inserted=button.get_attribute("data-t")
        changed="[New verse]\nUnapologetically verbose\n"+original
        pad.fill(changed)
        button.tap()
        expect(pad).to_have_value(changed,timeout=1200)
        expect(ai.get_by_role("alert")).to_contain_text("Your draft changed")
        assert len(calls)==1
        pad.evaluate("el=>el.setSelectionRange(el.value.length,el.value.length)")
        ai.locator(".aimore").tap()
        expect(ai).to_have_attribute("data-state","done",timeout=30000)
        assert len(calls)==2 and "Unapologetically verbose" in calls[1]["context"]
        assert "snapshot" not in calls[1] and "anchor" not in calls[1]
        assert "exclude" not in calls[1] and "seed" not in calls[1]
        assert not page.evaluate("Object.hasOwn(window.rankRequests.at(-1), 'sense')")
        expect(pad).to_have_value(changed)
        ai.locator(".ins").first.tap()
        expect(pad).to_have_value(changed+"\n"+inserted)
        assert pad.input_value().splitlines()[:-1]==changed.splitlines()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_tail_key_direct_callback_and_reused_anchor_equivalence(browser,site_url,scope,engine):
    with browser.new_context(viewport={"width":360,"height":800},service_workers="block") as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        count=page.evaluate("""()=>{
          const {W,keys,tail,segments,isV,strip}=soundData();
          const family={};
          for(const [key,phones] of Object.entries({STOP_V:"B D G",STOP_U:"P T K",FRIC_V:"V DH Z ZH",FRIC_U:"F TH S SH HH",NAS:"M N NG",LIQ:"L R",AFF:"CH JH",GLD:"W Y"}))
            for(const phone of phones.split(" "))family[phone]=key;
          const oldTail=ph=>{
            for(const marker of ["1","2"]){let i=-1;ph.forEach((p,j)=>{if(p.endsWith(marker))i=j});if(i>=0)return ph.slice(i)}
            let i=-1;ph.forEach((p,j)=>{if(isV(p))i=j});return i>=0?ph.slice(i):ph;
          };
          const oldKeys=ph=>{
            const raw=oldTail(ph),t=raw.map(strip);
            return {perfect:t.join(" "),family:t.map(p=>isV(p)?p:(family[p]||p)).join(" "),
              asson:(raw.some(p=>/[12]$/.test(p))?"":"u:")+t.filter(isV).join(" "),
              conson:t.map(p=>isV(p)?"*":p).join(" ")};
          };
          const oldSegments=ph=>{let out=[];for(const p of oldTail(ph).map(strip)){if(isV(p))out.push([]);else if(out.length)out.at(-1).push(p)}return out};
          const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
          let n=0;
          for(const [word,r] of W.info){
            // Map callbacks supply index and array as extra parameters.
            const keyCallbacks=r.prons.map(keys),segmentCallbacks=r.prons.map(segments);
            for(const [i,ph] of r.prons.entries()){
              const raw=tail(ph),k=oldKeys(ph),sg=oldSegments(ph);
              if(!equal(raw,oldTail(ph))||!equal(keys(ph),k)||!equal(keyCallbacks[i],k)||
                !equal(keys(ph,raw),k)||!equal(segments(ph),sg)||!equal(segmentCallbacks[i],sg)||
                !equal(segments(ph,raw),sg))throw Error("Rhyme key differs: "+word+" "+i);
              n++;
            }
          }
          return n;
        }""")
        assert count==sum(len(row["prons"]) for row in engine.info.values())


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_instrument_and_self_possessive_rhymes_offline(browser,site_url,scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=didgeridoo")
        expect(page.locator("#status strong")).to_have_text("didgeridoo",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async ()=>{
          const {W}=soundData();
          const opts={kind:"Words",range:0,mode:"Rhymes only"};
          async function exact(query,more={}) {
            const q=await SoundSearch.run(query,{...opts,...more});
            return [q,new Set(q.rows.map(r=>r.word))]
          }
          for(const instrument of ["didgeridoo","didjeridoo"]){
            const [q,rows]=await exact(instrument,{pron:"0"});
            const info=W.info.get(instrument);
            if(!info||info.conf!=="dict"||q.estimated||!q.variants.some(p=>p.join(" ")==="D IH2 JH ER0 IY0 D UW1"))
              throw Error("Unverified instrument "+instrument);
            if(!rows.has("blue")||!rows.has("true")||rows.has("go")||rows.has("joe"))
              throw Error("Wrong instrument ending "+instrument);
          }
          const [,blue]=await exact("blue");
          if(!blue.has("didgeridoo")||!blue.has("didjeridoo"))throw Error("Reverse instrument rhyme");
          const [,plural]=await exact("didgeridoos");
          if(!plural.has("shoes")||plural.has("goes"))throw Error("Wrong plural sound");
          for(const q of ["fields","fields'"]){
            const [,rows]=await exact(q);
            if(rows.has("fields")||rows.has("fields'")||!rows.has("yields"))throw Error("Possessive self rhyme "+q);
          }
          const [,rain]=await exact("rain",{range:24});
          if(!rain.has("pain"))throw Error("Ordinary rhyme lost");
        }""")
        page.locator("#filters summary").tap()
        page.select_option("#kind","Words")
        page.select_option("#sort","alpha")
        page.locator("#range").press("Home")
        page.locator("#filters summary").tap()
        row=page.locator('#results [data-w="blue"]')
        expect(row).to_be_visible(timeout=30000)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_music_terms_p259_offline(browser,site_url,scope):
    words=["theremin","tabla","bouzouki","balalaika","cimbalom","cymbalom",
           "kalimba","gamelan","castanet","castanets","ocarina","euphonium","vibraphone","djembe"]
    from pathlib import Path
    source=json.loads((Path(ROOT)/"data/reviewed-words.json").read_text())
    readings={w:source[w]["phones"] for w in words}
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=ocarina")
        expect(page.locator("#status strong")).to_have_text("ocarina",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async readings=>{
          const {W,verifiedResultWord}=soundData();
          for(const [w,p] of Object.entries(readings)){
            const i=W.info.get(w),r=W.lex.reviewedWords.get(w);
            if(!i||i.conf!==(w==="castanets"?"derived":"dict")||i.prons[0].join(" ")!==p||!verifiedResultWord(w)||!r?.url)
              throw Error("Unverified reading "+w);
          }
          async function exact(w){
            const result=await SoundSearch.run(w,{kind:"Words",range:0,mode:"Rhymes only"});
            return new Set(result.rows.map(r=>r.word));
          }
          for(const [a,b] of [["ocarina","ballerina"],["castanets","regrets"],["cimbalom","cymbalom"],["didgeridoo","didjeridoo"],["corvee","corvée"]]){
            if(!(await exact(a)).has(b)||!(await exact(b)).has(a))throw Error("Missing reciprocal "+a+" "+b);
          }
        }""",readings)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope",["","phone/"])
def test_writer_retains_authored_punctuation_and_internal_vocabulary_p261(browser,site_url,scope):
    calls=[]
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        candidate="'Cause I ain’t lettin’ xylovance go"
        def mock_worker(route):
            if route.request.method=="OPTIONS":
                return route.fulfill(status=204,headers={"Access-Control-Allow-Origin":"*",
                    "Access-Control-Allow-Methods":"POST","Access-Control-Allow-Headers":"Content-Type"})
            calls.append(json.loads(route.request.post_data))
            route.fulfill(status=200,content_type="application/json",headers={"Access-Control-Allow-Origin":"*"},
                body=json.dumps({"lines":[candidate],"sense":[9],"model":"synthetic-fixture"}))
        page.route("https://rhymer-ai.mock.invalid/**",mock_worker)
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.tap("#t-pad")
        original="I’m not ashamed of xylovance\nI keep on lettin’ the memories flow"
        pad=page.locator("#pad")
        pad.fill(original)
        pad.evaluate("el=>el.setSelectionRange(el.value.length,el.value.length)")
        assert calls==[]
        page.tap("#padAI")
        box=page.locator("#aiPad")
        expect(box).to_have_attribute("data-state","done",timeout=30000)
        expect(pad).to_have_value(original)
        assert len(calls)==1 and calls[0]["context"]==original.split("\n")[0]
        assert calls[0]["line"]==original.split("\n")[1]
        insert=box.locator(".ins").first
        expect(insert).to_be_visible()
        assert insert.get_attribute("data-t")==candidate
        insert.tap()
        expect(pad).to_have_value(original+"\n"+candidate)


@pytest.mark.parametrize("scope",["","phone/"])
def test_source_reviewed_wordnet_hyphen_omissions_p262(browser,site_url,scope):
    from pathlib import Path
    source=json.loads((Path(ROOT)/"data/reviewed-words.json").read_text())
    words=["hard-on","good-for-nothing","walkie-talkie","small-time","open-minded","head-on",
             "modern-day","single-handedly","yo-yo","hide-and-seek","sit-down","warm-up","fifty-fifty",
             "run-in","drive-in","half-brother","all-powerful","would-be","high-class","award-winning",
             "know-it-all","boo-boo","in-between","show-off","off-key","top-notch","two-faced","self-pity","ice-cold"]
    records={w:[source[w]["phones"],*source[w].get("alternate_phones",[])] for w in words}
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=open-minded")
        expect(page.locator("#status strong")).to_have_text("open-minded",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async records=>{
          const {W,verifiedResultWord}=soundData();
          for(const [w,p] of Object.entries(records)){
            const item=W.info.get(w);
            if(!item||item.conf!=="dict"||JSON.stringify(item.prons.map(x=>x.join(" ")))!==JSON.stringify(p)||!verifiedResultWord(w))
              throw Error("Missing verified compound "+w);
            if(!W.lex.reviewedWords.get(w)?.url)throw Error("No source "+w);
          }
          async function exact(w,extra={}){
            const answer=await SoundSearch.run(w,{kind:"Words",range:0,mode:"Rhymes only",...extra});
            return new Set(answer.rows.map(r=>r.word));
          }
          for(const [a,b] of [["open-minded","blinded"],["hide-and-seek","unique"],["in-between","green"],
            ["off-key","free"],["top-notch","watch"],["two-faced","waste"],["ice-cold","old"],["head-on","con"],["high-class","pass"]]){
            if(!(await exact(a)).has(b)||!(await exact(b)).has(a))throw Error("Missing reciprocal "+a+" "+b);
          }
          for(const w of ["hard-on","hardon","hard‑on","hard‐on"]){
            if(!SoundSearch.hasProfanity(w))throw Error("Missing clean filter "+w);
          }
          for(const w of ["hard on","hard one","hardness","cordon","chardonnay"]){
            if(SoundSearch.hasProfanity(w))throw Error("False clean filter "+w);
          }
        }""",records)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope",["","phone/"])
def test_reviewed_closed_compounds_and_input_alias_p263(browser,site_url,scope,engine):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=inbetween")
        expect(page.locator("#status strong")).to_have_text("inbetween",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async ()=>{
          const {W,verifiedResultWord}=soundData();
          const words={showoff:"derived",smalltime:"derived",booboo:"derived",singlehandedly:"dict",
            awardwinning:"derived",topnotch:"dict","rip-off":"dict",ripoff:"dict",warmup:"dict"};
          for(const [w,confidence] of Object.entries(words)){
            const record=W.lex.reviewedWords.get(w);
            if(!record?.url||W.info.get(w)?.conf!==confidence||!verifiedResultWord(w)||!W.info.get(w).prons.some(p=>p.join(" ")===record.phones))
              throw Error("Unverified alternate "+w);
          }
          const query=await SoundSearch.run("inbetween",{kind:"Words",range:0});
          if(query.estimated||query.informal||!query.spellingAssisted||!query.variants.some(p=>p.join(" ")==="IH2 N B IH0 T W IY1 N")||!query.rows.some(r=>r.word==="green"))
            throw Error("Input alias failed");
          if(W.lex.aliases.get("inbetween")!=="in-between"||verifiedResultWord("inbetween"))
            throw Error("Misspelling was promoted");
          for(const w of ["headon","wouldbe","highfive","highclass"]){
            if(W.lex.aliases.has(w)||verifiedResultWord(w))throw Error("Unsupported promotion "+w);
          }
          const reverse=await SoundSearch.run("green",{kind:"Words",range:0});
          if(reverse.rows.some(r=>r.word==="inbetween"))throw Error("Misspelling leaked");
        }""")
        assert page.evaluate("()=>Object.fromEntries(soundData().W.lex.aliases)")==engine.lookup_aliases
        expect(page.locator("#status")).to_contain_text("Spelling assistance")
        expect(page.locator("#status")).not_to_contain_text("Informal reading")
        expect(page.locator("#q")).to_have_value("inbetween")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope",["","phone/"])
def test_unmeasured_frequency_is_not_claimed_rare_p265(browser,site_url,scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=blinded")
        expect(page.locator("#status strong")).to_have_text("blinded",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.tap("#filters summary")
        expect(page.locator("label").filter(has=page.locator("#rare"))).to_contain_text("Rare or unmeasured words")
        page.select_option("#kind","Words")
        page.locator("#range").press("Home")
        page.check("#rare")
        page.tap("#filters summary")
        row=page.locator('#results [data-w="open-minded"]')
        expect(row).to_be_visible(timeout=30000)
        expect(row).to_contain_text("Frequency not measured")
        expect(row).not_to_contain_text("Low frequency")
        row.tap()
        expect(row.locator("..").locator(".info")).to_contain_text("Popularity not measured")
        page.tap("#filters summary")
        page.uncheck("#rare")
        page.select_option("#freq","2")
        expect(row).to_have_count(0)
        page.select_option("#freq","")
        page.check("#rare")
        page.tap("#filters summary")
        page.fill("#q","watch")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("watch",timeout=60000)
        # Use the same underlying exact result membership for measured words.
        page.evaluate("""async ()=>{
          const {W}=soundData();
          const exact={kind:"Words",range:0,rare:true};
          const q=await SoundSearch.run("watch",exact);
          if(!q.rows.some(r=>r.word==="topnotch"&&r.record.freq>0&&r.record.freq<3))
            throw Error("Measured low-frequency compound missing");
          const q2=await SoundSearch.run("blinded",{kind:"Words",range:0,rare:true});
          if(!q2.rows.some(r=>r.word==="open-minded"&&r.record.freq===0))
            throw Error("Unmeasured verified compound missing");
        }""")
        # Sort alphabetically and use explicit beginning sound to keep the row in the first batch.
        page.tap("#filters summary")
        page.fill("#start","T")
        page.select_option("#sort","alpha")
        page.tap("#filters summary")
        top=page.locator('#results [data-w="topnotch"]')
        expect(top).to_be_visible(timeout=30000)
        expect(top).to_contain_text("Low frequency")
        expect(top).not_to_contain_text("Frequency not measured")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope",["","phone/"])
def test_reviewed_nonhyphenated_wordnet_omissions_p267(browser,site_url,scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=balagan")
        expect(page.locator("#status strong")).to_have_text("balagan",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async ()=>{
          const {W,verifiedResultWord}=soundData();
          const expected={balagan:["B AA0 L AA0 G AA1 N"],oyabun:["OY1 AH0 B UH2 N","OW1 Y AH0 B UH2 N"]};
          for(const [w,phones] of Object.entries(expected)){
            const item=W.info.get(w),source=W.lex.reviewedWords.get(w);
            if(!item||item.conf!=="dict"||item.freq!==0||!verifiedResultWord(w)||
              JSON.stringify(item.prons.map(p=>p.join(" ")))!==JSON.stringify(phones)||
              !source?.url||!source?.meaning)throw Error("Invalid verified loanword "+w);
          }
          async function exact(w){
            const result=await SoundSearch.run(w,{kind:"Words",range:0,mode:"Rhymes only"});
            return result.rows.map(r=>r.word);
          }
          if(!(await exact("con")).includes("balagan")||!(await exact("balagan")).includes("con"))
            throw Error("Missing reciprocal verified AA rhyme");
          if((await exact("bun")).includes("oyabun")||(await exact("oyabun")).includes("bun"))
            throw Error("False AH rhyme with UH ending");
        }""")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize("scope",["","phone/"])
def test_explicit_local_playback_voice_p268(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":760},has_touch=True) as context:
        page=context.new_page()
        page.add_init_script("""
          window.spoken=[]; window.voiceCatalog=[
            {voiceURI:"network",name:"Network English",lang:"en-US",localService:false},
            {voiceURI:"french",name:"French local",lang:"fr-FR",localService:true},
            {voiceURI:"us",name:"US local",lang:"en-US",localService:true},
            {voiceURI:"uk",name:"UK local",lang:"en-GB",localService:true}
          ];
          const synth=new EventTarget();
          synth.getVoices=()=>voiceCatalog;
          synth.cancel=()=>{};
          synth.speak=u=>{window.lastUtterance=u;spoken.push([u.text,u.voice?.voiceURI,u.lang]);};
          Object.defineProperty(window,"speechSynthesis",{value:synth});
          window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};
        """)
        page.goto(site_url+scope+"?w=night")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.tap("[data-w='light']")
        details=page.locator(".info")
        voice=details.get_by_role("combobox",name="Playback voice")
        expect(voice).to_be_visible(timeout=3000)
        expect(voice).to_contain_text("US local")
        expect(voice).to_contain_text("UK local")
        expect(voice).not_to_contain_text("Network English")
        expect(voice).not_to_contain_text("French local")
        assert voice.evaluate("el=>el.getBoundingClientRect().height>=44")
        voice.focus()
        expect(voice).to_be_focused()
        voice.press("End")
        expect(voice.locator("option:checked")).to_have_text("UK local · en-GB")
        details.get_by_role("button",name="Hear word").tap()
        assert page.evaluate("spoken")==[["light","uk","en-GB"]]
        page.tap("[data-w='light']")
        page.tap("[data-w='right']")
        voice=page.locator(".info").get_by_label("Playback voice")
        expect(voice.locator("option:checked")).to_have_text("UK local · en-GB")
        page.tap("#t-pad")
        page.fill("#pad","my light")
        page.tap("#t-rhymes")
        page.tap("#filters summary")
        page.select_option("#kind","My lyric lines")
        page.tap("#filters summary")
        page.tap("[data-w='my light']")
        details=page.locator(".info")
        voice=details.get_by_label("Playback voice")
        expect(voice.locator("option:checked")).to_have_text("UK local · en-GB")
        details.get_by_role("button",name="Hear line").tap()
        assert page.evaluate("spoken")[-1]==["my light","uk","en-GB"]
        page.evaluate("voiceCatalog=voiceCatalog.filter(v=>v.voiceURI!=='uk');speechSynthesis.dispatchEvent(new Event('voiceschanged'))")
        expect(voice.locator("option:checked")).to_have_text("Selected local voice unavailable")
        details.get_by_role("button",name="Hear line").tap()
        assert len(page.evaluate("spoken"))==2
        expect(details.locator("[role=status]")).to_contain_text("Selected local voice unavailable")
        voice.select_option(label="Automatic (local preferred)")
        details.get_by_role("button",name="Hear line").tap()
        assert page.evaluate("spoken")[-1]==["my light","us","en-US"]
        page.evaluate("voiceCatalog=voiceCatalog.filter(v=>!v.localService||v.lang==='fr-FR');speechSynthesis.dispatchEvent(new Event('voiceschanged'))")
        details.get_by_role("button",name="Hear line").tap()
        assert len(page.evaluate("spoken"))==3
        expect(details.locator("[role=status]")).to_contain_text("local English voice")
        page.evaluate("voiceCatalog.push({voiceURI:'au',name:'Australian local',lang:'en-AU',localService:true});speechSynthesis.dispatchEvent(new Event('voiceschanged'))")
        expect(voice).to_contain_text("Australian local")
        details.get_by_role("button",name="Hear line").tap()
        assert page.evaluate("spoken")[-1]==["my light","au","en-AU"]
        page.evaluate("lastUtterance.onerror({error:'voice-unavailable'})")
        expect(details.locator("[role=status]")).to_have_text("Voice unavailable. Try again.")
        page.evaluate("window.previousUtterance=lastUtterance")
        details.get_by_role("button",name="Hear line").tap()
        page.evaluate("previousUtterance.onerror({error:'voice-unavailable'});lastUtterance.onerror({error:'canceled'})")
        expect(details.locator("[role=status]")).to_be_empty()
        for width in (320,360,412):
            page.set_viewport_size({"width":width,"height":760})
            assert voice.evaluate("el=>el.getBoundingClientRect().height>=44")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope",["","phone/"])
def test_successful_snapshot_cancels_redundant_timer_p269(browser,site_url,scope):
    with browser.new_context(viewport={"width":360,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.add_init_script("""
          window.snapshotTimers=new Map();
          const originalSet=window.setTimeout.bind(window),originalClear=window.clearTimeout.bind(window);
          window.setTimeout=(fn,delay,...args)=>{
            if(delay!==12000)return originalSet(fn,delay,...args);
            let id;
            const fire=()=>{snapshotTimers.delete(id);fn(...args);};
            id=originalSet(fire,delay);
            snapshotTimers.set(id,()=>{originalClear(id);fire();});
            return id;
          };
          window.clearTimeout=id=>{snapshotTimers.delete(id);originalClear(id);};
          window.snapshotFail=false;
          const write=Storage.prototype.setItem;
          Storage.prototype.setItem=function(key,value){
            if(snapshotFail&&key.endsWith("rhymer-snapshots-v1"))throw new DOMException("Full","QuotaExceededError");
            return write.call(this,key,value);
          };
        """)
        page.goto(site_url+scope+"?w=night")
        expect(page.locator("#status strong")).to_have_text("night",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.tap("#t-pad")
        first="I see the light"
        page.fill("#pad",first)
        assert page.evaluate("snapshotTimers.size")==1
        page.evaluate("""Object.defineProperty(document,"hidden",{configurable:true,value:true});
                         document.dispatchEvent(new Event("visibilitychange"));""")
        assert page.evaluate("snapshotTimers.size")==0
        key=("phone-" if scope else "")+"rhymer-snapshots-v1"
        assert page.evaluate("key=>JSON.parse(localStorage.getItem(key))[0].text",key)==first
        page.evaluate("""Object.defineProperty(document,"hidden",{configurable:true,value:false});
                         document.dispatchEvent(new Event("visibilitychange"));""")
        second="I remember the night"
        page.fill("#pad",second)
        assert page.evaluate("snapshotTimers.size")==1
        page.evaluate("""snapshotFail=true;
                         Object.defineProperty(document,"hidden",{configurable:true,value:true});
                         document.dispatchEvent(new Event("visibilitychange"));""")
        assert page.evaluate("snapshotTimers.size")==1
        expect(page.locator("#versions [role=status]")).to_contain_text("Version not saved")
        assert page.evaluate("key=>JSON.parse(localStorage.getItem(key))[0].text",key)==first
        page.evaluate("snapshotFail=false;[...snapshotTimers.values()][0]()")
        assert page.evaluate("snapshotTimers.size")==0
        assert page.evaluate("key=>JSON.parse(localStorage.getItem(key))[0].text",key)==second
        page.evaluate("""Object.defineProperty(document,"hidden",{configurable:true,value:false});
                         document.dispatchEvent(new Event("visibilitychange"));""")
        third="I follow the glow"
        page.fill("#pad",third)
        assert page.evaluate("snapshotTimers.size")==1
        page.tap("#versions summary")
        page.tap("#snapshot")
        assert page.evaluate("snapshotTimers.size")==0
        assert page.evaluate("key=>JSON.parse(localStorage.getItem(key))[0]",key)["manual"] is True
        assert page.evaluate("key=>JSON.parse(localStorage.getItem(key))[0].text",key)==third
        page.fill("#pad","I keep the song")
        assert page.evaluate("snapshotTimers.size")==1
        page.evaluate("window.dispatchEvent(new Event('pagehide'))")
        assert page.evaluate("snapshotTimers.size")==0
        assert page.evaluate("key=>JSON.parse(localStorage.getItem(key))[0].text",key)=="I keep the song"
        expect(page.locator("#pad")).to_have_value("I keep the song")


@pytest.mark.parametrize("scope",["","phone/"])
@pytest.mark.parametrize("count",[2,30])
def test_draft_history_tap_stable_during_late_cold_analysis_p270(browser,site_url,scope,count):
    """Release the real analysis response between touchStart and touchEnd."""
    draft="[Verse]\nA synthetic private line" if count==2 else "\n".join("I see the light" for _ in range(count))
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True,is_mobile=True) as context:
        page=context.new_page()
        page.add_init_script("""(()=>{
          let raw=window.fetch,release;
          window.heldAnalysis=0;
          const gate=new Promise(r=>release=r);
          window.releaseAnalysis=release;
          Object.defineProperty(window,"fetch",{configurable:true,get:()=>raw,set:fn=>{
            raw=async function(...args){
              const result=await fn.apply(this,args);
              const url=String(args[0]?.url||args[0]);
              if(sessionStorage.getItem("testHoldAnalysis")==="yes"&&url.includes("api/analyze")){
                heldAnalysis++;await gate;
              }
              return result;
            };
          }});
          window.analysisTapTrace=[];
          for(const kind of ["pointerdown","click","toggle"]){
            document.addEventListener(kind,e=>analysisTapTrace.push([kind,e.target.tagName,e.target.id,
              document.querySelector("#versions")?.open,scrollY]),true);
          }
        })()""")
        cdp=context.new_cdp_session(page)
        page.goto(site_url+scope+"#pad")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        page.evaluate("window.RHYME_READY")
        page.fill("#pad",draft)
        expect(page.locator("#padLines li")).to_have_count(count,timeout=30000)
        page.evaluate("sessionStorage.setItem('testHoldAnalysis','yes')")
        context.set_offline(True)
        page.reload()
        expect(page.locator("#pad")).to_have_value(draft)
        page.wait_for_function("heldAnalysis>0",timeout=60000)
        assert page.locator("#padLines li").count()==0
        summary=page.locator("#versions>summary")
        summary.scroll_into_view_if_needed()
        before=summary.bounding_box()
        x=before["x"]+before["width"]/2
        y=before["y"]+before["height"]/2
        cdp.send("Input.dispatchTouchEvent",{"type":"touchStart","touchPoints":[{"x":x,"y":y}]})
        page.evaluate("releaseAnalysis()")
        expect(page.locator("#padLines li")).to_have_count(count,timeout=30000)
        after=summary.bounding_box()
        cdp.send("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]})
        try:
            expect(page.locator("#versions")).to_have_attribute("open","")
        except AssertionError:
            print("Late-analysis tap trace",scope,count,before,after,page.evaluate("analysisTapTrace"))
            raise
        assert abs(before["y"]-after["y"])<2,(scope,count,before,after)
        assert page.evaluate("analysisTapTrace.some(x=>x[0]==='click'&&x[1]==='SUMMARY')")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        expect(page.locator("#pad")).to_have_value(draft)


def test_primary_parse_queue_yields_before_index_and_survives_rejected_task_p273(browser,site_url):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.add_init_script("""
          const originalScheduler=window.scheduler;
          window.parseProbe={count:0,active:0,max:0,early:0,missingSignal:0};
          const gate=new Promise(resolve=>{window.releaseFirstParse=resolve});
          Object.defineProperty(window,"scheduler",{configurable:true,value:{
            yield:()=>originalScheduler?.yield ? originalScheduler.yield() : new Promise(r=>setTimeout(r,0)),
            postTask(fn,options){
              const n=++parseProbe.count;
              parseProbe.active++;parseProbe.max=Math.max(parseProbe.max,parseProbe.active);
              if(!performance.getEntriesByName("dictionary-shell-ready").length)parseProbe.early++;
              if(!(options?.signal instanceof AbortSignal)||options.priority!=="background")parseProbe.missingSignal++;
              const work=n===1 ? gate.then(()=>{throw new DOMException("Test queued task rejected","AbortError")}) :
                Promise.resolve().then(fn);
              return work.finally(()=>{parseProbe.active--});
            }
          }});
        """)
        page.goto(site_url+"?w=forget",wait_until="domcontentloaded")
        page.wait_for_function("parseProbe.count===1",timeout=30000)
        assert page.evaluate("soundData().W===null")
        field=page.locator("#q")
        field.fill("morning")
        field.press("Enter")
        field.fill("still writing")
        assert page.evaluate("parseProbe.count===1 && parseProbe.max===1")
        page.evaluate("releaseFirstParse()")
        expect(page.locator("#status strong")).to_have_text("morning",timeout=60000)
        expect(field).to_have_value("still writing")
        probe=page.evaluate("parseProbe")
        assert probe["early"]==0 and probe["missingSignal"]==0 and probe["max"]==1
        assert probe["count"]>=9 and probe["active"]==0
        assert page.evaluate("soundData().W.words.length===soundData().W.info.size")
        result=page.evaluate("""async()=>await SoundSearch.run("morning",{kind:"Words",range:0})""")
        assert any(r["word"]=="warning" for r in result["rows"])


@pytest.mark.parametrize("scope",["","phone/"])
def test_common_source_reviewed_readings_p274(browser,site_url,scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=hoodie")
        expect(page.locator("#status strong")).to_have_text("hoodie",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async ()=>{
          const {W,verifiedResultWord}=soundData();
          const expected={
            webcam:["W EH1 B K AE2 M"], cosplay:["K AA1 Z P L EY2","K AA1 S P L EY2"],
            hoodie:["HH UH1 D IY0"], synth:["S IH1 N TH"], mixtape:["M IH1 K S T EY2 P"],
            ramen:["R AA1 M AH0 N"], opioid:["OW1 P IY0 OY2 D"],
            relatable:["R IH0 L EY1 T AH0 B AH0 L"], cybersecurity:["S AY2 B ER0 S AH0 K Y UH1 R AH0 T IY0"],
            cryptocurrency:["K R IH1 P T OW0 K ER2 AH0 N S IY0"], crowdfunding:["K R AW1 D F AH0 N D IH0 NG"],
            fracking:["F R AE1 K IH0 NG"], skincare:["S K IH1 N K EH2 R"], playable:["P L EY1 AH0 B AH0 L"],
            centric:["S EH1 N T R IH0 K"], positivity:["P AA2 Z AH0 T IH1 V AH0 T IY0"]
          };
          for(const [w,phones] of Object.entries(expected)){
            const item=W.info.get(w),source=W.lex.reviewedWords.get(w);
            if(!item||item.conf!=="dict"||item.freq<3.3||!verifiedResultWord(w)||
              JSON.stringify(item.prons.map(p=>p.join(" ")))!==JSON.stringify(phones)||
              !source?.url||!source?.meaning)throw Error("Invalid reviewed reading "+w);
          }
          async function exact(w){
            const result=await SoundSearch.run(w,{kind:"Words",range:0,mode:"Rhymes only"});
            return result.rows.map(r=>r.word);
          }
          for(const [a,b] of [["hoodie","woody"],["fracking","packing"],["centric","eccentric"],
              ["positivity","activity"],["relatable","debatable"],["synth","plinth"],["cybersecurity","security"]])
            if(!(await exact(a)).includes(b)||!(await exact(b)).includes(a))throw Error("Lost strict rhyme "+a+"/"+b);
          for(const [a,b] of [["hoodie","foodie"],["ramen","amen"],["mixtape","tape"],["fracking","faking"]])
            if((await exact(a)).includes(b)||(await exact(b)).includes(a))throw Error("False strict rhyme "+a+"/"+b);
          if(verifiedResultWord("lmao"))throw Error("Unverified abbreviation admitted");
        }""")


@pytest.mark.parametrize("scope",["","phone/"])
def test_british_spellings_source_review_p275(browser,site_url,scope):
    from pathlib import Path
    rows=json.loads((Path(ROOT)/"docs/british-reading-p275.json").read_text())
    assert len(rows)==18
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=tumour")
        expect(page.locator("#status strong")).to_have_text("tumour",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async rows=>{
          const {W,verifiedResultWord}=soundData();
          for(const row of rows){
            const w=row.word,a=W.info.get(w),b=W.info.get(row.counterpart),source=W.lex.reviewedWords.get(w);
            if(a.conf!=="dict"||b.conf!=="dict"||a.freq!==row.freq||!verifiedResultWord(w)||
              JSON.stringify(a.prons.map(p=>p.join(" ")))!==JSON.stringify(row.phones)||
              JSON.stringify(b.prons)!==JSON.stringify(a.prons)||
              source?.url!==row.url||!source?.meaning||!source?.register.includes("British spelling"))
              throw Error("British spelling not independently verified "+w);
          }
          async function exact(w){
            const result=await SoundSearch.run(w,{kind:"Words",range:0,mode:"Rhymes only"});
            return result.rows.map(r=>r.word);
          }
          for(const [a,b] of [["tumour","rumor"],["flavours","favors"],["saviour","behavior"],
              ["criticise","criticize"],["analysing","analyzing"],["specialised","specialized"],
              ["calibre","caliber"],["litres","meters"],["labourers","laborers"]])
            if(!(await exact(a)).includes(b)||!(await exact(b)).includes(a))throw Error("Lost strict rhyme "+a+"/"+b);
        }""",rows)


@pytest.mark.parametrize("scope",["","phone/"])
def test_common_source_reviewed_readings_p276(browser,site_url,scope):
    from pathlib import Path
    rows=json.loads((Path(ROOT)/"docs/common-words-p276.json").read_text())
    assert len(rows)==18
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=merch")
        expect(page.locator("#status strong")).to_have_text("merch",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async rows=>{
          const {W,verifiedResultWord}=soundData();
          for(const row of rows){
            const w=row.word,item=W.info.get(w),source=W.lex.reviewedWords.get(w);
            if(item.conf!=="dict"||item.freq!==row.freq||!verifiedResultWord(w)||
              JSON.stringify(item.prons.map(p=>p.join(" ")))!==JSON.stringify(row.phones)||
              source?.url!==row.url||!source?.meaning)throw Error("Missing reviewed reading "+w);
          }
          async function exact(w){
            const result=await SoundSearch.run(w,{kind:"Words",range:0,mode:"Rhymes only"});
            return result.rows.map(r=>r.word);
          }
          for(const [a,b] of [["dodgy","stodgy"],["kiddo","widow"],["emoji","shoji"],
              ["undead","red"],["merch","search"],["ahem","gem"],["scrum","drum"],
              ["frat","cat"],["remastered","mastered"],["untitled","entitled"]])
            if(!(await exact(a)).includes(b)||!(await exact(b)).includes(a))throw Error("Lost strict rhyme "+a+"/"+b);
          if((await exact("smoothie")).includes("movie")||(await exact("movie")).includes("smoothie"))throw Error("False smoothie/movie rhyme");
          if(verifiedResultWord("atleast")||verifiedResultWord("lmao"))throw Error("Unverified form admitted");
        }""",rows)


@pytest.mark.parametrize("scope",["","phone/"])
def test_reviewed_regular_inflections_p279(browser,site_url,scope):
    from pathlib import Path
    rows=json.loads((Path(ROOT)/"docs/inflections-p279.json").read_text())
    assert len(rows)==20
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=gif")
        expect(page.locator("#status strong")).to_have_text("gif",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async rows=>{
          const {W,verifiedResultWord}=soundData();
          for(const row of rows){
            const w=row.word,item=W.info.get(w),source=W.lex.reviewedWords.get(w);
            if(item.conf!=="dict"||item.freq!==row.freq||!verifiedResultWord(w)||
              JSON.stringify(item.prons.map(p=>p.join(" ")))!==JSON.stringify(row.phones)||
              source?.url!==row.url||!source?.meaning)throw Error("Missing reviewed reading "+w);
          }
          async function exact(w){
            const result=await SoundSearch.run(w,{kind:"Words",range:0,mode:"Rhymes only"});
            return result.rows.map(r=>r.word);
          }
          for(const [a,b] of [["gif","cliff"],["gifs","riffs"],["remixed","fixed"],["remixes","mixes"],
              ["remaster","master"],["remastering","mastering"],["rebrand","brand"],["rebranding","branding"],
              ["artefacts","artifacts"],["criticising","criticizing"],["tumours","tumors"]])
            if(!(await exact(a)).includes(b)||!(await exact(b)).includes(a))throw Error("Lost strict rhyme "+a+"/"+b);
          if(verifiedResultWord("atleast"))throw Error("Unverified spelling admitted");
        }""",rows)


def test_phone_embedded_posting_cache_eviction_p280(browser,site_url):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page()
        page.goto(site_url+"phone/?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        result=page.evaluate("""async ()=>{
          const {W}=soundData(), map=W.info, original=map.get;
          let calls=0;
          map.get=function(w){calls++;return original.call(this,w)};
          try{
            async function search(w,accent,range=100){
              calls=0;
              const r=await SoundSearch.run(w,{kind:"Words",focus:"Embedded",range,accent});
              return {calls,rows:r.rows.map(x=>[x.word,x.strength,x.score,x.raw,x.adjustedQuery,x.type])};
            }
            const first=await search("pin","PinPen"),repeat=await search("pin","PinPen");
            if(!first.rows.length||JSON.stringify(first.rows)!==JSON.stringify(repeat.rows))
              throw Error("Repeat changed embedded results");
            if(first.calls-repeat.calls<100000)throw Error("Repeated source scan not avoided");
            // Nine distinct source-phone anchors force LRU/byte eviction.
            for(const w of ["cat","moon","sun","bird","go","house","boy","feet","day"])
              await search(w,"",0);
            const after=await search("pin","PinPen");
            if(JSON.stringify(first.rows)!==JSON.stringify(after.rows)||after.calls-repeat.calls<100000)
              throw Error("Evicted posting did not rebuild exactly");
            return {first:first.calls,repeat:repeat.calls,after:after.calls,count:first.rows.length};
          }finally{map.get=original}
        }""")
        assert result["count"]>0
        assert result["repeat"]<result["first"] and result["repeat"]<result["after"]


def test_phone_accent_postings_share_lru_p281(browser,site_url):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page()
        page.goto(site_url+"phone/?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        result=page.evaluate("""async ()=>{
          const {W}=soundData(),map=W.info,original=map.get;
          let calls=0;map.get=function(w){calls++;return original.call(this,w)};
          try{
            async function search(w,accent,range=24,focus="End rhyme"){
              calls=0;
              const r=await SoundSearch.run(w,{kind:"Words",range,accent,focus});
              return {calls,rows:r.rows.map(x=>[x.word,x.strength,x.score,x.raw,x.adjustedQuery,x.type])};
            }
            const first=await search("pin","PinPen"),repeat=await search("pin","PinPen");
            if(!first.rows.length||JSON.stringify(first.rows)!==JSON.stringify(repeat.rows))
              throw Error("Repeated accent results changed");
            if(first.calls-repeat.calls<100000)throw Error("Repeated accent scan not avoided");
            const contrast=await search("pin","Merged");
            if(JSON.stringify(contrast.rows)===JSON.stringify(first.rows))throw Error("Different accent reused wrong postings");
            for(const w of ["cat","moon","sun","bird","go","house","boy","feet","day"])
              await search(w,"",0,"Embedded");
            const rebuilt=await search("pin","PinPen");
            if(JSON.stringify(rebuilt.rows)!==JSON.stringify(first.rows)||rebuilt.calls-repeat.calls<100000)
              throw Error("Shared accent/embedded eviction did not rebuild exactly");
            return {count:first.rows.length,first:first.calls,repeat:repeat.calls,rebuilt:rebuilt.calls};
          }finally{map.get=original}
        }""")
        assert result["count"]>0 and result["first"]>result["repeat"] and result["rebuilt"]>result["repeat"]


@pytest.mark.parametrize("scope",["","phone/"])
def test_source_reviewed_vocabulary_p282(browser,site_url,scope):
    from pathlib import Path
    rows=json.loads((Path(ROOT)/"docs/vocabulary-p282.json").read_text())
    assert len(rows)==22
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=kart")
        expect(page.locator("#status strong")).to_have_text("kart",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async rows=>{
          const {W,verifiedResultWord}=soundData();
          for(const row of rows){
            const w=row.word,item=W.info.get(w),source=W.lex.reviewedWords.get(w);
            if(item.conf!=="dict"||item.freq!==row.freq||!verifiedResultWord(w)||
              JSON.stringify(item.prons.map(p=>p.join(" ")))!==JSON.stringify(row.phones)||
              source?.url!==row.url||!source?.meaning)throw Error("Missing reviewed reading "+w);
          }
          async function exact(w){
            const result=await SoundSearch.run(w,{kind:"Words",range:0,mode:"Rhymes only"});
            return result.rows.map(r=>r.word);
          }
          for(const [a,b] of [["customization","organization"],["bachelorette","get"],["offside","side"],
              ["relegation","delegation"],["kart","art"],["girly","early"],["selector","collector"],
              ["aunty","auntie"],["turd","bird"],["spelt","felt"]])
            if(!(await exact(a)).includes(b)||!(await exact(b)).includes(a))throw Error("Lost strict rhyme "+a+"/"+b);
          for (const w of ["turd","turds","polish a turd","you can't polish a turd","king shit of turd island"])
            if(!SoundSearch.hasProfanity(w))throw Error("Vulgar suggestion not covered "+w);
          for (const w of ["sturdy","Saturday","turbine"])
            if(SoundSearch.hasProfanity(w))throw Error("False profanity "+w);
          const raw=await SoundSearch.run("bird",{kind:"Both",range:100,clean:false});
          const clean=await SoundSearch.run("bird",{kind:"Both",range:100,clean:true});
          for(const w of ["turd","polish a turd","you can't polish a turd"]){
            if(!raw.rows.some(r=>r.word===w)||clean.rows.some(r=>r.word===w))throw Error("Incorrect clean filter "+w);
          }
        }""",rows)


def test_phone_accent_vowel_prefilter_reference_p283(browser,site_url):
    from pathlib import Path
    evidence=json.loads((Path(ROOT)/"docs/accent-vowel-prefilter-p283.json").read_text())
    expected=next(r["rows"] for r in evidence["paired"] if r["trial"]==1 and r["variant"]=="baseline")
    assert len(expected)==24
    lexical=json.loads((Path(ROOT)/"docs/lexical-ranking-oracle-deltas-p343.json").read_text())["cases"]
    vocabulary350=json.loads((Path(ROOT)/"docs/vocabulary-oracle-deltas-p350.json").read_text())["cases"]["phone/"]
    reviewed370=json.loads((Path(ROOT)/"docs/accent-oracle-delta-p370.json").read_text())["formats"]["phone/"]["changed"]
    assert {r["index"] for r in reviewed370}=={0,1,4,5}
    reviewed371=json.loads((Path(ROOT)/"docs/accent-oracle-delta-p371.json").read_text())["formats"]["phone/"]["changed"]
    assert {r["index"] for r in reviewed371}=={0,1,2,3,4,5}
    reviewed374=json.loads((Path(ROOT)/"docs/accent-oracle-delta-p374.json").read_text())["formats"]["phone/"]["changed"]
    assert {r["index"] for r in reviewed374}=={2,3,4,5}
    reviewed377=json.loads((Path(ROOT)/"docs/accent-oracle-delta-p377.json").read_text())["formats"]["phone/"]["changed"]
    assert {r["index"] for r in reviewed377}=={4,5}
    reviewed378=json.loads((Path(ROOT)/"docs/accent-oracle-delta-p378.json").read_text())["formats"]["phone/"]["changed"]
    assert {r["index"] for r in reviewed378}=={4,5}
    reviewed392=json.loads((Path(ROOT)/"docs/accent-oracle-delta-p392.json").read_text())["formats"]["phone"]["changed"]
    assert {r["index"] for r in reviewed392}=={0,1,4,5}
    reviewed393=json.loads((Path(ROOT)/"docs/accent-oracle-delta-p393.json").read_text())["formats"]["phone"]["changed"]
    assert {r["index"] for r in reviewed393}=={14,15}
    reviewed394=json.loads((Path(ROOT)/"docs/accent-oracle-delta-p394.json").read_text())["formats"]["phone"]["changed"]
    assert {r["index"] for r in reviewed394}=={4,5,14,15}
    reviewed400=json.loads((Path(ROOT)/"docs/accent-oracle-delta-p400.json").read_text())["formats"]["phone"]["changed"]
    assert {r["index"] for r in reviewed400}=={0,1,4,5}
    reviewed404=json.loads((Path(ROOT)/"docs/accent-oracle-delta-p404.json").read_text())["formats"]["phone"]["changed"]
    assert {r["index"] for r in reviewed404}=={0,1,4,5}
    deltas={r["index"]:r for r in json.loads((Path(ROOT)/"docs/accent-p285-delta.json").read_text())}
    assert set(deltas)=={4,5,14,15}
    for i,delta in deltas.items():
        row=expected[i]
        assert all(delta[k]==row[k] for k in ("q","focus","range","accent"))
        assert delta["original_digest"]==row["hash"] and delta["before"]==delta["after"]==row["count"]
        names=["sourced","mods"] if i in (4,5) else ["maths"]
        assert [r["row"][0] for r in delta["prior_rows"]]==names
        assert [r["row"][0] for r in delta["current_rows"]]==names
    clipped_deltas={r["index"]:r for r in json.loads((Path(ROOT)/"docs/accent-p287-delta.json").read_text())}
    assert set(clipped_deltas)=={2,3,4,5}
    for i,delta in clipped_deltas.items():
        row=expected[i]; prior=deltas.get(i)
        assert all(delta[k]==row[k] for k in ("q","focus","range","accent"))
        assert delta["original_digest"]==(prior["current_digest"] if prior else row["hash"])
        assert delta["before"]==(prior["after"] if prior else row["count"])
        assert not delta["prior_rows"]
        names=["cuz","coz"] if i in (2,3) else ["coz"]
        assert [r["row"][0] for r in delta["current_rows"]]==names
        assert delta["after"]==delta["before"]+len(names)
    omission_deltas={r["index"]:r for r in json.loads((Path(ROOT)/"docs/accent-p318-delta.json").read_text())}
    assert set(omission_deltas)=={6,12,13}
    reviewed={"unmet","unset","luncheonette","nyet","charrette","charette","vedette","falconet","piquette","rillette","piquet"}
    for i,delta in omission_deltas.items():
        row=expected[i]
        assert all(delta[k]==row[k] for k in ("q","focus","range","accent"))
        assert delta["original_digest"]==row["hash"] and delta["before"]==row["count"]
        assert not delta["prior_rows"] and delta["after"]==delta["before"]+11
        assert {r["row"][0] for r in delta["current_rows"]}==reviewed
    grammar_deltas={r["index"]:r for r in json.loads((Path(ROOT)/"docs/accent-p327-delta.json").read_text())}
    assert set(grammar_deltas)=={14,15}
    for i,delta in grammar_deltas.items():
        row=expected[i];prior=deltas[i]
        assert all(delta[k]==row[k] for k in ("q","focus","range","accent"))
        assert delta["original_digest"]==prior["current_digest"] and delta["before"]==prior["after"]
        assert not delta["prior_rows"] and delta["after"]==delta["before"]+1
        assert [r["row"][0] for r in delta["current_rows"]]==["whereas"]
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page()
        page.goto(site_url+"phone/?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        ctx.set_offline(True)
        page.evaluate("""async ([cases,deltas,clippedDeltas,omissionDeltas,grammarDeltas,lexical,vocabulary350,reviewed370,reviewed371,reviewed374,reviewed377,reviewed378,reviewed392,reviewed393,reviewed394,reviewed400,reviewed404])=>{
          async function digest(rows){
            const bytes=new TextEncoder().encode(JSON.stringify(rows));
            const h=await crypto.subtle.digest("SHA-256",bytes);
            return Array.from(new Uint8Array(h),x=>x.toString(16).padStart(2,"0")).join("");
          }
          for(const [index,row] of cases.entries()){
            const opts={focus:row.focus,kind:"Words",range:row.range,accent:row.accent};
            const r=await SoundSearch.run(row.q,opts);
            let observed=r.rows.map(x=>[x.word,x.strength,x.score,x.raw,x.adjustedQuery,x.type]);
            const delta404=reviewed404.find(x=>x.index===index);
            if(delta404){
              if(observed.length!==delta404.after||await digest(observed)!==delta404.new_js||delta404.modified.length||delta404.removed.length)
                throw Error("P404 exact current accent delta "+index);
              const targets=index<2?["cashier's","premier's"]:["baseball's","report's","resort's","resorts'"];
              if(JSON.stringify(delta404.added.map(e=>e.row[0]).sort())!==JSON.stringify(targets))
                throw Error("P404 target accent rows "+index);
              for(const e of [...delta404.added].sort((a,b)=>b.index-a.index)){
                if(JSON.stringify(observed[e.index])!==JSON.stringify(e.row))throw Error("P404 accent row "+index);
                observed.splice(e.index,1);
              }
              if(observed.length!==delta404.before||await digest(observed)!==delta404.old_js)
                throw Error("P404 prior accent digest "+index);
            }
            const delta400=reviewed400.find(x=>x.index===index);
            if(delta400){
              if(observed.length!==delta400.after||await digest(observed)!==delta400.new_js||delta400.modified.length||delta400.removed.length)
                throw Error("P400 exact current accent delta "+index);
              const targets=index<2?["admins"]:["bake-offs","criss-cross"];
              if(JSON.stringify(delta400.added.map(e=>e.row[0]))!==JSON.stringify(targets))
                throw Error("P400 target accent rows "+index);
              for(const e of [...delta400.added].sort((a,b)=>b.index-a.index)){
                if(JSON.stringify(observed[e.index])!==JSON.stringify(e.row))throw Error("P400 accent row "+index);
                observed.splice(e.index,1);
              }
              if(observed.length!==delta400.before||await digest(observed)!==delta400.old_js)
                throw Error("P400 prior accent digest "+index);
            }
            const delta394=reviewed394.find(x=>x.index===index);
            if(delta394){
              if(observed.length!==delta394.after||await digest(observed)!==delta394.new_js||delta394.modified.length)
                throw Error("P394 exact current accent delta "+index);
              if(index<10){
                if(delta394.removed.length||delta394.added.length!==1||delta394.added[0].row[0]!=="dolled")throw Error("P394 added accent row "+index);
                const e=delta394.added[0];
                if(JSON.stringify(observed[e.index])!==JSON.stringify(e.row))throw Error("P394 accent row "+index);
                observed.splice(e.index,1);
              }else{
                if(delta394.added.length||delta394.removed.length!==1||delta394.removed[0].row[0]!=="baled")throw Error("P394 removed accent row "+index);
                const e=delta394.removed[0];observed.splice(e.index,0,e.row);
              }
              if(observed.length!==delta394.before||await digest(observed)!==delta394.old_js)
                throw Error("P394 prior accent digest "+index);
            }
            const delta393=reviewed393.find(x=>x.index===index);
            if(delta393){
              if(observed.length!==delta393.after||await digest(observed)!==delta393.new_js||
                 delta393.removed.length||delta393.modified.length||delta393.added.length!==1||
                 delta393.added[0].row[0]!=="palled")
                throw Error("P393 exact current accent delta "+index);
              const e=delta393.added[0];
              if(JSON.stringify(observed[e.index])!==JSON.stringify(e.row))throw Error("P393 accent row "+index);
              observed.splice(e.index,1);
              if(observed.length!==delta393.before||await digest(observed)!==delta393.old_js)
                throw Error("P393 prior accent digest "+index);
            }
            const delta392=reviewed392.find(x=>x.index===index);
            if(delta392){
              if(observed.length!==delta392.after||await digest(observed)!==delta392.new_js||
                 delta392.added.length||delta392.modified.length||delta392.removed.length!==1||
                 delta392.removed[0].row[0]!== (index<2?"devilled":"metalled"))
                throw Error("P392 exact current accent delta "+index);
              observed.splice(delta392.removed[0].index,0,delta392.removed[0].row);
              if(observed.length!==delta392.before||await digest(observed)!==delta392.old_js)
                throw Error("P392 prior accent digest "+index);
            }
            const delta378=reviewed378.find(x=>x.index===index);
            if(delta378){
              if(observed.length!==delta378.after||await digest(observed)!==delta378.new_js||
                 delta378.added.length||delta378.modified.length||delta378.removed.length!==1||
                 delta378.removed[0].row[0]!=="little-rock"||delta378.before!==delta378.after+1)
                throw Error("P378 exact current accent delta "+index);
              observed.splice(delta378.removed[0].index,0,delta378.removed[0].row);
              if(observed.length!==delta378.before||await digest(observed)!==delta378.old_js)throw Error("P378 prior accent digest "+index);
            }
            const delta377=reviewed377.find(x=>x.index===index);
            if(delta377){
              if(observed.length!==delta377.after||await digest(observed)!==delta377.new_js||
                 JSON.stringify(delta377.added.map(x=>x.row[0]).sort())!==JSON.stringify(["overbought","sark"])||
                 delta377.removed.length||delta377.modified.length||delta377.after!==delta377.before+2)
                throw Error("P377 exact current accent delta "+index);
              for(const e of [...delta377.added].sort((a,b)=>b.index-a.index)){
                if(JSON.stringify(observed[e.index])!==JSON.stringify(e.row))throw Error("P377 incorrect accent row "+index);
                observed.splice(e.index,1);
              }
              if(observed.length!==delta377.before||await digest(observed)!==delta377.old_js)throw Error("P377 prior accent digest "+index);
            }
            const delta374=reviewed374.find(x=>x.index===index);
            if(delta374){
              const expectedAdded=index<4?["suss","sussed"]:["overclock","overclocked","uninstall","uninstalled"];
              if(observed.length!==delta374.after||await digest(observed)!==delta374.new_js||
                 JSON.stringify(delta374.added.map(x=>x.row[0]).sort())!==JSON.stringify(expectedAdded)||
                 delta374.after!==delta374.before+delta374.added.length)
                throw Error("P374 exact current accent delta "+index);
              for(const e of [...delta374.added].sort((a,b)=>b.index-a.index)){
                if(JSON.stringify(observed[e.index])!==JSON.stringify(e.row))throw Error("P374 incorrect added accent row "+index);
                observed.splice(e.index,1);
              }
              if(observed.length!==delta374.before||await digest(observed)!==delta374.old_js)
                throw Error("P374 historical accent digest "+index);
            }
            const delta371=reviewed371.find(x=>x.index===index);
            if(delta371){
              const expectedAdded=index<2?["'tis"]:index<4?["'cause"]:["'cos","'course"];
              if(observed.length!==delta371.after||await digest(observed)!==delta371.new_js||
                 JSON.stringify(delta371.added.map(x=>x.row[0]).sort())!==JSON.stringify(expectedAdded)||
                 delta371.after!==delta371.before+delta371.added.length)
                throw Error("P371 exact current accent delta "+index);
              for(const e of [...delta371.added].sort((a,b)=>b.index-a.index)){
                if(JSON.stringify(observed[e.index])!==JSON.stringify(e.row))throw Error("P371 incorrect added accent row "+index);
                observed.splice(e.index,1);
              }
              if(observed.length!==delta371.before||await digest(observed)!==delta371.old_js)
                throw Error("P371 historical accent digest "+index);
            }
            const delta370=reviewed370.find(x=>x.index===index);
            if(delta370){
              const expectedAdded=index<2?["commish"]:["bake-off","photoshopped"];
              if(observed.length!==delta370.after||await digest(observed)!==delta370.new_js||
                 JSON.stringify(delta370.added.map(x=>x.row[0]).sort())!==JSON.stringify(expectedAdded)||
                 delta370.after!==delta370.before+delta370.added.length)
                throw Error("P370 exact current accent delta "+index);
              for(const e of [...delta370.added].sort((a,b)=>b.index-a.index)){
                if(JSON.stringify(observed[e.index])!==JSON.stringify(e.row))throw Error("P370 incorrect added accent row "+index);
                observed.splice(e.index,1);
              }
              if(observed.length!==delta370.before||await digest(observed)!==delta370.old_js)
                throw Error("P370 historical accent digest "+index);
            }
            const delta350=vocabulary350["accent|"+index];
            if(delta350){
              if(observed.length!==delta350.after||await digest(observed)!==delta350.new_js||
                 delta350.order.length!==delta350.before||new Set(delta350.order).size!==delta350.before||
                 delta350.order.some(i=>!Number.isInteger(i)||i<0||i>=observed.length)||
                 delta350.added.some(x=>JSON.stringify(observed[x.index])!==JSON.stringify(x.row)))
                throw Error("P350 exact current accent delta "+index);
              observed=delta350.order.map(i=>observed[i]);
              if(await digest(observed)!==delta350.old_js)throw Error("P350 historical accent digest "+index);
            }
            const rankDelta=lexical["accent|"+index];
            if(rankDelta.query!==row.q||rankDelta.options.accent!==row.accent||
               rankDelta.options.focus!==row.focus||rankDelta.options.range!==row.range||rankDelta.options.kind!=="Words")
              throw Error("Incorrect lexical reference case "+index);
            if(!rankDelta.unchanged){
              if(observed.length!==rankDelta.count||await digest(observed)!==rankDelta.new_js||
                 rankDelta.order.length!==observed.length||new Set(rankDelta.order).size!==observed.length||
                 rankDelta.order.some(i=>!Number.isInteger(i)||i<0||i>=observed.length))
                throw Error("Incorrect current lexical delta "+index);
              observed=rankDelta.order.map(i=>[...observed[i]]);
              for(const [i,j,word,prior,current,change] of rankDelta.scores){
                if(rankDelta.order[i]!==j||observed[i][0]!==word||observed[i][2]!==current||
                   ![-10,6].includes(change)||Math.abs(current-prior-change)>1e-8)
                  throw Error("Incorrect score delta "+word);
                observed[i][2]=prior;
              }
              if(await digest(observed)!==rankDelta.old_js)throw Error("Historical lexical digest "+index);
            }
            const grammar=grammarDeltas[index];
            if(grammar){
              if(observed.length!==grammar.after||await digest(observed)!==grammar.current_digest||
                grammar.current_rows.some(x=>JSON.stringify(observed[x.index])!==JSON.stringify(x.row)))
                throw Error("Incorrect P327 accent delta "+index);
              const positions=new Set(grammar.current_rows.map(x=>x.index));
              observed=observed.filter((_,i)=>!positions.has(i));
            }
            const omission=omissionDeltas[index];
            if(omission){
              if(observed.length!==omission.after||await digest(observed)!==omission.current_digest||
                omission.current_rows.some(x=>JSON.stringify(observed[x.index])!==JSON.stringify(x.row)))
                throw Error("Incorrect P318 accent delta "+index);
              const positions=new Set(omission.current_rows.map(x=>x.index));
              observed=observed.filter((_,i)=>!positions.has(i));
            }
            const updated=clippedDeltas[index];
            if(updated){
              if(observed.length!==updated.after||await digest(observed)!==updated.current_digest||
                updated.current_rows.some(x=>JSON.stringify(observed[x.index])!==JSON.stringify(x.row)))
                throw Error("Incorrect clipped-word accent delta "+index);
              const positions=new Set(updated.current_rows.map(x=>x.index));
              observed=observed.filter((_,i)=>!positions.has(i));
            }
            const delta=deltas[index];
            if(delta){
              if(observed.length!==delta.after||await digest(observed)!==delta.current_digest||
                delta.current_rows.some(x=>JSON.stringify(observed[x.index])!==JSON.stringify(x.row)))
                throw Error("Incorrect reviewed accent delta "+index);
              const positions=new Set(delta.current_rows.map(x=>x.index));
              observed=observed.filter((_,i)=>!positions.has(i));
              for(const x of delta.prior_rows)observed.splice(x.index,0,x.row);
            }
            if(observed.length!==row.count||await digest(observed)!==row.hash)
              throw Error("Changed accent candidate results "+row.q+"/"+row.accent+"/"+row.range);
          }
        }""",[expected,deltas,clipped_deltas,omission_deltas,grammar_deltas,lexical,vocabulary350,reviewed370,reviewed371,reviewed374,reviewed377,reviewed378,reviewed392,reviewed393,reviewed394,reviewed400,reviewed404])


def test_primary_post_search_snapshot_is_immediate_and_stale_frame_is_safe(browser, site_url):
    """Delay only the new post-render position callbacks, not search rendering."""
    with browser.new_context(viewport={"width": 412, "height": 860}, has_touch=True) as context:
        page = context.new_page()
        page.goto(site_url + "?w=forget")
        expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        page.evaluate("""() => {
            const original = window.requestAnimationFrame.bind(window);
            window.heldPositions = [];
            window.holdPositions = true;
            window.requestAnimationFrame = callback => {
                if (window.holdPositions && callback.toString().includes("savedPosition")) {
                    window.heldPositions.push(callback);
                    return 0;
                }
                return original(callback);
            };
            window.getSaved = () => JSON.parse(localStorage.getItem("sound-sheet-1"));
        }""")
        page.fill("#q", "night")
        page.press("#q", "Enter")
        expect(page.locator("#status strong")).to_have_text("night", timeout=30000)
        page.wait_for_function("heldPositions.length === 1")
        assert page.evaluate("getSaved().query") == "night"
        # A second submission aborts the first deferred capture.
        page.fill("#q", "light")
        page.press("#q", "Enter")
        expect(page.locator("#status strong")).to_have_text("light", timeout=30000)
        page.wait_for_function("heldPositions.length === 2")
        assert page.evaluate("getSaved().query") == "light"
        page.fill("#q", "unfinished search")
        page.evaluate("""() => {
            document.querySelector('#results .next')?.click();
            scrollTo(0, 1800);
        }""")
        page.wait_for_function("Math.abs(scrollY - 1800) < 4")
        page.evaluate("""() => dispatchEvent(new PageTransitionEvent('pagehide'))""")
        saved = page.evaluate("getSaved()")
        assert saved["query"] == "light" and saved["draft"] == "unfinished search"
        assert abs(saved["y"] - 1800) < 4
        page.evaluate("""() => {
            window.holdPositions = false;
            for (const callback of heldPositions.splice(0)) callback(performance.now());
        }""")
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        assert page.evaluate("getSaved()") == saved
        context.set_offline(True)
        page.reload()
        expect(page.locator("#status strong")).to_have_text("light", timeout=30000)
        expect(page.locator("#q")).to_have_value("unfinished search")
        page.wait_for_function("Math.abs(scrollY - 1800) < 4")


@pytest.mark.parametrize("scope",["","phone/"])
def test_source_reviewed_vocabulary_p285(browser,site_url,scope):
    from pathlib import Path
    rows=json.loads((Path(ROOT)/"docs/vocabulary-p285.json").read_text())
    assert len(rows)==16
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=maths")
        expect(page.locator("#status strong")).to_have_text("maths",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async rows=>{
          const {W,verifiedResultWord}=soundData();
          for(const row of rows){
            const w=row.word,item=W.info.get(w),source=W.lex.reviewedWords.get(w);
            if(item.conf!=="dict"||item.freq!==row.freq||!verifiedResultWord(w)||
              JSON.stringify(item.prons.map(p=>p.join(" ")))!==JSON.stringify(row.phones)||
              source?.url!==row.url||!source?.meaning)throw Error("Missing reviewed reading "+w);
          }
          async function exact(w){
            const result=await SoundSearch.run(w,{kind:"Words",range:0,mode:"Rhymes only"});
            return result.rows.map(r=>r.word);
          }
          for(const [a,b] of [["maths","baths"],["refs","chefs"],["honours","goners"],
              ["favoured","wavered"],["tweeting","meeting"],["sourced","forced"],
              ["millennials","perennials"],["doping","hoping"],["meds","beds"],
              ["mods","odds"],["insanely","mainly"]])
            if(!(await exact(a)).includes(b)||!(await exact(b)).includes(a))throw Error("Lost strict rhyme "+a+"/"+b);
        }""",rows)


@pytest.mark.parametrize("scope",["","phone/"])
def test_reviewed_lyric_spellings_p286(browser,site_url,scope):
    from pathlib import Path
    review=json.loads((Path(ROOT)/"docs/informal-review-p286.json").read_text())
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=smokin")
        expect(page.locator("#status strong")).to_have_text("smokin",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async review=>{
          const {W,verifiedResultWord}=soundData();
          for(const row of review.words){
            const w=row.word,bare=row.bare,item=W.info.get(w),original=W.info.get(bare);
            const source=W.lex.informalWords.get(w);
            if(item.conf!=="dict"||!verifiedResultWord(w)||source?.url!==row.url||
              JSON.stringify(item.prons.map(p=>p.join(" ")))!==JSON.stringify(row.phones)||
              JSON.stringify(original.prons.map(p=>p.join(" ")))!==JSON.stringify(row.bare_prior)||
              original.conf!==row.bare_conf)throw Error("Incorrect verified reading "+w);
            if(row.choice){if(W.lex.aliases.has(bare))throw Error("Name replaced "+bare);continue;}
            if(W.lex.aliases.get(bare)!==w||verifiedResultWord(bare))throw Error("Nonpromoting alias lost "+bare);
            const q=await SoundSearch.run(bare,{kind:"Words",range:0,mode:"Rhymes only",clean:false});
            if(JSON.stringify(q.variants.map(p=>p.join(" ")))!==JSON.stringify(row.phones)||
                 q.rows.some(r=>[w,bare].includes(r.word)))throw Error("Alias reading changed "+bare);
            const data=await (await fetch("api/analyze",{method:"POST",body:JSON.stringify({text:bare})})).json();
            const result=data.lines[0].words[0];
            if(result.word!==bare||result.norm!==w||!result.known)throw Error("Private spelling changed "+bare);
          }
          const rhyme=async w=>(await SoundSearch.run(w,{kind:"Words",range:0,mode:"Rhymes only",clean:false})).rows.map(r=>r.word);
          for(const [a,b] of [["trippin'","drippin'"],["trippin'","sippin'"],["flippin'","drippin'"]])
            if(!(await rhyme(a)).includes(b)||!(await rhyme(b)).includes(a))throw Error("Missing explicit informal rhyme");
          const raw=await SoundSearch.run("switching",{kind:"Words",range:100,clean:false});
          const clean=await SoundSearch.run("switching",{kind:"Words",range:100,clean:true});
          if(!SoundSearch.hasProfanity("bitchin'")||!raw.rows.some(r=>r.word==="bitchin'")||clean.rows.some(r=>r.word==="bitchin'"))
            throw Error("Clean filter failed");
        }""",review)
        page.tap("#t-pad")
        original="I'm smokin and jammin\nStill trippin, still drippin"
        page.fill("#pad",original)
        expect(page.locator("#padSaved")).to_have_text("Saved")
        page.reload()
        expect(page.locator("#pad")).to_have_value(original,timeout=30000)


@pytest.mark.parametrize("scope",["","phone/"])
def test_source_reviewed_clipped_words_p287(browser,site_url,scope):
    from pathlib import Path
    review=json.loads((Path(ROOT)/"docs/clipped-words-p287.json").read_text())
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=whatcha")
        expect(page.locator("#status strong")).to_have_text("whatcha",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""async review=>{
          const {W,verifiedResultWord}=soundData();
          const analysis=async text=>(await (await fetch("api/analyze",{method:"POST",body:JSON.stringify({text})})).json()).lines[0].words[0];
          for(const row of review.words){
            const w=row.word,item=W.info.get(w),source=W.lex.informalWords.get(w);
            if(item.conf!=="dict"||!verifiedResultWord(w)||source?.url!==row.url||
              JSON.stringify(item.prons.map(p=>p.join(" ")))!==JSON.stringify(row.phones))throw Error("Incorrect verified reading "+w);
            const r=await analysis(w);
            if(r.word!==w||r.norm!==w||!r.known)throw Error("Preservation failure "+w);
          }
          for(const [w,entry] of Object.entries(review.aliases)){
            if(W.lex.aliases.get(w)!==entry.target||W.info.has(w)&&verifiedResultWord(w))throw Error("Nonpromoting alias lost "+w);
            const got=await SoundSearch.run(w,{kind:"Words",range:0,mode:"Rhymes only"});
            if(JSON.stringify(got.variants)!==JSON.stringify(W.info.get(entry.target).prons))throw Error("Wrong alias sounds "+w);
            const r=await analysis(w);
            if(r.word!==w||r.norm!==entry.target||!r.known)throw Error("Wrong analysis alias "+w);
          }
          for(const [w,entry] of Object.entries(review.choices)){
            if(W.lex.aliases.has(w)||(await analysis(w)).norm!==w)throw Error("Original literal spelling changed "+w);
            const got=await SoundSearch.run(w,{kind:"Words",range:0,readAs:entry.target});
            if(JSON.stringify(got.variants)!==JSON.stringify(W.info.get(entry.target).prons))throw Error("Wrong explicit reading "+w);
          }
          if(!(await SoundSearch.run("buzz",{kind:"Words",range:0,mode:"Rhymes only"})).rows.some(x=>x.word==="cuz"))throw Error("Missing verified slang rhyme");
        }""",review)
        page.fill("#q","cause")
        page.press("#q","Enter")
        button=page.get_by_role("button",name="Read as 'cause")
        expect(button).to_be_visible(timeout=30000)
        button.tap()
        expect(page.locator("#q")).to_have_value("cause")
        expect(page.get_by_role("button",name="Use original reading")).to_be_visible()
        page.reload()
        expect(page.get_by_role("button",name="Use original reading")).to_be_visible(timeout=30000)
        page.tap("#t-pad")
        original="Cmon cuz whadya mean\nI'm here 'cause I wanna be"
        page.fill("#pad",original)
        expect(page.locator("#padSaved")).to_have_text("Saved")
        page.reload()
        expect(page.locator("#pad")).to_have_value(original,timeout=30000)


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_source_normalization_artifacts_withheld_and_complete_numeric_idiom_restored(browser,site_url,scope):
    with browser.new_context(viewport={"width":360,"height":780},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=line")
        expect(page.locator("#status strong")).to_have_text("line",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        observed=page.evaluate("""async ()=>{
          const phrases=await (await fetch('data/expressions.json')).json();
          const lex=await (await fetch('data/lex.json')).json();
          const bad=["party like it's","plus a change"];
          const restored="party like it's nineteen ninety nine";
          const cases={};
          for(const q of ['line','range','hits','street','name']){
            const rows=(await SoundSearch.run(q,{kind:'Phrases',range:100})).rows;
            cases[q]=rows.filter(r=>bad.includes(r.word)||[restored,'downing street','minutes of fame'].includes(r.word)).map(r=>r.word);
          }
          return {leaked:bad.filter(x=>phrases[x]),withheld:lex.withheld_expressions,
            restored:phrases[restored]||null,downing:phrases["downing street"]||null,minutes:phrases["minutes of fame"]||null,cases};
        }""")
        assert observed["leaked"]==[],observed
        assert {"party like it's","plus a change"}<=set(observed["withheld"]),observed
        assert observed["restored"]=="P AA1 R T IY0 L AY1 K IH0 T S N AY1 N T IY1 N N AY1 N T IY0 N AY1 N",observed
        assert observed["downing"] and observed["minutes"],observed
        assert "party like it's nineteen ninety nine" in observed["cases"]["line"],observed
        assert not any({"party like it's","plus a change"}&set(x) for x in observed["cases"].values()),observed
        page.locator("#t-pad").tap()
        original="party like it's\nplus a change"
        page.fill("#pad",original)
        expect(page.locator("#padSaved")).to_have_text("Saved")
        assert page.locator("#pad").input_value()==original


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_rhyme_length_and_verified_vowel_coverage_offline_p293(browser,site_url,scope,engine):
    from pathlib import Path
    cases=json.loads((Path(ROOT)/"docs/rhyme-metrics-p293-fixtures.json").read_text())
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        observed=page.evaluate("""async cases=>{
          const out=[];
          for(const c of cases){
            const res=await fetch("api/analyze",{method:"POST",body:JSON.stringify({text:c.text,readings:c.readings})});
            if(!res.ok)throw Error("Analysis HTTP "+res.status);
            const data=await res.json();
            out.push({rhyme_density:data.rhyme_density,rhyme_length_distribution:data.rhyme_length_distribution,rhyme_coverage:data.rhyme_coverage})
          }
          return out;
        }""",cases)
        for c,actual in zip(cases,observed):
            r=engine.analyze(c["text"],readings=c.get("readings"))
            assert actual=={k:r[k] for k in actual},(c,actual)
            assert actual["rhyme_length_distribution"]==c["distribution"]
            assert actual["rhyme_coverage"]["verified_syllables"]==c["verified"] and actual["rhyme_coverage"]["matched_syllables"]==c["matched"]
        page.locator("#t-pad").tap()
        page.fill("#pad","cat hat bat rat")
        expect(page.locator("#density")).to_contain_text("1.33")
        expect(page.locator("#rhymeCoverage")).to_contain_text("4/4 (100%)")
        expect(page.locator("#rhymeLengths")).to_contain_text("1: 2 · 2: 1")
        page.fill("#pad","cat hat bat rat mat sat pat vat fat flat chat splat")
        expect(page.locator("#rhymeLengths")).to_contain_text("1: 2 · 2: 2 · 3: 2 · 4+: 5")
        expect(page.locator("#rhymeCoverage")).to_contain_text("12/12 (100%)")
        page.fill("#pad","cat qzxvunknown bat dog")
        expect(page.locator("#rhymeCoverage")).to_contain_text("2/3 (67%)")
        expect(page.locator("#rhymeCoverage")).to_contain_text("1 unverified word excluded")
        expect(page.locator("#rhymeLengths")).to_contain_text("0: 2 · 1: 1")
        page.fill("#pad","qzxvunknown")
        expect(page.locator("#rhymeCoverage")).to_contain_text("Unavailable")
        expect(page.locator("#rhymeLengths")).to_contain_text("No comparisons yet")
        expect(page.locator("#padSaved")).to_have_text("Saved")
        assert page.locator("#pad").input_value()=="qzxvunknown"
        page.fill("#pad","hm")
        expect(page.locator("#rhymeCoverage")).to_contain_text("Unavailable")
        expect(page.locator("#rhymeCoverage")).to_contain_text("1 word without a verified vowel")
        # Metrics are not scheme warnings; keep both the metrics and the
        # original independently detectable correction feedback.
        page.fill("#pad","the cat\nthe dog\nthe hat\nthe log")
        page.fill("#padPlan","AABB")
        expect(page.locator(".pnote").filter(has_text="should rhyme").first).to_be_visible()
        expect(page.locator(".plan-miss").first).to_be_visible()
        expect(page.locator(".rhyme-metric")).to_have_count(2)
        page.fill("#padPlan","ABAB")
        expect(page.locator(".plan-hit").first).to_be_visible()
        expect(page.locator(".pnote").filter(has_text="should rhyme")).to_have_count(0)
        expect(page.locator(".pnote").filter(has_text="Scheme may use alternative dictionary readings")).to_be_visible()
        expect(page.locator(".rhyme-metric")).to_have_count(2)
        page.fill("#padPlan","nope")
        expect(page.locator(".pnote").filter(has_text="A through H")).to_be_visible()
        expect(page.locator(".rhyme-metric")).to_have_count(2)
        page.locator("#padGuide summary").tap()
        expect(page.locator("#padGuide")).to_contain_text("not ratings of rhyme quality or an actual vocal performance")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_copy_never_changes_rhyme_text_or_announces_stale_success_p294(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        page=context.new_page()
        errors=[]
        page.on("pageerror",lambda exc:errors.append(str(exc)))
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        expect(page.locator('#results .w[data-w="regret"] + .duplicate')).to_be_visible()
        context.set_offline(True)
        first=page.locator('#results .w[data-w="regret"] + .duplicate')
        word=page.locator('#results .w[data-w="regret"] span').first
        original=word.inner_text()
        page.evaluate("""()=>{
          window.copyCalls=[];
          Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async t=>{copyCalls.push(t);throw new DOMException('denied','NotAllowedError')}}});
          document.execCommand=cmd=>false;
        }""")
        first.tap()
        page.wait_for_function("window.copyCalls.length===1")
        observed=page.evaluate("""()=>({text:document.querySelector('#results .w[data-w="regret"] span').textContent,
          message:document.querySelector('#copyStatus')?.textContent||'',selected:getSelection().toString(),
          fakeSuccess:document.querySelector('#results .w[data-w="regret"] span').classList.contains('copied')})""")
        assert observed=={"text":original,"message":"Copy blocked. Touch and hold the text to copy it.","selected":"regret","fakeSuccess":False},observed
        # Two native writes remain pending. Older success must not override
        # newer denied selection/status, nor modify either rhyme label.
        second=page.locator('#results .w[data-w="debt"] + .duplicate')
        expect(second).to_be_visible()
        page.evaluate("""()=>{
          window.pendingCopies=[];
          navigator.clipboard.writeText=t=>new Promise((resolve,reject)=>pendingCopies.push({t,resolve,reject}));
        }""")
        first.tap();second.tap()
        page.wait_for_function("pendingCopies.length===2")
        assert page.evaluate("pendingCopies.map(x=>x.t)")==["regret","debt"]
        page.evaluate("pendingCopies[1].reject(new DOMException('denied','NotAllowedError'))")
        notice=page.locator("#copyStatus")
        expect(notice).to_contain_text("Copy blocked")
        assert page.evaluate("getSelection().toString()")=="debt"
        page.evaluate("pendingCopies[0].resolve()")
        expect(notice).to_contain_text("Copy blocked")
        assert page.evaluate("getSelection().toString()")=="debt"
        assert word.inner_text()==original
        expect(page.locator('#results .w[data-w="debt"] span').first).to_have_text("debt")
        assert not errors


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_ai_line_copy_reports_actual_denial_and_exact_fallback_p294(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        page=context.new_page()
        def mock(route):
            headers={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Methods":"POST","Access-Control-Allow-Headers":"Content-Type"}
            if route.request.method=="OPTIONS":return route.fulfill(status=204,headers=headers)
            return route.fulfill(status=200,content_type="application/json",headers=headers,body=json.dumps({
                "lines":["Our footprints fading as we go","The night is cold","The city sleeps in frozen light"],"model":"synthetic-fixture"}))
        page.route("https://rhymer-ai.mock.invalid/**",mock)
        page.goto(site_url+scope+"#line")
        page.fill("#prevLine","walking through the falling snow")
        page.tap("#aiGo")
        expect(page.locator("#aiLine")).to_have_attribute("data-state","done",timeout=30000)
        row=page.locator("#aiLine .ail").first
        source=row.locator(".txt")
        button=row.locator(".cp")
        line=source.inner_text()
        assert line and button.get_attribute("data-copy")==line
        page.evaluate("""()=>{
          window.copyAttempts=[];
          Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async()=>{throw new DOMException('denied','NotAllowedError')}}});
          document.execCommand=cmd=>{copyAttempts.push(getSelection().toString());return false};
        }""")
        button.tap()
        page.wait_for_function("copyAttempts.length===1")
        result=page.evaluate("""()=>({notice:document.querySelector('#copyStatus')?.textContent||'',
          button:document.querySelector('#aiLine .cp').textContent,
          selected:getSelection().toString(),attempt:copyAttempts[0]})""")
        assert result=={"notice":"Copy blocked. Touch and hold the text to copy it.","button":"Copy","selected":line,"attempt":line},result
        page.evaluate("document.execCommand=cmd=>{copyAttempts.push(getSelection().toString());return true}")
        button.tap()
        expect(page.locator("#copyStatus")).to_have_text("Copied")
        expect(button).to_have_text("Copied ✓")
        assert page.evaluate("copyAttempts[1]")==line
        assert page.evaluate("getSelection().toString()")==""
        expect(button).to_have_text("Copy",timeout=5000)
        expect(source).to_have_text(line)
        expect(page.locator("#prevLine")).to_have_value("walking through the falling snow")
        page.unroute("https://rhymer-ai.mock.invalid/**")
        page.route("https://rhymer-ai.mock.invalid/**",lambda route:route.abort())
        page.select_option("#aiLine .aimood","dark")
        expect(page.locator("#aiLine")).to_have_attribute("data-state","fallback",timeout=30000)
        word=page.locator("#aiLine .fbw").first
        expect(word).to_be_visible()
        exact=word.get_attribute("data-copy")
        before=word.inner_text()
        page.evaluate("document.execCommand=cmd=>{copyAttempts.push(getSelection().toString());return false}")
        word.tap()
        expect(page.locator("#copyStatus")).to_contain_text("Copy blocked")
        assert page.evaluate("copyAttempts.at(-1)")==exact
        assert page.evaluate("getSelection().toString()")==exact
        assert word.inner_text()==before


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_common_shortlist_membership_and_order_across_queries_p295(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.get_by_role("button",name="30 common rhymes").tap()
        page.locator("#filters summary").tap()
        results=page.locator("#results .w")
        for query in ["forget","light","rhyme"]:
            page.fill("#q",query)
            page.locator("#q").press("Enter")
            expect(page.locator("#status strong")).to_have_text(query,timeout=30000)
            if not page.locator("#filters").evaluate("e=>e.open"):
                page.locator("#filters summary").tap()
            for kind in ["All","Words"]:
                page.select_option("#kind",kind)
                membership=None
                for order in ["alpha","syllables","freq","strength","length","score"]:
                    page.select_option("#sort",order)
                    expected=page.evaluate("""async q=>{
                      const prefs=Object.fromEntries([...document.querySelectorAll("#filters select,#filters input:not(#meaningMode),.modes select,.modes input,#themeOnly")].map(n=>[n.id,n.type==="checkbox"?n.checked:n.value]));
                      const rows=(await SoundSearch.run(q,{...prefs,kind:"Words",focus:prefs.focusSound,lyrics:document.querySelector("#pad").value})).rows;
                      const eligible=rows.filter(x=>x.record.freq>=2&&!x.word.includes(" ")&&x.strength>=79);
                      eligible.sort((a,b)=>b.strength-a.strength||b.record.freq-a.record.freq||b.score-a.score||a.word.localeCompare(b.word));
                      const selected=new Set(eligible.slice(0,30).map(r=>r.word));
                      return rows.filter(r=>selected.has(r.word)).map(r=>r.word);
                    }""",query)
                    assert len(expected)>0
                    page.wait_for_function("""expected=>JSON.stringify([...document.querySelectorAll("#results .w")].map(x=>x.dataset.w))===JSON.stringify(expected)""",arg=expected,timeout=10000)
                    if membership is None:membership=set(expected)
                    assert set(expected)==membership
                    assert list(map(int,page.locator("#results .rhyme-rank").all_text_contents()))==list(range(1,len(expected)+1))
        # The full view must still display the complete untrimmed ordered set.
        page.get_by_role("button",name="Full results").tap()
        expect(page.locator('[data-rhyme-view="all"]')).to_have_attribute("aria-pressed","true")
        expect(page.locator("#status")).to_have_attribute("data-state","done")
        full=page.evaluate("""async ()=>{
          const expected=(await SoundSearch.run("rhyme",{kind:"Words",sort:"score"})).rows.map(r=>r.word);
          while(document.querySelector("#results .next"))document.querySelector("#results .next").click();
          return {expected,actual:[...document.querySelectorAll("#results .w")].map(x=>x.dataset.w)};
        }""")
        assert full["actual"]==full["expected"] and len(full["actual"])>=30
        page.get_by_role("button",name="30 common rhymes").tap()
        expect(page.locator('[data-rhyme-view="common"]')).to_have_attribute("aria-pressed","true")
        # Selecting phrases must return to the full view, not a words-only
        # shortlist or misleading common-list label.
        page.select_option("#kind","Phrases")
        page.wait_for_function("document.querySelector('#status').dataset.state==='done'")
        expect(page.locator(".result-views")).to_be_hidden()
        assert page.locator("#results .w").count() > 0
        expect(page.locator('[data-rhyme-view="all"]')).to_have_attribute("aria-pressed","true")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_result_details_associated_with_each_trigger_and_list_p296(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        first=page.locator('#results .w[data-w="regret"]')
        second=page.locator('#results .w[data-w="debt"]')
        expect(first).to_have_attribute("aria-expanded","false")
        first.tap();second.tap()
        pairs=[]
        for trigger in [first,second]:
            expect(trigger).to_have_attribute("aria-expanded","true")
            id_=trigger.get_attribute("aria-controls")
            assert id_,trigger.get_attribute("data-w")
            info=page.locator("#"+id_)
            expect(info).to_be_visible()
            assert info.locator("..").locator(".w").get_attribute("data-w")==trigger.get_attribute("data-w")
            pairs.append(id_)
        assert len(set(pairs))==2
        assert page.locator("#results .rhyme-list[role=list]").count()==page.locator("#results .rhyme-list").count()>0
        first.tap()
        expect(first).to_have_attribute("aria-expanded","false")
        assert first.get_attribute("aria-controls") is None
        expect(page.locator("#"+pairs[0])).to_have_count(0)
        expect(page.locator("#"+pairs[1])).to_be_visible()
        first.tap()
        id_=first.get_attribute("aria-controls")
        assert id_ and page.locator("#"+id_).count()==1
        page.reload()
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        for trigger in [first,second]:
            expect(trigger).to_have_attribute("aria-expanded","true")
            updated=trigger.get_attribute("aria-controls")
            assert updated and page.locator("#"+updated).count()==1
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_related_and_verify_typographic_query_canonical_parity_p297(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        cases=[
            ["can’t","can't",["chant","plant","rant","zzqxplant"]],
            ["don’t","don't",["won't","goat","note","zzqxnight"]],
            ["weʼll","we'll",["shell","well","tell"]],
            ["they‘re","they're",["hair","care","there"]],
            ["well‑known","well-known",["stone","alone","grown"]],
            ["good‐for‐nothing","good-for-nothing",["nothing","something","bluffing"]],
        ]
        observed=page.evaluate("""async cases=>{
          async function req(api,word,items){
            const response=api==='verify'
              ? await fetch('api/verify',{method:'POST',body:JSON.stringify({word,items})})
              : await fetch('api/'+api+'?limit=10&word='+encodeURIComponent(word));
            const body=await response.json();delete body.elapsed_ms;
            return {status:response.status,body};
          }
          const out=[];
          for(const [smart,plain,items] of cases){
            for(const api of ['related','verify'])out.push({smart,plain,api,typed:await req(api,smart,items),canonical:await req(api,plain,items)});
          }
          const invalid=[];for(const word of ["can't!","well–known","zzqxnight"])for(const api of ['related','verify'])
            invalid.push({word,api,result:await req(api,word,['night','light'])});
          return {out,invalid};
        }""",cases)
        assert all(row["typed"]==row["canonical"] and row["typed"]["status"]==200 for row in observed["out"]),observed
        cant=next(r for r in observed["out"] if r["smart"]=="can’t" and r["api"]=="verify")
        assert {"chant","plant"}<={x["text"] for x in cant["typed"]["body"]["items"]}
        assert "zzqxplant" not in {x["text"] for x in cant["typed"]["body"]["items"]}
        for row in observed["invalid"]:
            assert row["result"]["status"]==(200 if row["word"]=="zzqxnight" else 400),row
            if row["word"]=="zzqxnight":
                b=row["result"]["body"]
                assert not b.get("items") and not b.get("related") and not b.get("phrases"),row
        context.set_offline(True)
        offline=page.evaluate("""async cases=>{
          for(const [smart,plain,items] of cases)for(const api of ["related","verify"]){
            const req=async word=>{const r=api==="verify"?await fetch("api/verify",{method:"POST",body:JSON.stringify({word,items})}):await fetch("api/related?limit=10&word="+encodeURIComponent(word));
              if(!r.ok)throw Error(api+" unavailable offline");return await r.json()};
            if(JSON.stringify(await req(smart))!==JSON.stringify(await req(plain)))throw Error(api+" offline normalization mismatch");
          }
          return true;
        }""",cases)
        assert offline
        page.locator("#t-pad").tap()
        personal="I can’t forget\nThat well‑known night"
        page.fill("#pad",personal)
        expect(page.locator("#padSaved")).to_have_text("Saved")
        assert page.locator("#pad").input_value()==personal
        page.reload()
        expect(page.locator("#pad")).to_have_value(personal)


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_automatic_common_view_reset_storage_failure_visible_p298(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.locator("#t-pad").tap()
        draft="Original private verse"
        page.fill("#pad",draft)
        expect(page.locator("#padSaved")).to_have_text("Saved")
        page.locator("#t-rhymes").tap()
        page.get_by_role("button",name="30 common rhymes").tap()
        expect(page.locator('[data-rhyme-view="common"]')).to_have_attribute("aria-pressed","true")
        assert page.evaluate("deviceStore.getItem(VIEW_KEY)")=="common"
        page.locator("#filters summary").tap()
        page.evaluate("""()=>{
          window.realViewWrite=Storage.prototype.setItem;
          Storage.prototype.setItem=function(key,val){
            if(key===VIEW_KEY&&val==="all")throw new DOMException("View preference denied","QuotaExceededError");
            return realViewWrite.call(this,key,val);
          };
        }""")
        page.select_option("#kind","Phrases")
        expect(page.locator('[data-rhyme-view="all"]')).to_have_attribute("aria-pressed","true")
        expect(page.locator(".result-views")).to_be_hidden()
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=30000)
        report=page.evaluate("""()=>({pending:deviceStore.getItem(VIEW_KEY),durable:localStorage.getItem(VIEW_KEY),warning:!document.querySelector('#saveWarning').hidden})""")
        assert report=={"pending":"all","durable":"common","warning":True},report
        expect(page.locator("#pad")).to_have_value(draft)
        page.evaluate("()=>{Storage.prototype.setItem=realViewWrite;}")
        page.select_option("#kind","Words")
        expect(page.locator(".result-views")).to_be_visible()
        page.get_by_role("button",name="30 common rhymes").tap()
        page.get_by_role("button",name="Full results").tap()
        assert page.evaluate("localStorage.getItem(VIEW_KEY)")=="all"
        expect(page.locator("#saveWarning")).to_be_hidden()
        expect(page.locator("#pad")).to_have_value(draft)


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_stale_dictionary_retry_does_not_analyze_replaced_pad_p298(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True,service_workers="block") as context:
        page=context.new_page()
        page.route("**/data/words-2.json",lambda r:r.abort())
        page.goto(site_url+scope+"#pad")
        original="Walk at night\nSee the light"
        latest="I hear the rain\nI feel the pain"
        page.fill("#pad",original)
        retry=page.get_by_role("button",name="Retry analysis")
        expect(retry).to_be_visible(timeout=30000)
        page.unroute("**/data/words-2.json")
        held=[]
        page.route("**/data/words-2.json",lambda route:held.append(route))
        page.evaluate("""()=>{
          window.analysisRequests=[];
          const old=window.fetch;
          window.fetch=(url,options)=>{if(String(url).includes('api/analyze')&&options?.method==='POST')analysisRequests.push(JSON.parse(options.body).text);return old(url,options)};
        }""")
        retry.tap()
        # Poll via browser calls so the intercepted real data transfer stays
        # pending until the user starts a newer analysis.
        for _ in range(30):
            if held:break
            page.wait_for_timeout(100)
        assert held,"Dictionary retry did not start the expected shard transfer"
        page.evaluate("()=>{analysisRequests.length=0;}")
        page.fill("#pad",latest)
        page.wait_for_function("(text)=>analysisRequests.includes(text)",arg=latest,timeout=2500)
        for route in held:route.continue_()
        expect(page.locator("#scheme b")).to_have_text("AA",timeout=30000)
        expect(page.locator("#padStats")).to_contain_text("8 syllables")
        assert page.evaluate("analysisRequests")==[latest],page.evaluate("analysisRequests")
        expect(page.locator("#pad")).to_have_value(latest)
        assert page.evaluate("deviceStore.getItem(padKey)")==latest


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_vowel_echo_details_show_exact_evidence_not_exact_rhyme_p299(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=warmongering")
        page.wait_for_function("!!navigator.serviceWorker.controller")
        expect(page.locator("#status strong")).to_have_text("warmongering",timeout=60000)
        context.set_offline(True)
        page.locator("#filters summary").tap()
        page.select_option("#kind","Words")
        page.select_option("#focusSound","Vowel echoes")
        for query,accent in [("warmongering",""),("warmongering","Nonrhotic"),("unwaveringly","")]:
            page.fill("#q",query)
            page.press("#q","Enter")
            expect(page.locator("#status strong")).to_have_text(query)
            if not page.locator("#filters").evaluate("e=>e.open"):page.locator("#filters summary").tap()
            page.select_option("#accent",accent)
            expected=page.evaluate("""async ([q,accent])=>{
              const {isV,strip}=soundData();
              const rows=(await SoundSearch.run(q,{kind:"Words",focus:"Vowel echoes",accent})).rows;
              const x=rows.find(r=>r.word==="lingering")||rows[0];
              if(!x||x.type!=="Vowel echo"||x.strength>=100)throw Error("Missing verified echo");
              const ph=x.adjustedWord, vowels=ph.filter(isV).slice(-2).map(strip).join(" ");
              const coda=ph.slice(ph.findLastIndex(isV)+1).map(strip).join(" ");
              return {word:x.word,vowels,coda,strength:x.strength};
            }""",[query,accent])
            trigger=page.locator('#results .w[data-w="'+expected["word"]+'"]')
            expect(trigger).to_be_visible(timeout=30000)
            if trigger.get_attribute("aria-expanded")!="true":trigger.tap()
            details=trigger.locator("..").locator(".info strong").first
            expect(details).to_contain_text("Last two matching ending vowels · "+expected["vowels"])
            expect(details).to_contain_text("final consonants · "+expected["coda"] if expected["coda"] else "open ending (no final consonants)")
            expect(details).to_contain_text("stress can differ · not exact rhyme")
            expect(details).to_contain_text(str(expected["strength"])+"/100")
        page.fill("#q","hm")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("hm")
        page.select_option("#focusSound","Assonance")
        expect(page.locator("#status")).to_contain_text("Assonance needs a vowel")
        assert page.locator("#status").inner_text().count("No vowel in this reading")==1
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_curated_details_keep_meaning_and_existing_wordnet_senses_p300(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=purple")
        expect(page.locator("#status strong")).to_have_text("purple",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        # Curated meanings must remain usable on a fresh offline shell.
        context.set_offline(True)
        row=page.locator('#results [data-w="empurple"]')
        row.tap()
        senses=row.locator("..").locator(".senses")
        expect(senses).to_contain_text("To give something a purple hue or to turn purple.")
        expect(senses.get_by_role("button",name="Retry definition")).to_be_visible()
        expect(senses).to_contain_text("WordNet unavailable")
        context.set_offline(False)
        senses.get_by_role("button",name="Retry definition").press("Enter")
        expect(senses).to_contain_text("color purple")
        expect(senses).to_contain_text("purpurate")
        expect(senses).to_contain_text("To give something a purple hue or to turn purple.")
        expect(senses.get_by_role("link",name="WordNet 3.0 · Princeton University")).to_be_visible()
        # Curated spelling/meaning and complete existing WordNet entries remain separate.
        for query,word,curated,meaning,syn in [
          ("think","kink","A sharp bend or twist","a painful muscle spasm","crick"),
          ("sing","bling","Flashy jewelry","flashy, ostentatious jewelry","bling bling"),
          ("criticized","criticised","UK spelling of criticized","criticise · base verb","criticize"),
        ]:
            page.fill("#q",query)
            page.press("#q","Enter")
            expect(page.locator("#status strong")).to_have_text(query)
            row=page.locator('#results [data-w="'+word+'"]')
            expect(row).to_be_visible(timeout=30000)
            row.tap()
            senses=row.locator("..").locator(".senses")
            expect(senses).to_contain_text(curated)
            expect(senses).to_contain_text(meaning)
            expect(senses).to_contain_text(syn)
            expect(senses).to_contain_text("Synonyms belong to their listed sense.")
            expect(senses.get_by_role("link",name="WordNet 3.0 · Princeton University")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        # A curated entry with no additional dictionary data is not offered
        # a misleading optional lookup or network retry.
        page.fill("#q","purple")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("purple")
        row=page.locator('#results [data-w="curple"]')
        row.tap()
        senses=row.locator("..").locator(".senses")
        expect(senses).to_contain_text("The rear of a horse")
        expect(senses.locator(".additional-senses")).to_have_count(0)
        page.fill("#q","beds")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("beds")
        row=page.locator('#results [data-w="meds"]')
        row.tap()
        senses=row.locator("..").locator(".senses")
        expect(senses).to_contain_text("Medications.")
        expect(senses.locator(".additional-senses")).to_have_count(0)
        expect(senses).not_to_contain_text("degree in education")


def test_curated_additional_sense_inventory_matches_pack_p300(site_url):
    from pathlib import Path
    root=Path(ROOT)/"site"
    inventories=[]
    for scope in ("","phone/"):
        data=root/scope/"data"
        lex=json.loads((data/"lex.json").read_text())
        candidates=set(lex["rare"])|set(lex["informal_words"])|set(lex["reviewed_words"])
        direct=set()
        references=set()
        for shard in (data/"definitions").glob("*.json"):
            entries=json.loads(shard.read_text())
            direct.update(w for w in candidates if entries.get(w))
            references.update(w for w in candidates if entries.get("_forms",{}).get(w))
            if shard.name=="m.json":
                assert "meds" not in entries.get("_forms",{})
                assert "degree in education" in entries["med"][0][1]
        assert lex["additional_senses"]==sorted(direct|references)
        assert {"wordplay","empurple","kink","bling","criticised"}<=set(lex["additional_senses"])
        assert not {"meds","curple"} & set(lex["additional_senses"])
        inventories.append(lex["additional_senses"])
    assert inventories[0]==inventories[1]


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_curated_word_optional_lookup_privacy_and_retry_p301(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        page=context.new_page()
        requests=[]
        def dictionary(route):
            requests.append((route.request.url,route.request.method,route.request.post_data,route.request.headers.get("referer")))
            headers={"access-control-allow-origin":"*"}
            if len(requests)==1:
                route.fulfill(status=503,headers=headers)
            else:
                route.fulfill(status=200,headers=headers,json={"en":[{
                    "language":"English","partOfSpeech":"Noun",
                    "definitions":[{"definition":"An additional public dictionary meaning.<script>DO NOT DISPLAY</script>"}],
                }]})
        page.route("https://en.wiktionary.org/api/rest_v1/page/definition/**",dictionary)
        page.goto(site_url+scope+"?w=fresh")
        expect(page.locator("#status strong")).to_have_text("fresh",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        page.locator("#t-pad").tap()
        private="this private lyric must remain only here"
        page.fill("#pad",private)
        page.locator("#t-rhymes").tap()
        row=page.locator('#results [data-w="sesh"]')
        expect(row).to_be_visible()
        page.fill("#q","unsent private search")
        row.tap()
        box=row.locator("..").locator(".senses")
        expect(box).to_contain_text("time spent practicing")
        control=box.get_by_role("button",name="Look up on Wiktionary")
        expect(control).to_be_visible()
        assert control.bounding_box()["height"]>=48
        expect(box).to_contain_text("Only this word is sent to Wiktionary if you choose to look it up.")
        assert not requests
        control.tap()
        expect(box).to_contain_text("Online dictionary unavailable")
        expect(box).to_contain_text("time spent practicing")
        expect(box.get_by_role("link",name="Wiktionary")).to_have_attribute("href","https://en.wiktionary.org/wiki/sesh")
        box.get_by_role("button",name="Retry Wiktionary lookup").tap()
        expect(box).to_contain_text("An additional public dictionary meaning.")
        expect(box).not_to_contain_text("DO NOT DISPLAY")
        expect(box).to_contain_text("time spent practicing")
        assert requests==[("https://en.wiktionary.org/api/rest_v1/page/definition/sesh","GET",None,None)]*2
        expect(page.locator("#q")).to_have_value("unsent private search")
        page.locator("#t-pad").tap()
        expect(page.locator("#pad")).to_have_value(private)
        assert len(requests)==2
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        # Check every existing curated entry without local extra senses.
        # Detached controls cannot initiate a request; actual activation
        # remains an explicit selection in the visible result below.
        count=page.evaluate("""()=>{
          const {lex}=soundData().W;
          const words=new Set([...lex.rare.keys(),...lex.informalWords.keys(),...lex.reviewedWords.keys()]);
          let count=0;
          for(const word of words){
            if(lex.additionalSenses.has(word))continue;
            const box=document.createElement('div');
            RhymerMeanings.addResultLookup(box,word,true);
            if(!box.querySelector('button'))throw Error('Missing curated lookup: '+word);
            count++;
          }
          for(const raw of ["a private lyric","a/b","http://example.com","<script>","foo.bar","a i"]){
            const box=document.createElement('div');
            RhymerMeanings.addResultLookup(box,raw,true);
            if(box.querySelector('button'))throw Error('Unsafe lookup: '+raw);
          }
          for(const raw of ["'cause","sippin'","a.i."]){
            if(RhymerMeanings.headword(raw))throw Error('Automatic validator broadened: '+raw);
            const box=document.createElement('div');
            RhymerMeanings.addResultLookup(box,raw);
            if(box.querySelector('button'))throw Error('Unreviewed title accepted: '+raw);
          }
          return count;
        }""")
        assert count>=408
        assert len(requests)==2
        page.locator("#t-rhymes").tap()
        page.fill("#q","trippin'")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("trippin'")
        row=page.locator("#results [data-w=\"sippin'\"]")
        row.tap()
        box=row.locator("..").locator(".senses")
        expect(box.get_by_role("button",name="Look up on Wiktionary")).to_be_visible()
        assert len(requests)==2
        box.get_by_role("button",name="Look up on Wiktionary").tap()
        expect(box).to_contain_text("An additional public dictionary meaning.")
        assert len(requests)==3 and requests[-1][0] in (
            "https://en.wiktionary.org/api/rest_v1/page/definition/sippin'",
            "https://en.wiktionary.org/api/rest_v1/page/definition/sippin%27")
        assert requests[-1][1:]==("GET",None,None)


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_online_meaning_opt_out_survives_storage_denial_and_reload_p302(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        calls=[]
        context.route("https://en.wiktionary.org/api/rest_v1/page/definition/**",lambda r:(
            calls.append(r.request.url.rsplit("/",1)[-1]),
            r.fulfill(status=200,headers={"access-control-allow-origin":"*"},json={"en":[{"language":"English","partOfSpeech":"Noun","definitions":[{"definition":"Public example."}]}]})
        ))
        page=context.new_page()
        page.goto(site_url+scope+"?w=cat")
        expect(page.locator("#status strong")).to_have_text("cat",timeout=60000)
        page.locator("#filters summary").tap()
        toggle=page.locator("#meaningMode")
        toggle.check()
        expect(page.locator("#meaningPanel")).to_contain_text("Public example.")
        key=("phone-" if scope else "")+"rhymer-online-meanings"
        assert page.evaluate("key=>localStorage.getItem(key)",key)=="1"
        page.evaluate("""key=>{
          const original=Storage.prototype.setItem;
          Storage.prototype.setItem=function(k,v){
            if(this===localStorage&&k===key)throw new DOMException("denied","QuotaExceededError");
            return original.call(this,k,v);
          };
        }""",key)
        toggle.uncheck()
        expect(page.locator("#meaningPanel")).to_be_hidden()
        expect(page.locator("#meaningPreferenceWarning")).to_contain_text("including after reload")
        expect(page.locator("#saveWarning")).to_be_visible()
        assert page.evaluate("key=>localStorage.getItem(key)",key)=="1"
        count=len(calls)
        page.reload()
        expect(page.locator("#status strong")).to_have_text("cat",timeout=60000)
        expect(toggle).not_to_be_checked()
        page.fill("#q","dog")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("dog")
        assert len(calls)==count,calls
        expect(page.locator("#meaningPanel")).to_be_hidden()
        if not page.locator("#filters").evaluate("e=>e.open"):page.locator("#filters summary").tap()
        toggle.check()
        expect(page.locator("#meaningPanel")).to_contain_text("Public example.")
        assert calls[-1]=="dog" and len(calls)==count+1


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("denied", [False,True])
def test_online_meaning_opt_out_disables_stale_tabs_p302(browser,site_url,scope,denied):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        calls=[]
        context.route("https://en.wiktionary.org/api/rest_v1/page/definition/**",lambda r:(
            calls.append(r.request.url.rsplit("/",1)[-1]),
            r.fulfill(status=200,headers={"access-control-allow-origin":"*"},json={"en":[{"language":"English","partOfSpeech":"Noun","definitions":[{"definition":"Public example."}]}]})
        ))
        first=context.new_page()
        first.goto(site_url+scope+"?w=cat")
        expect(first.locator("#status strong")).to_have_text("cat",timeout=60000)
        first.locator("#filters summary").tap()
        first.locator("#meaningMode").check()
        expect(first.locator("#meaningPanel")).to_contain_text("Public example.")
        second=context.new_page()
        second.goto(site_url+scope+"?w=dog")
        expect(second.locator("#status strong")).to_have_text("dog",timeout=60000)
        expect(second.locator("#meaningMode")).to_be_checked()
        if denied:
            key=("phone-" if scope else "")+"rhymer-online-meanings"
            first.evaluate("""key=>{
                const original=Storage.prototype.setItem;
                Storage.prototype.setItem=function(k,v){
                    if(this===localStorage&&k===key)throw new DOMException("denied","QuotaExceededError");
                    return original.call(this,k,v);
                };
            }""",key)
        first.locator("#meaningMode").uncheck()
        expect(second.locator("#meaningMode")).not_to_be_checked()
        expect(second.locator("#meaningPanel")).to_be_hidden()
        count=len(calls)
        second.fill("#q","rain")
        second.press("#q","Enter")
        expect(second.locator("#status strong")).to_have_text("rain")
        assert len(calls)==count,calls
        second.reload()
        expect(second.locator("#status strong")).to_have_text("rain",timeout=60000)
        expect(second.locator("#meaningMode")).not_to_be_checked()
        assert len(calls)==count,calls
        # An opt-in in another tab may not silently opt this one back in.
        first.locator("#meaningMode").check()
        expect(first.locator("#meaningPanel")).to_contain_text("Public example.")
        expect(second.locator("#meaningMode")).not_to_be_checked()


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_online_meaning_unreadable_guard_is_fail_closed_p302(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        calls=[]
        context.route("https://en.wiktionary.org/api/rest_v1/page/definition/**",lambda r:(
            calls.append(r.request.url.rsplit("/",1)[-1]),
            r.fulfill(status=200,headers={"access-control-allow-origin":"*"},json={"en":[{"language":"English","partOfSpeech":"Noun","definitions":[{"definition":"Public example."}]}]})
        ))
        key=("phone-" if scope else "")+"rhymer-online-meanings"
        context.add_init_script(script="""(() => {
          const key=%s;
          localStorage.setItem(key,"1");
          const original=Storage.prototype.getItem;
          Storage.prototype.getItem=function(k){
              if(this===sessionStorage&&k===key+"-off-in-tab")throw new DOMException("denied","SecurityError");
              return original.call(this,k);
          };
        })()""" % json.dumps(key))
        page=context.new_page()
        page.goto(site_url+scope+"?w=cat")
        expect(page.locator("#status strong")).to_have_text("cat",timeout=60000)
        expect(page.locator("#meaningMode")).not_to_be_checked()
        assert not calls
        page.locator("#filters summary").tap()
        expect(page.locator("#meaningPreferenceWarning")).to_contain_text("could not be read")
        page.locator("#meaningMode").check()
        expect(page.locator("#meaningPanel")).to_contain_text("Public example.")
        assert calls==["cat"]
        page.evaluate("""key=>{
            const original=Storage.prototype.setItem;
            Storage.prototype.setItem=function(k,v){
                if(k===key||k===key+"-off-in-tab")throw new DOMException("denied","QuotaExceededError");
                return original.call(this,k,v);
            };
        }""",key)
        page.locator("#meaningMode").uncheck()
        expect(page.locator("#meaningPreferenceWarning")).to_contain_text("recheck it after reload")
        expect(page.locator("#meaningPanel")).to_be_hidden()
        page.fill("#q","dog")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("dog")
        assert calls==["cat"]


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_online_meaning_explicit_page_only_enable_and_dispatch_guard_p302(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        calls=[]
        context.route("https://en.wiktionary.org/api/rest_v1/page/definition/**",lambda r:(
            calls.append(r.request.url.rsplit("/",1)[-1]),
            r.fulfill(status=200,headers={"access-control-allow-origin":"*"},json={"en":[{"language":"English","partOfSpeech":"Noun","definitions":[{"definition":"Public example."}]}]})
        ))
        page=context.new_page()
        page.goto(site_url+scope+"?w=cat")
        expect(page.locator("#status strong")).to_have_text("cat",timeout=60000)
        key=("phone-" if scope else "")+"rhymer-online-meanings"
        page.evaluate("""key=>{
            const original=Storage.prototype.setItem;
            Storage.prototype.setItem=function(k,v){
              if(this===localStorage&&k===key)throw new DOMException("denied","QuotaExceededError");
              return original.call(this,k,v);
            };
        }""",key)
        page.locator("#filters summary").tap()
        toggle=page.locator("#meaningMode")
        toggle.check()
        expect(page.locator("#meaningPreferenceWarning")).to_contain_text("enabled on this page only")
        expect(page.locator("#meaningPanel")).to_contain_text("Public example.")
        page.fill("#q","dog")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("dog")
        expect(page.locator("#meaningPanel")).to_contain_text("Meaning of “dog”")
        assert calls==["cat","dog"]
        page.reload()
        expect(page.locator("#status strong")).to_have_text("dog",timeout=60000)
        expect(toggle).not_to_be_checked()
        assert calls==["cat","dog"]
        if not page.locator("#filters").evaluate("e=>e.open"):page.locator("#filters summary").tap()
        toggle.check()
        expect(page.locator("#meaningPanel")).to_contain_text("Meaning of “dog”")
        assert calls==["cat","dog","dog"]
        # Simulate a durable opt-out before any queued cross-tab event is
        # delivered. Same-document storage writes generate no storage event.
        page.evaluate("key=>localStorage.setItem(key,'0')",key)
        expect(toggle).to_be_checked()
        page.fill("#q","rain")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("rain")
        expect(toggle).not_to_be_checked()
        assert calls==["cat","dog","dog"]


def test_phone_stress_strip_table_exact_for_all_dictionary_tokens_p308(browser,site_url):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+"phone/?w=hello")
        expect(page.locator("#status strong")).to_have_text("hello",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        counts=page.evaluate(r"""()=>{
          const {W,strip,isV}=soundData(),tokens=new Set();
          for(const word of W.words)for(const reading of W.info.get(word).prons)
            for(const token of reading)tokens.add(token);
          const vowels=new Set("AA AE AH AO AW AY EH ER EY IH IY OW OY UH UW".split(" "));
          const consonants="B D G P T K V DH Z ZH F TH S SH HH M N NG L R CH JH W Y".split(" ");
          const all=new Set([...tokens,"","__proto__","constructor","toString","AH3","A1B2","AH12","123","a0","AH1 AH2","AH٠","emoji🎵9","?"]);
          for(const ph of [...vowels,...consonants])for(const suffix of ["","0","1","2"])all.add(ph+suffix);
          for(const token of all){
            const expected=token.replace(/\d/g,"");
            if(strip(token)!==expected||isV(token)!==vowels.has(expected))throw Error("Mismatch "+token);
          }
          for(const invalid of [null,undefined,1,{},[]]){
            let a,b;
            try{invalid.replace(/\d/g,"");a="returned"}catch(e){a=e.name}
            try{strip(invalid);b="returned"}catch(e){b=e.name}
            if(a!==b)throw Error("Invalid-input behavior changed");
          }
          return [tokens.size,all.size];
        }""")
        assert counts[0]>=69 and counts[1]>=169


def test_compact_coda_score_matches_frozen_reference_p315(browser,site_url):
    from pathlib import Path
    reference=(Path(__file__).parent/"fixtures/coda-reference-p314.js").read_text()
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+"phone/?w=hello")
        expect(page.locator("#status strong")).to_have_text("hello",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        result=page.evaluate('''()=>{
          const {W,keys,segments,closeCodaScore:actual}=soundData();
          '''+reference+'''
          const reference=closeCodaScore;
          let tested=0,nonzero=0;
          function compare(a,b){
            const e=reference(a,b),g=actual(a,b);
            if(e!==g)throw Error(JSON.stringify({a,b,e,g}));
            tested++;if(g)nonzero++;
          }
          const queries=["forget","time","night","love","heart","fire","orange","nation","pain","blue","wolf","silver","world","song","run","strength","rhythm","give","believe","machine","understand","unbelievable","separation","beautiful","through","one","done","right","pride","breath","shadows","existence"];
          for(const w of queries)for(const ph of W.info.get(w)?.prons||[]){
            const a=segments(ph);
            for(const {sig} of (W.assonsig.get(keys(ph).asson)||new Map()).values())compare(a,sig);
          }
          const real=tested;
          const codas=[[],["R"],["L"],["T"],["D"],["S"],["TH"],["M"],["N"],["NG"],["N","D"],["M","B"],["NG","G"],["R","T"],["R","S"],["T","S"],["L","D"],["SH"],["CH"],["S","T","R"],["T","R"],["DH"],["Z"]];
          for(const a of codas)for(const b of codas){
            compare([a],[b]);compare([a,["L"]],[b,["L"]]);
            compare([["L"],a],[["R"],b]);compare([a,[]],[[],b]);
          }
          // Original join equivalence, even for unusual tokens outside the dictionary.
          compare([["R T"]],[["R","T"]]);compare([[""]],[[]]);
          return {real,tested,nonzero}
        }''')
        assert result["real"]>=13139 and result["tested"]>=15257 and result["nonzero"]>=136


def test_compact_keys_match_frozen_reference_p316(browser,site_url):
    from pathlib import Path
    reference=(Path(__file__).parent/"fixtures/key-reference-p315.js").read_text()
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+"phone/?w=hello")
        expect(page.locator("#status strong")).to_have_text("hello",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        result=page.evaluate('''()=>{
          const {W,keys:actual,tail,strip}=soundData();
          '''+reference+'''
          let count=0;
          function check(ph){
            const expected=keys(ph),got=actual(ph);
            if(JSON.stringify(expected)!==JSON.stringify(got))throw Error(JSON.stringify({ph,expected,got}));
            count++;
          }
          for(const word of W.words)for(const ph of W.info.get(word).prons)check(ph);
          const corpusCount=count;
          for(const ph of [[],["R"],["AA0"],["AA1"],["AA2"],["AA1","N","EH2","T"],["AA2","N","EH1","T"],["AA0","N","EH0"],["K","AA","T"],[""],["A1B2","N","AH3"],["AA1","R T"],["AH1",,"T"],["AH0",,"T"],[,],["AH2","N",""],["__proto__"],["constructor"],["AH٠","R"],["AH12","N"]])check(ph);
          return {corpusCount,count};
        }''')
        assert result["corpusCount"]>=260830
        assert result["count"]==result["corpusCount"]+20


def test_fused_compact_decoder_reads_every_packed_record_p317(browser,site_url):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+"phone/?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        result=page.evaluate('''async()=>{
          const {W}=soundData();
          const manifest=await (await fetch("data/manifest.json")).json();
          let count=0,readings=0;
          for(let i=0;i<manifest.shards;i++){
            const packed=await (await fetch("data/words-"+i+".json")).json();
            for(const [w,syl,freq,pos,raw,cf] of packed){
              const expected=raw.split("|").map(code=>[...code].map(c=>manifest.phones[c]));
              const data=W.info.get(w);
              if(!data||W.words[count]!==w||data.syl!==syl||data.freq!==freq||
                 data.len!==w.length||data.conf!==["dict","derived","g2p"][cf||0]||
                 JSON.stringify(data.pos)!==JSON.stringify(pos?pos.split(","):[])||
                 JSON.stringify(data.prons)!==JSON.stringify(expected))
                throw Error("Decoded record mismatch "+w);
              count++;readings+=expected.length;
            }
          }
          return {count,readings,words:manifest.words,infoSize:W.info.size};
        }''')
        assert result["count"]==result["words"]==result["infoSize"]
        assert result["count"]>=251515 and result["readings"]>=260830


@pytest.mark.parametrize("scope",["","phone/"])
def test_source_reviewed_five_query_omissions_p318(browser,site_url,scope):
    from pathlib import Path
    reference=json.loads((Path(ROOT)/"docs/five-query-omissions-after-p318.json").read_text())[scope or "primary"]
    lexical=json.loads((Path(ROOT)/"docs/lexical-ranking-oracle-deltas-p343.json").read_text())["cases"] if scope else None
    vocabulary350=json.loads((Path(ROOT)/"docs/vocabulary-oracle-deltas-p350.json").read_text())["cases"][scope or "primary"]
    names354=json.loads((Path(ROOT)/"docs/name-only-review-p354.json").read_text())["cases"][scope or "primary"]
    names384=json.loads((Path(ROOT)/"docs/name-only-review-p384.json").read_text())["cases"][scope or "primary"]
    names387=json.loads((Path(ROOT)/"docs/name-only-review-p387.json").read_text())["cases"][scope or "primary"]
    names388=json.loads((Path(ROOT)/"docs/name-only-review-p388.json").read_text())["cases"][scope or "primary"]
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        result=page.evaluate('''async ([reference,lexical,vocabulary350,names354,names384,names387,names388])=>{
          const base={range:0,focus:"End rhyme",mode:"Rhymes only"},show=r=>r.rows.map(x=>[x.word,x.strength,x.type,x.m,x.raw]);
          const digest=async rows=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(JSON.stringify(rows)))),x=>x.toString(16).padStart(2,"0")).join("");
          const added=["unmet","unset","luncheonette","nyet","charrette","charette","vedette","falconet","piquette","rillette","piquet"];
          for(const mode of ["strict","named"])for(const [q,rows] of Object.entries(reference[mode])){
            let actual=show(await SoundSearch.run(q,{...base,names:mode==="named"}));
            const delta388=names388["five|"+mode+":"+q];
            if(delta388){
              if(mode!=="named"||actual.length!==delta388.after||await digest(actual)!==delta388.new_five_js||
                 delta388.order.length!==delta388.before||new Set(delta388.order).size!==delta388.before||
                 delta388.order.some(i=>!Number.isInteger(i)||i<0||i>=actual.length)||
                 delta388.added.some(x=>JSON.stringify(actual[x.index])!==JSON.stringify(x.five)||
                   !soundData().W.lex.reviewedWords.get(x.five[0])?.names_only))
                throw Error("P388 exact reviewed name delta "+mode+":"+q);
              actual=delta388.order.map(i=>actual[i]);
              if(await digest(actual)!==delta388.old_five_js)throw Error("P388 historical strict digest "+mode+":"+q);
            }
            const delta387=names387["five|"+mode+":"+q];
            if(delta387){
              if(mode!=="named"||actual.length!==delta387.after||await digest(actual)!==delta387.new_five_js||
                 delta387.order.length!==delta387.before||new Set(delta387.order).size!==delta387.before||
                 delta387.order.some(i=>!Number.isInteger(i)||i<0||i>=actual.length)||
                 delta387.added.some(x=>JSON.stringify(actual[x.index])!==JSON.stringify(x.five)||
                   !soundData().W.lex.reviewedWords.get(x.five[0])?.names_only))
                throw Error("P387 exact reviewed name delta "+mode+":"+q);
              actual=delta387.order.map(i=>actual[i]);
              if(await digest(actual)!==delta387.old_five_js)throw Error("P387 historical strict digest "+mode+":"+q);
            }
            const delta384=names384["five|"+mode+":"+q];
            if(delta384){
              if(mode!=="named"||actual.length!==delta384.after||await digest(actual)!==delta384.new_five_js||
                 delta384.order.length!==delta384.before||new Set(delta384.order).size!==delta384.before||
                 delta384.order.some(i=>!Number.isInteger(i)||i<0||i>=actual.length)||
                 delta384.added.some(x=>JSON.stringify(actual[x.index])!==JSON.stringify(x.five)||
                   !soundData().W.lex.reviewedWords.get(x.five[0])?.names_only))
                throw Error("P384 exact reviewed name delta "+mode+":"+q);
              actual=delta384.order.map(i=>actual[i]);
              if(await digest(actual)!==delta384.old_five_js)throw Error("P384 historical strict digest "+mode+":"+q);
            }
            const delta354=names354["five|"+mode+":"+q];
            if(delta354){
              if(actual.length!==delta354.after||await digest(actual)!==delta354.new_five_js||
                 delta354.order.length!==delta354.before||new Set(delta354.order).size!==delta354.before||
                 delta354.order.some(i=>!Number.isInteger(i)||i<0||i>=actual.length)||
                 delta354.added.some(x=>JSON.stringify(actual[x.index])!==JSON.stringify(x.five)))
                throw Error("P354 exact named current delta "+mode+":"+q);
              actual=delta354.order.map(i=>actual[i]);
              if(await digest(actual)!==delta354.old_five_js)throw Error("P354 historical strict digest "+mode+":"+q);
            }
            const delta350=vocabulary350["five|"+mode+":"+q];
            if(delta350){
              if(actual.length!==delta350.after||await digest(actual)!==delta350.new_five_js||
                 delta350.order.length!==delta350.before||new Set(delta350.order).size!==delta350.before||
                 delta350.order.some(i=>!Number.isInteger(i)||i<0||i>=actual.length)||
                 delta350.added.some(x=>JSON.stringify(actual[x.index])!==JSON.stringify(x.five)))
                throw Error("P350 exact current strict delta "+mode+":"+q);
              actual=delta350.order.map(i=>actual[i]);
              if(await digest(actual)!==delta350.old_five_js)throw Error("P350 historical strict digest "+mode+":"+q);
            }
            const rankDelta=lexical?.["five|"+mode+":"+q];
            if(rankDelta&&!rankDelta.unchanged){
              if(rankDelta.query!==q||rankDelta.options.names!==(mode==="named")||
                 actual.length!==rankDelta.count||await digest(actual)!==rankDelta.new_five_js||
                 rankDelta.order.length!==actual.length||new Set(rankDelta.order).size!==actual.length||
                 rankDelta.order.some(i=>!Number.isInteger(i)||i<0||i>=actual.length))
                throw Error("Incorrect exact current rank delta "+mode+":"+q);
              actual=rankDelta.order.map(i=>actual[i]);
              if(await digest(actual)!==rankDelta.old_five_js)throw Error("Historical exact rank digest "+mode+":"+q);
            }
            if(JSON.stringify(actual)!==JSON.stringify(rows))throw Error("Exact row difference "+mode+":"+q);
          }
          const {W}=soundData();
          for(const word of added){
            const entry=W.info.get(word),review=W.lex.reviewedWords.get(word);
            if(entry.conf!=="dict"||!review.url||!entry.pos.length||!review.meaning)throw Error("Missing reviewed entry "+word);
            const reverse=show(await SoundSearch.run(word,base));
            if(!reverse.some(r=>r[0]==="forget"))throw Error("Missing reverse match "+word);
          }
          return added.length;
        }''',[reference,lexical,vocabulary350,names354,names384,names387,names388])
        assert result==11


@pytest.mark.parametrize("scope",["","phone/"])
def test_closed_definition_does_not_start_obsolete_base_lookup_p319(browser,site_url,scope):
    """Closing a result while its definition is pending must not fetch a second letter."""
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True,service_workers="block") as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=his")
        expect(page.locator("#status strong")).to_have_text("his",timeout=60000)
        word=page.locator('#results .w[data-w="is"]')
        expect(word).to_be_visible()
        held=[];bases=[]
        page.route("**/data/definitions/i.json",lambda route: held.append(route))
        def record_base(route):
            bases.append(route.request.url)
            route.continue_()
        page.route("**/data/definitions/b.json",record_base)
        word.tap()
        expect(word).to_have_attribute("aria-expanded","true")
        page.wait_for_function("document.querySelector('.senses')?.textContent.includes('Looking up')")
        for _ in range(20):
            if held:break
            page.wait_for_timeout(50)
        assert len(held)==1
        # Observe actual resolution of the held first letter, not an arbitrary
        # delay. A definition request was in flight when the user closed it.
        word.tap()
        expect(word).to_have_attribute("aria-expanded","false")
        with page.expect_response("**/data/definitions/i.json") as response:
            held.pop().continue_()
        assert response.value.ok
        page.wait_for_timeout(500)
        assert not bases,"Closed result fetched an obsolete base definition"
        # Reopening still completes the legitimate lookup, sharing the existing
        # first-letter cache and requesting the base once.
        word.tap()
        expect(word).to_have_attribute("aria-expanded","true")
        expect(page.locator(".senses")).to_contain_text("base verb",timeout=10000)
        assert len(bases)==1


@pytest.mark.parametrize("scope",["","phone/"])
def test_reopened_definition_shares_pending_letter_and_finishes_p319(browser,site_url,scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True,service_workers="block") as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=his")
        expect(page.locator("#status strong")).to_have_text("his",timeout=60000)
        held=[];bases=[]
        page.route("**/data/definitions/i.json",lambda route:held.append(route))
        def record_base(route):
            bases.append(route.request.url);route.continue_()
        page.route("**/data/definitions/b.json",record_base)
        word=page.locator('#results .w[data-w="is"]')
        word.tap()
        expect(word).to_have_attribute("aria-expanded","true")
        for _ in range(20):
            if held:break
            page.wait_for_timeout(50)
        assert len(held)==1
        word.tap()
        expect(word).to_have_attribute("aria-expanded","false")
        word.tap()
        expect(word).to_have_attribute("aria-expanded","true")
        assert len(held)==1
        held[0].continue_()
        expect(page.locator(".senses")).to_have_count(1)
        expect(page.locator(".senses")).to_contain_text("base verb")
        assert len(held)==1 and len(bases)==1


def test_phone_end_rhyme_slider_cutoffs_match_wide_oracle_p322(browser,site_url):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page();page.goto(site_url+"phone/?w=river")
        expect(page.locator("#status strong")).to_have_text("river",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        result=page.evaluate('''async()=>{
          const cases=[["river",{},[15,16,17,18]],["read",{accent:"Flap"},[51,52,53,59,60]]];
          const errors=[];
          for(const [word,options,ranges] of cases){
            const opts={...options,focus:"End rhyme",kind:"Words",mode:"Rhymes only"};
            const all=(await SoundSearch.run(word,{...opts,range:100})).rows;
            for(const range of ranges){
              const expected=new Map(all.filter(x=>x.strength>=100-range).map(x=>[x.word,x.strength]));
              const actual=new Map((await SoundSearch.run(word,{...opts,range})).rows.map(x=>[x.word,x.strength]));
              if(expected.size!==actual.size||[...expected].some(([w,s])=>actual.get(w)!==s))
                errors.push({word,range,expected:expected.size,actual:actual.size});
            }
          }
          return errors;
        }''')
        assert result==[]


@pytest.mark.parametrize("scope",["","phone/"])
def test_rhyme_flexibility_explains_non_end_focus_and_preserves_value_p322(browser,site_url,scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        control=page.locator("#range")
        control.fill("17")
        page.locator("#filters summary").tap()
        page.select_option("#focusSound","Vowel echoes")
        expect(control).to_be_disabled()
        expect(page.locator("#rangeHelp")).to_contain_text("End rhyme")
        expect(control).to_have_value("17")
        page.reload()
        expect(page.locator("#focusSound")).to_have_value("Vowel echoes")
        expect(control).to_be_disabled()
        expect(control).to_have_value("17")
        if not page.locator("#filters").evaluate("e=>e.open"):page.locator("#filters summary").tap()
        page.select_option("#focusSound","Assonance")
        page.fill("#start","zzzzzzzz")
        page.press("#start","Tab")
        expect(page.locator("#results")).to_contain_text("Try another sound focus or reset filters")
        expect(control).to_be_disabled()
        page.fill("#start","")
        page.press("#start","Tab")
        page.select_option("#focusSound","End rhyme")
        expect(control).to_be_enabled()
        expect(control).to_have_value("17")
        expect(page.locator("#rangeHelp")).to_be_hidden()
        page.select_option("#mode","Related words only")
        expect(control).to_be_disabled()
        expect(page.locator("#rangeHelp")).to_contain_text("Related words only")


@pytest.mark.parametrize("scope",["","phone/"])
def test_lyric_alternative_labels_follow_selected_pronunciation_p323(browser,site_url,scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page();page.goto(site_url+scope+"#pad")
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        verse="I project"
        page.locator("#pad").fill(verse)
        expect(page.locator("#padReadings")).to_be_visible(timeout=10000)
        page.locator("#swapWords summary").tap()
        page.select_option("#swapPick","project")
        design=page.locator("#swapResults .banktxt").filter(has_text=re.compile(r"^design ·"))
        expect(design).to_contain_text("2 syll.")
        context.set_offline(True)
        expect(design).not_to_contain_text("same stress")
        page.locator("#padReadings summary").tap()
        page.select_option("#readingLine","0")
        page.select_option("#readingWord","1")
        page.select_option("#readingSound",value='{"norm":"project","phones":"P R AH0 JH EH1 K T"}')
        expect(page.locator("#readingCount")).to_contain_text("1 chosen")
        expect(design).to_contain_text("same stress")
        expect(page.locator("#swapResults")).to_contain_text("Chosen pronunciation")
        expect(page.locator("#pad")).to_have_value(verse)
        # The unchanged first line retains the selected reading, the new
        # occurrence defaults to the other pronunciation.
        mixed=verse+"\nThat project"
        page.locator("#pad").fill(mixed)
        expect(page.locator("#swapResults")).to_contain_text("different pronunciations")
        expect(design).not_to_contain_text("same stress")
        expect(page.locator("#pad")).to_have_value(mixed)


@pytest.mark.parametrize("scope",["","phone/"])
def test_lyric_alternatives_clear_while_new_analysis_pending_p323(browser,site_url,scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page();page.goto(site_url+scope+"#pad")
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        page.locator("#pad").fill("project")
        expect(page.locator("#swapPick")).to_have_value("project")
        page.locator("#swapWords summary").tap()
        expect(page.locator("#swapResults")).to_contain_text("design")
        page.evaluate('''()=>{
          const real=window.fetch;
          window.fetch=(url,options)=>{
            if(String(url).includes("api/analyze")&&options?.method==="POST"&&
               JSON.parse(options.body).text==="remember"){
              return new Promise(resolve=>window.releaseNewAnalysis=()=>resolve(real(url,options)));
            }
            return real(url,options);
          };
        }''')
        page.locator("#pad").fill("remember")
        expect(page.locator("#swapResults")).to_contain_text("Updating lyric alternatives")
        expect(page.locator("#swapResults")).not_to_contain_text("design")
        page.wait_for_function("typeof window.releaseNewAnalysis==='function'")
        page.evaluate("window.releaseNewAnalysis()")
        expect(page.locator("#swapPick")).to_have_value("remember")
        expect(page.locator("#swapResults")).to_contain_text("WordNet")
        expect(page.locator("#swapResults")).not_to_contain_text("design")
        expect(page.locator("#pad")).to_have_value("remember")


@pytest.mark.parametrize("scope",["","phone/"])
def test_obsolete_initial_personal_search_stops_before_engine_work_p324(browser,site_url,scope):
    key="phone-sound-sheet-1" if scope else "sound-sheet-1"
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True,service_workers="block") as context:
        page=context.new_page()
        page.add_init_script(f'''localStorage.setItem({json.dumps(key)}, JSON.stringify({{query:"night",filters:{{kind:"My lyric lines",mode:"Rhymes only"}},expanded:[],index:32}}));''')
        held=[]
        page.route("**/data/words-0.json",lambda route:held.append(route))
        page.goto(site_url+scope+"?w=night",wait_until="domcontentloaded")
        expect(page.locator("#kind")).to_have_value("My lyric lines")
        expect(page.locator("#status")).to_have_attribute("data-state","loading")
        page.wait_for_function("!!window.SoundSearch")
        page.evaluate('''()=>{
          const old=SoundSearch.run;
          window.personalCalls=[];
          SoundSearch.run=(word,opt)=>{personalCalls.push({word,lyrics:opt.lyrics});return old(word,opt)};
        }''')
        for _ in range(30):
            if held:break
            page.wait_for_timeout(50)
        assert len(held)==1
        page.tap("#t-pad")
        page.fill("#pad","new light")
        expect(page.locator("#pad")).to_have_value("new light")
        held[0].continue_()
        page.evaluate("window.RHYME_READY")
        expect(page.locator("#padLines")).to_contain_text("light",timeout=10000)
        assert page.evaluate("personalCalls")==[],"Obsolete suspended search performed unnecessary engine work"
        page.tap("#t-rhymes")
        expect(page.locator("#status strong")).to_have_text("night",timeout=10000)
        expect(page.locator("#results")).to_contain_text("new light")
        assert page.evaluate("personalCalls")==[{"word":"night","lyrics":"new light"}]


@pytest.mark.parametrize("scope",["","phone/"])
def test_reviewed_function_word_pos_and_name_filter_p326(browser,site_url,scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=love")
        expect(page.locator("#status strong")).to_have_text("love",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        assert page.locator("#pos option[value=prep]").text_content()=="Preposition"
        assert page.locator("#pos option[value=conj]").text_content()=="Conjunction"
        result=page.evaluate('''async ()=>{
          const {W,verifiedResultWord}=soundData(),base={kind:"Words",range:100,focus:"End rhyme",mode:"Rhymes only"};
          const tags={into:"prep",of:"prep",although:"conj","non-fat":"adj","great-circle":"adj","number-one":"adj"};
          for(const [w,pos] of Object.entries(tags)){
            const entry=W.info.get(w),review=W.lex.reviewedWords.get(w);
            if(!verifiedResultWord(w)||entry.pos.join()!==pos||!review?.url||!review.meaning)throw Error(w);
          }
          for(const [q,pos,w] of [["love","prep","of"],["go","conj","although"]]){
            const filtered=await SoundSearch.run(q,{...base,pos});
            if(!filtered.rows.some(x=>x.word===w)||filtered.rows.some(x=>!x.record.pos.includes(pos)))throw Error(q+" filter");
            const res=await fetch("api/rhymes?word="+q+"&pos="+pos);
            if(!res.ok)throw Error("shim "+res.status);
          }
          for(const names of [false,true]){
            const r=await SoundSearch.run("didgeridoo",{...base,names});
            if(r.rows.some(x=>x.word==="true-view")!==names)throw Error("name opt-in");
          }
          return true;
        }''')
        assert result
        # Exercise the real filter UI and expandable offline definition, not just engine options.
        page.locator("#filters summary").tap()
        page.locator("#pos").select_option("prep")
        expect(page.locator("#results .w[data-w=of]")).to_be_visible(timeout=30000)
        page.locator("#results .w[data-w=of]").tap()
        expect(page.locator(".info")).to_contain_text("preposition",timeout=10000)
        expect(page.locator(".info")).to_contain_text("Connects a noun",timeout=10000)


@pytest.mark.parametrize("scope",["","phone/"])
def test_grammatical_filter_coverage_and_disclosure_p327(browser,site_url,scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=hand")
        expect(page.locator("#status strong")).to_have_text("hand",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        page.locator("#filters summary").tap()
        expect(page.locator("#posCoverage")).to_be_visible()
        expect(page.locator("#posCoverage")).to_contain_text("not every possible word or sense")
        expect(page.locator("#pos")).to_have_attribute("aria-describedby","posCoverage")
        page.locator("#pos").select_option("conj")
        expect(page.locator("#results .w[data-w=and]")).to_be_visible(timeout=30000)
        assert page.evaluate('''async ()=>{
          const {W,verifiedResultWord}=soundData();
          const prep=["with","without","from","during","against","among","upon","since","until"];
          const conj=["and","because","if","unless","whether","nor","whereas","since","until"];
          for(const [tag,words] of [["prep",prep],["conj",conj]])for(const word of words){
            if(!W.info.get(word).pos.includes(tag)||!verifiedResultWord(word))throw Error(word);
          }
          const base={kind:"Words",range:100,focus:"End rhyme",mode:"Rhymes only"};
          for(const [q,pos,w] of [["drum","prep","from"],["doubt","prep","without"],["weather","conj","whether"],["door","conj","nor"]]){
            const r=await SoundSearch.run(q,{...base,pos});
            if(!r.rows.some(x=>x.word===w)||r.rows.some(x=>!x.record.pos.includes(pos)))throw Error(q);
          }
          return true;
        }''')


@pytest.mark.parametrize("scope",["","phone/"])
def test_mixed_grammatical_senses_preserved_p328(browser,site_url,scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=mile")
        expect(page.locator("#status strong")).to_have_text("mile",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        page.locator("#filters summary").tap()
        page.locator("#pos").select_option("conj")
        hit=page.locator("#results .w[data-w=while]")
        expect(hit).to_be_visible(timeout=30000)
        hit.tap()
        expect(page.locator(".info")).to_contain_text("noun")
        expect(page.locator(".info")).to_contain_text("conjunction")
        expect(page.locator(".info")).to_contain_text("As a conjunction")
        # Definitions are optional offline data, not part of a cold core pack.
        # Verify the actual retry, then the cached noun sense on reopening.
        expect(page.locator(".additional-senses")).to_contain_text("WordNet unavailable",timeout=10000)
        context.set_offline(False)
        page.locator(".additional-senses").get_by_role("button",name="Retry definition").tap()
        expect(page.locator(".additional-senses")).to_contain_text("noun",timeout=10000)
        expect(page.locator(".additional-senses")).to_contain_text("period",timeout=10000)
        context.set_offline(True)
        hit.tap()
        hit.tap()
        expect(page.locator(".additional-senses")).to_contain_text("period",timeout=10000)
        assert page.evaluate('''async ()=>{
          const base={kind:"Words",range:100,focus:"End rhyme",mode:"Rhymes only"};
          for(const [q,w,tags] of [["mile","while",["n","conj"]],["door","before",["adv","prep","conj"]],["clear","near",["v","prep"]]]){
            for(const pos of tags){
              const r=await SoundSearch.run(q,{...base,pos});
              if(!r.rows.some(x=>x.word===w)||r.rows.some(x=>!x.record.pos.includes(pos)))throw Error(q+" "+pos);
            }
          }
          return true;
        }''')


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_phrase_weak_final_vowel_bucket_p338(browser, site_url, scope):
    """Weak final vowel change needs first-vowel/cadence retrieval, not just the last vowel."""
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=reader")
        expect(page.locator("#status strong")).to_have_text("reader",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        result=page.evaluate("""async ()=>{
            const cases=[
              ["reader","be fearful when others are greedy"],
              ["diner","all the tea in china"],
              ["greener","tell it to sweeney"],
              ["doesn't","buzz in"],
              ["cabana","crescent spanner"],
              ["pearler","bright and early"]
            ];
            for(const [q,phrase] of cases){
              for(const range of [0,15,16,24]){
                const r=await SoundSearch.run(q,{range,kind:"Phrases"});
                const found=r.rows.find(x=>x.word===phrase);
                if(range<16?!!found:(!found||found.strength!==84||found.type!=="Weak vowel shift"))
                  throw Error(q+" / "+phrase+" / flexibility "+range);
              }
              const words=await SoundSearch.run(q,{range:24,kind:"Words"});
              if(words.rows.some(x=>x.word===phrase))throw Error("Phrase leaked into words");
            }
            return true;
        }""")
        assert result


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_lexical_rank_policy_p339(browser, site_url, scope):
    """Phone and primary retain clipped forms but apply the same transparent score costs."""
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=megabits")
        expect(page.locator("#status strong")).to_have_text("megabits",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        assert page.evaluate("""async ()=>{
          const checks=[
            ["megabits","Assonance","texas'",70,"Short or clipped form",-10],
            ["davises","Consonance","services'",64,"Short or clipped form",-10],
            ["uplifts","Assonance","nothing",70,"Common function word",0],
            ["uplifts","Assonance","something",70,"Common function word",0],
            ["tribune","Assonance","into",70,"Common function word",0],
            ["thundershower","Vowel echoes","our",48,"Common function word",-6]
          ];
          for(const [q,focus,w,strength,label,cost] of checks){
            const result=await SoundSearch.run(q,{range:100,focus});
            const row=result.rows.find(x=>x.word===w);
            if(!row||row.strength!==strength)throw Error(q+" missing/misclassified "+w);
            const terms=SoundSearch.ranking(row);
            const value=terms.find(x=>x[0]===label)?.[1]||0;
            if(value!==cost||Math.abs(terms.reduce((s,x)=>s+x[1],0)-row.score)>1e-8)
              throw Error(q+" score "+w+" "+JSON.stringify(terms));
          }
          return true;
        }""")


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("draft", [
    "[Verse]\nI read the night, I ain't letting go\nXylovance—café, ain't no easy flow",
    "[Chorus]\nI’m still readin’ what the hell I wrote\nKept my damn slang—don't clean my quote",
    "[Bridge]\nI read and wait; spoken names stay true\ncafé, yo-yo, O’Neill, unmeasured qzvxn too",
])
def test_authored_vocabulary_roundtrip_p345(browser, site_url, scope, draft):
    """Opt-in phonetic/suggestion settings cannot silently normalize authored words."""
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True,accept_downloads=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        context.set_offline(True)
        page.locator("#t-pad").tap()
        pad=page.locator("#pad")
        pad.fill(draft)
        expect(page.locator("#padLines")).not_to_be_empty(timeout=30000)
        page.locator("#padPlan").fill("AABB")
        page.locator("#padReadings summary").tap()
        expect(page.locator("#readingSound option").first).to_be_attached(timeout=30000)
        options=page.locator("#readingSound option").count()
        assert options>=2
        page.locator("#readingSound").select_option(index=1)
        expect(pad).to_have_value(draft)
        page.locator("#versions summary").tap()
        page.locator("#snapshot").tap()
        expect(page.locator("#versions [role=status]")).to_have_text("Version saved.")
        page.locator("#t-rhymes").tap()
        page.locator("#filters summary").tap()
        page.locator("#clean").check()
        page.select_option("#accent","Rap")
        page.select_option("#kind","My lyric lines")
        # The synthetic draft has no forget-ending personal line. A completed
        # empty search is intentional; verify the actual settled state and
        # query instead of mistaking absence of a rhyme for a failed action.
        expect(page.locator("#status")).to_have_attribute("data-state","empty",timeout=20000)
        expect(page.locator("#status strong")).to_have_text("forget")
        page.locator("#t-line").tap()
        page.locator("#prevLine").fill(draft.split("\n")[1])
        page.locator("#curLine").fill("Still writing my own")
        page.locator("#lineGo").tap()
        expect(page.locator("#lineOut")).not_to_be_empty(timeout=60000)
        page.locator("#t-pad").tap()
        expect(pad).to_have_value(draft)
        for button in ("#padDownload","#padSunoDl"):
            with page.expect_download() as dl:
                page.locator(button).tap()
            assert dl.value.path().read_bytes()==draft.encode("utf-8")
        page.reload()
        expect(pad).to_have_value(draft,timeout=60000)
        assert pad.input_value().encode("utf-8")==draft.encode("utf-8")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_batched_result_markup_and_deep_detail_restoration_p349(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":780},has_touch=True) as ctx:
        page=ctx.new_page()
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(site_url+scope+"?w=night")
        expect(page.locator("#status strong")).to_have_text("night",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        page.tap("#filters summary")
        page.select_option("#kind","Words")
        page.locator("#range").press("End")
        expect(page.locator("#range")).to_have_value("100")
        expected=page.evaluate("""async ()=>(await SoundSearch.run('night',{kind:'Words',range:100})).rows.map(r=>[r.word,r.strength===100?'perfect':r.strength?'near':'related'])""")
        assert len(expected)>1000
        expect(page.locator("#status")).to_contain_text(f"{len(expected)} results")
        if page.locator("#filters").evaluate("e=>e.open"): page.tap("#filters summary")
        page.evaluate("""()=>{while(document.querySelector('#results .next'))document.querySelector('#results .next').click()}""")
        rows=page.evaluate("""()=>[...document.querySelectorAll('#results .rhyme-row')].map(li=>{
            const w=li.querySelector('.w'),copy=li.querySelector('.duplicate'),star=li.querySelector('.star');
            return {word:w.dataset.w,rank:li.value,tier:li.closest('.tier').dataset.tier,
                display:w.firstElementChild.firstChild.textContent,copy:copy.getAttribute('aria-label'),
                save:star.dataset.save,rankText:li.querySelector('.rhyme-rank').textContent,
                expanded:w.getAttribute('aria-expanded'),svg:copy.querySelector('svg').getAttribute('aria-hidden')};
        })""")
        assert [[r['word'],r['tier']] for r in rows]==expected
        for i,r in enumerate(rows,1):
            assert r['rank']==i and r['rankText']==str(i)
            assert r['copy']=='Copy '+r['display'] and r['save']==r['word']
            assert r['expanded']=='false' and r['svg']=='true'
        transition=next(i for i in range(1,len(rows)) if rows[i]['tier']!=rows[i-1]['tier'])
        indices=sorted({transition-1,transition,45})
        words=[rows[i]['word'] for i in indices]
        for i in indices:
            trigger=page.locator('#results .w').nth(i)
            trigger.tap()
            expect(trigger).to_have_attribute('aria-expanded','true')
            assert trigger.get_attribute('aria-controls')==f'rhyme-details-{i+1}'
        page.reload()
        expect(page.locator("#status strong")).to_have_text("night",timeout=60000)
        for i,word in zip(indices,words):
            trigger=page.locator('#results .w').nth(i)
            expect(trigger).to_have_attribute('data-w',word)
            expect(trigger).to_have_attribute('aria-expanded','true')
            assert trigger.get_attribute('aria-controls')==f'rhyme-details-{i+1}'
            assert page.locator(f'#rhyme-details-{i+1}').count()==1
        assert not errors


@pytest.mark.parametrize("scope",["","phone/"])
def test_reviewed_strict_omissions_and_nonrhymes_p350(browser,site_url,scope):
    from pathlib import Path
    evidence=json.loads((Path(ROOT)/"docs/vocabulary-oracle-deltas-p350.json").read_text())
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        assert page.evaluate("""async records=>{
          const base={range:0,focus:"End rhyme",mode:"Rhymes only"};
          const f=await SoundSearch.run("forget",base),hits=new Set(f.rows.filter(r=>r.strength===100).map(r=>r.word));
          if(hits.size!==130)throw Error("Wrong strict total "+hits.size);
          const {W}=soundData();
          for(const [w,e] of Object.entries(records)){
            const record=W.info.get(w),review=W.lex.reviewedWords.get(w);
            if(record.conf!=="dict"||!review?.url||!review?.meaning||JSON.stringify(record.prons.map(p=>p.join(" ")))!==JSON.stringify(e.after.prons))
              throw Error("Unverified entry "+w);
            const exact=!["terete","rachet"].includes(w),reverse=await SoundSearch.run(w,base);
            if(hits.has(w)!==exact||reverse.rows.some(r=>r.word==="forget"&&r.strength===100)!==exact)
              throw Error("Incorrect strict direction "+w);
          }
          return true;
        }""",evidence["reviewed_records"])


@pytest.mark.parametrize("scope",["","phone/"])
def test_explicit_meaning_retry_keeps_keyboard_focus_p352(browser,site_url,scope):
    with browser.new_context(viewport={"width":320,"height":740},has_touch=True,service_workers="block") as context:
        page=context.new_page()
        held=[]
        page.route("https://en.wiktionary.org/api/rest_v1/page/definition/**",lambda route:held.append(route))
        page.goto(site_url+scope+"?w=fresh")
        expect(page.locator("#status strong")).to_have_text("fresh",timeout=60000)
        trigger=page.locator('#results [data-w="sesh"]')
        expect(trigger).to_be_visible()
        trigger.press("Enter")
        box=trigger.locator("..").locator(".senses")
        button=box.get_by_role("button",name="Look up on Wiktionary")
        expect(button).to_be_visible()
        button.focus()
        button.press("Enter")
        expect(box).to_contain_text("Looking up the meaning")
        page.wait_for_timeout(150)
        assert len(held)==1
        # A request still progressing must not throw away the user's focus.
        expect(button).to_be_focused(timeout=1000)
        expect(button).to_have_attribute("aria-disabled","true")
        button.press("Enter")
        page.wait_for_timeout(100)
        assert len(held)==1
        held[0].fulfill(status=503,headers={"access-control-allow-origin":"*"})
        retry=box.get_by_role("button",name="Retry Wiktionary lookup")
        expect(retry).to_be_focused()
        expect(retry).not_to_have_attribute("aria-disabled","true")
        live=box.locator('[aria-live="polite"]').last
        expect(live).to_contain_text("Online dictionary unavailable")
        # Inspect Chromium's actual accessibility tree, not only DOM attributes.
        ax=context.new_cdp_session(page)
        ax.send("Accessibility.enable")
        root=ax.send("DOM.getDocument")["root"]["nodeId"]
        node=ax.send("DOM.querySelector",{"nodeId":root,"selector":'#results .senses [aria-live="polite"]'})["nodeId"]
        ax_nodes=ax.send("Accessibility.getPartialAXTree",{"nodeId":node,"fetchRelatives":False})["nodes"]
        assert any(prop["name"]=="live" and prop["value"]["value"]=="polite" for n in ax_nodes for prop in n.get("properties",[]))
        ax.detach()
        retry.press("Enter")
        expect(live).to_contain_text("Looking up the meaning")
        expect(retry).to_be_focused()
        page.wait_for_timeout(150)
        assert len(held)==2
        # User intentionally leaves the control; success must not steal focus.
        page.locator("#q").focus()
        held[1].fulfill(status=200,headers={"access-control-allow-origin":"*"},json={"en":[{"language":"English","partOfSpeech":"Noun","definitions":[{"definition":"A mocked public meaning."}]}]})
        expect(live).to_contain_text("A mocked public meaning.")
        expect(page.locator("#q")).to_be_focused()
        expect(box.get_by_role("button",name="Look up on Wiktionary")).to_be_visible()
        assert len(held)==2 and all(r.request.url.endswith("/sesh") for r in held)


@pytest.mark.parametrize("scope",["","phone/"])
def test_manual_review_name_only_leaks_p354(browser,site_url,engine,scope):
    names={"bernadette","juliette","antoinette","pinochet","deseret","henriette","nicolette","violette","mariette","nicolet","hilton-head"}
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.locator("#t-line").tap()
        page.locator("#prevLine").fill("I cannot forget")
        page.locator("#curLine").fill("I still")
        page.locator("#lineGo").tap()
        expect(page.locator("#lineOut [data-w]")).not_to_have_count(0,timeout=60000)
        def words():return set(page.locator("#lineOut [data-w]").evaluate_all("els=>els.map(e=>e.dataset.w)"))
        assert not page.locator("#lineNames").is_checked()
        assert not names&words(),names&words()
        assert {"cigarette","silhouette","clarinet","minaret"}<=words()
        page.locator("#lineNames").check()
        expect(page.locator('#lineOut [data-w="bernadette"]')).to_be_visible(timeout=60000)
        assert names<=words(),names-words()
        page.locator("#lineNames").uncheck()
        expect(page.locator('#lineOut [data-w="bernadette"]')).to_have_count(0,timeout=60000)
        assert not names&words()
        assert page.locator("#prevLine").input_value()=="I cannot forget"
        assert page.locator("#curLine").input_value()=="I still"
        for enabled in (False,True):
            result=page.evaluate("""async enabled=>{
                const r=await fetch('api/line?'+new URLSearchParams({prev:"I cannot forget",line:"I still",names:enabled?'1':'0',limit:'60'}));
                if(!r.ok)throw Error("HTTP "+r.status);
                return r.json();
            }""",enabled)
            assert result==engine.line_help("I cannot forget","I still",include_names=enabled,limit=60)
        assert page.evaluate("""async names=>{
            const {W}=soundData();
            if(!names.every(w=>W.lex.caseOnly.has(w)))return false;
            const base={range:0,kind:"Words"};
            const a=await SoundSearch.run("forget",base),b=await SoundSearch.run("forget",{...base,names:true});
            return !a.rows.some(r=>names.includes(r.word))&&names.filter(w=>w!=="hilton-head").every(w=>b.rows.some(r=>r.word===w&&r.strength===100));
        }""",sorted(names))


@pytest.mark.parametrize("scope",["","phone/"])
@pytest.mark.parametrize("width,scale",[(320,100),(320,130),(360,130),(412,100)])
def test_narrow_pad_full_ending_labels_p355(browser,site_url,scope,width,scale):
    with browser.new_context(viewport={"width":width,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.locator("#t-pad").tap()
        page.eval_on_selector("html","(el,scale)=>el.style.fontSize=scale+'%'",scale)
        draft="[Verse]\nI remember the night\nI live with regret\nI still seek the light\nI cannot forget\nI answer uncharacteristically"
        page.locator("#pad").fill(draft)
        expect(page.locator("#padLines .endw")).to_have_text(["night","regret","light","forget","uncharacteristically"],timeout=60000)
        measured=page.evaluate("""()=>{
          const p=document.querySelector('#padLines'),row=p.getBoundingClientRect();
          return {overflow:document.documentElement.scrollWidth>innerWidth,
            rows:[...p.querySelectorAll('li:has(.endw)')].map(li=>{
              const b=li.querySelector('.endw'),r=b.getBoundingClientRect(),l=li.getBoundingClientRect();
              const range=document.createRange();range.selectNodeContents(b);
              const fits=[...range.getClientRects()].every(t=>t.left>=r.left-1&&t.right<=r.right+1&&t.top>=l.top-1&&t.bottom<=l.bottom+1);
              return {word:b.textContent,width:r.width,height:r.height,full:fits&&b.scrollWidth<=b.clientWidth+1&&b.scrollHeight<=b.clientHeight+1,within:r.left>=row.left-1&&r.right<=row.right+1};
            })};
        }""")
        assert not measured['overflow']
        assert all(r['full'] and r['within'] and r['height']>=48-1/1024 and r['width']>=48-1/1024 for r in measured['rows']),measured
        page.locator('#padLines .endw[data-w="regret"]').tap()
        expect(page.locator("#status strong")).to_have_text("regret",timeout=60000)
        page.locator("#t-pad").tap()
        expect(page.locator("#pad")).to_have_value(draft)


@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("width", [320, 360])
def test_diagnostics_and_status_reachable_with_long_results_p356(browser, site_url, scope, width):
    with browser.new_context(viewport={"width":width,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=night")
        expect(page.locator("#status strong")).to_have_text("night",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        words=page.locator("#results .star").evaluate_all("a=>a.slice(0,10).map(e=>[e.dataset.save,e.dataset.kind])")
        page.evaluate("async words=>{for(const [w,k] of words)await bankToggle(w,k)}",words)
        expect(page.locator("#bankCount")).to_have_text("10")
        page.evaluate("window.__p356Panel=document.querySelector('#devicePanel')")
        page.locator("#t-pad").tap();expect(page.locator("main > #devicePanel:last-child")).to_have_count(1)
        draft="I remember the night\nI still seek the light"
        page.locator("#pad").fill(draft)
        page.locator("#t-rhymes").tap();expect(page.locator("#tab-rhymes #rangeHelp + #devicePanel")).to_have_count(1)
        page.locator("#t-rhymes").focus();page.keyboard.press("Tab")
        expect(page.locator("#q")).to_be_focused()
        assert page.evaluate("window.__p356Panel===document.querySelector('#devicePanel')")
        page.locator("#q").fill("a");page.locator("#go").tap()
        expect(page.locator("#status strong")).to_have_text("a",timeout=60000)
        page.evaluate("scrollTo({top:0,behavior:'instant'})")
        summary=page.locator("#devicePanel summary")
        def in_view(el):
            return el.evaluate("e=>{const r=e.getBoundingClientRect();return r.top>=-1&&r.bottom<=innerHeight+1}")
        assert in_view(summary),"Diagnostics are below long automatic results"
        summary.tap()
        expect(page.locator("#devicePanel")).to_have_js_property("open",True)
        expect(page.locator("#packState")).not_to_have_text("",timeout=30000)
        assert in_view(summary),"Opening diagnostics scrolled away from its disclosure"
        assert page.locator("#pack").is_enabled(), "Opening the panel must not start a download"
        page.locator("#diagnose").tap()
        expect(page.locator("#devicePanel pre")).to_be_visible()
        report=json.loads(page.locator("#devicePanel pre").inner_text())
        assert report["online"] is False and "errors" in report and "searchToRowsMs" in report
        summary.tap()
        expect(page.locator("#devicePanel")).to_have_js_property("open",False)
        page.evaluate("scrollTo({top:0,behavior:'instant'})")
        page.locator("#bankBox summary").tap()
        expect(page.locator("#bankBox")).to_have_js_property("open",True)
        page.locator("#q").fill("qzxvbnmlk");page.locator("#go").tap()
        expect(page.locator("#status")).to_contain_text("Unknown words",timeout=60000)
        assert in_view(page.locator("#status")), "An open word bank obscures search feedback"
        expect(page.locator("#bankBox")).to_have_js_property("open",True)
        assert page.locator("#bankList .bank-search").count()==10
        page.locator("#q").fill("night");page.locator("#go").tap()
        expect(page.locator("#status strong")).to_have_text("night",timeout=60000)
        page.locator("#t-pad").tap();expect(page.locator("#pad")).to_have_value(draft)
        expect(page.locator("main > #devicePanel:last-child")).to_have_count(1)
        page.locator("#t-line").tap();expect(page.locator("main > #devicePanel:last-child")).to_have_count(1)
        assert page.evaluate("window.__p356Panel===document.querySelector('#devicePanel')")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_optional_dropped_final_reading_keeps_label_and_rank_p358(browser, site_url, scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=don't")
        expect(page.locator("#status strong")).to_have_text("don't",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        evidence=page.evaluate("""async()=>{
          const opts={kind:"Words",range:0}, all=await SoundSearch.run("don't",opts);
          const short=all.variants.findIndex(p=>p.at(-1)==="N"),full=all.variants.findIndex(p=>p.at(-1)==="T");
          const selected=await SoundSearch.run("don't",{...opts,pron:String(short)});
          const complete=await SoundSearch.run("don't",{...opts,pron:String(full)});
          const own=all.rows.find(x=>x.word==="own"),wont=all.rows.find(x=>x.word==="won't"),explicit=selected.rows.find(x=>x.word==="own");
          const summary=x=>({word:x.word,score:x.score,strength:x.strength,dropped:x.dropped||"",raw:x.raw,
            query:x.adjustedQuery,rank:SoundSearch.ranking(x)});
          return {variants:all.variants,own:summary(own),wont:summary(wont),explicit:summary(explicit),
            ownRank:all.rows.indexOf(own),wontRank:all.rows.indexOf(wont),
            completeContainsOwn:complete.rows.some(x=>x.word==="own")};
        }""")
        assert evidence["variants"]==[["D","OW1","N","T"],["D","OW1","N"]]
        assert evidence["own"]["strength"]==evidence["explicit"]["strength"]==100
        assert evidence["own"]["dropped"]=="T"
        assert ["Dropped final consonant",-3] in evidence["own"]["rank"]
        assert evidence["explicit"]["dropped"]=="" and abs(evidence["explicit"]["score"]-evidence["own"]["score"]-3)<1e-8
        assert not any(n=="Dropped final consonant" for n,v in evidence["explicit"]["rank"])
        assert evidence["wont"]["dropped"]=="" and evidence["wontRank"]<evidence["ownRank"]
        assert not evidence["completeContainsOwn"]
        for row in ("own","explicit","wont"):
            assert abs(sum(n for _,n in evidence[row]["rank"])-evidence[row]["score"])<1e-8
        word=page.locator('#results .w[data-w="own"]').first
        expect(word).to_be_visible(timeout=60000)
        word.tap()
        info=word.locator("..").locator(".info")
        expect(info).to_contain_text("Uses a reading of your search without the final T sound.")
        expect(info.locator("details").filter(has_text="How this ranks")).to_contain_text("Dropped final consonant")
        assert not page.evaluate("document.documentElement.scrollWidth>innerWidth")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_unknown_opening_avoids_unneeded_phrase_failure_p359(browser, site_url, scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True,service_workers="block") as ctx:
        page=ctx.new_page();attempts=[]
        def unavailable(route):
            attempts.append(route.request.url);route.fulfill(status=503,body="Temporarily unavailable")
        page.route("**/data/expressions.json",unavailable)
        page.goto(site_url+scope)
        page.evaluate("RHYME_READY")
        page.wait_for_function("document.querySelector('#focusSound')!==null")
        assert len(attempts)==1  # background startup attempt, not a search dependency
        cases=page.evaluate("""async()=>{
          const out=[];
          for(const focus of ["Beginning","Opening vowel","First syllable","Alliteration"]){
            for(const kind of ["All","Phrases"]){
              const r=await SoundSearch.run("qxzqzq cat",{focus,kind,range:46});
              out.push({focus,kind,openingMissing:r.openingMissing,phraseError:r.phraseError,missing:r.missing,count:r.rows.length});
            }
          }return out;
        }""")
        assert all(r["openingMissing"] and not r["phraseError"] and r["missing"]==["qxzqzq"] and r["count"]==0 for r in cases),cases
        assert len(attempts)==1,"Impossible opening must not retry phrase files"
        combined=page.evaluate("""async()=>{
          const r=await SoundSearch.run("qxzqzq cat",{focus:"First syllable",kind:"All",range:46,mode:"Rhymes and related words"});
          return {openingMissing:r.openingMissing,phraseError:r.phraseError,offline:!!r.offline,
            related:r.rows.filter(x=>!x.strength).map(x=>x.word),sound:r.rows.filter(x=>x.strength).length};
        }""")
        assert combined["openingMissing"] and not combined["phraseError"] and not combined["offline"]
        assert combined["related"] and combined["sound"]==0 and len(attempts)==1
        page.locator("#filters summary").tap()
        page.select_option("#focusSound","First syllable")
        page.locator("#q").fill("qxzqzq cat");page.locator("#q").press("Enter")
        expect(page.locator("#status")).to_contain_text("Unknown words: qxzqzq",timeout=60000)
        expect(page.locator("#empty")).to_contain_text("first word")
        expect(page.locator("#status")).not_to_contain_text("Phrases unavailable")
        expect(page.get_by_role("button",name="Retry search")).to_have_count(0)
        assert len(attempts)==1
        # The real dependency is still checked for a valid explicit reading.
        page.unroute("**/data/expressions.json")
        result=page.evaluate("""async()=>{
          const opts={focus:"First syllable",kind:"All",readAs:"cat night",range:46};
          const first=await SoundSearch.run("qxzqzq cat",opts);
          const recovered=first.phraseError?await SoundSearch.run("qxzqzq cat",opts):first;
          return {rows:recovered.rows.map(x=>x.word),phraseError:recovered.phraseError,openingMissing:recovered.openingMissing};
        }""")
        assert not result["phraseError"] and not result["openingMissing"] and "cattle" in result["rows"]
        assert page.locator("#q").input_value()=="qxzqzq cat"


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_vowelless_and_single_vowel_modes_avoid_phrase_retry_p360(browser, site_url, scope):
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True,service_workers="block") as ctx:
        page=ctx.new_page();attempts=[]
        def unavailable(route):
            attempts.append(route.request.url);route.fulfill(status=503,body="Temporarily unavailable")
        page.route("**/data/expressions.json",unavailable)
        page.goto(site_url+scope);page.evaluate("RHYME_READY")
        assert len(attempts)==1
        cases=page.evaluate("""async()=>{
          const out=[];
          for(const [q,focus,pron] of [["hm","Assonance",""],["shh","Assonance",""],["cat","Vowel echoes",""],["night","Vowel echoes",""],["fire","Vowel echoes","1"]]){
            const r=await SoundSearch.run(q,{focus,pron,kind:"All",range:46});
            out.push({q,focus,pron,phraseError:r.phraseError,count:r.rows.length,missing:r.missing});
          }return out;
        }""")
        assert all(not r["phraseError"] and not r["count"] and not r["missing"] for r in cases),cases
        assert len(attempts)==1
        combined=page.evaluate("""async()=>{
          const r=await SoundSearch.run("cat",{focus:"Vowel echoes",kind:"All",range:46,mode:"Rhymes and related words"});
          return {phraseError:r.phraseError,related:r.rows.filter(x=>!x.strength).length,sound:r.rows.filter(x=>x.strength).length,offline:!!r.offline};
        }""")
        assert not combined["phraseError"] and not combined["offline"] and combined["related"]>0 and not combined["sound"] and len(attempts)==1
        page.locator("#filters summary").tap()
        page.select_option("#focusSound","Assonance")
        page.locator("#q").fill("hm");page.locator("#q").press("Enter")
        expect(page.locator("#status")).to_contain_text("No vowel in this reading")
        expect(page.locator("#status")).not_to_contain_text("Phrases unavailable")
        expect(page.get_by_role("button",name="Retry search")).to_have_count(0)
        assert len(attempts)==1
        # An eligible alternate reading and two-vowel query still use the real phrase dependency.
        eligible=page.evaluate("""async()=>{
          const r=await SoundSearch.run("fire",{focus:"Vowel echoes",kind:"All",range:46});
          const words=await SoundSearch.run("hmm",{focus:"Assonance",kind:"Words",range:46});
          return {phraseError:r.phraseError,echo:r.rows.length,assonance:words.rows.length};
        }""")
        assert eligible["phraseError"] and eligible["echo"]>0 and eligible["assonance"]>0
        page.unroute("**/data/expressions.json")
        recovered=page.evaluate("""async()=>{const r=await SoundSearch.run("fire",{focus:"Vowel echoes",kind:"All",range:46});return {phraseError:r.phraseError,rows:r.rows.length}}""")
        assert not recovered["phraseError"] and recovered["rows"]>=eligible["echo"]


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_narrow_phrase_prefilter_preserves_complete_rows_p362(browser, site_url, scope):
    """The smaller candidate pool must not change any real result or evidence."""
    import hashlib
    from pathlib import Path
    cases=json.loads((Path(ROOT)/"docs/phrase-prefilter-cases-p362.json").read_text())
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        for case in cases:
            r=page.evaluate("""async c=>{
              const r=await SoundSearch.run(c.q,c.options);
              return {metadata:{variants:r.variants,last:r.last,performedLast:r.performedLast,missing:r.missing,estimated:r.estimated,informal:r.informal,openingMissing:r.openingMissing,phraseError:r.phraseError},
                rows:r.rows.map(x=>[x.word,x.strength,x.score,x.type,x.raw,x.adjustedQuery,x.adjustedWord,x.syl,x.m,x.shared,x.on,x.opening||"",!!x.regional,!!x.variant,!!x.fragment,!!x.abbreviation,!!x.vocalExpression,x.genreWord||"",x.dropped||"",x.original])};
            }""",case)
            assert len(r["rows"])==case["count"]
            data=json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True)
            assert hashlib.sha256(data.encode()).hexdigest()==case["digest"],case


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_singing_expression_prefilter_preserves_complete_rows_p363(browser, site_url, scope):
    """Sustained-vowel expressions preserve exact scores, order and reading evidence."""
    import hashlib
    from pathlib import Path
    cases=json.loads((Path(ROOT)/"docs/singing-prefilter-cases-p363.json").read_text())
    reviewed=json.loads((Path(ROOT)/"docs/singing-oracle-delta-p365.json").read_text())["formats"]["phone" if scope else "primary"]
    deltas={d["index"]:d for d in reviewed["changed"]}
    assert set(deltas)=={88}  # the source-confirmed proper names in merged cot
    reviewed_p367=json.loads((Path(ROOT)/"docs/singing-oracle-delta-p367.json").read_text())["formats"]["phone" if scope else "primary"]
    delta_p367={d["index"]:d for d in reviewed_p367["changed"]}
    assert set(delta_p367)=={88,97}
    reviewed_p369=json.loads((Path(ROOT)/"docs/singing-oracle-delta-p369.json").read_text())["formats"]["phone" if scope else "primary"]
    delta_p369={d["index"]:d for d in reviewed_p369["changed"]}
    assert set(delta_p369)=={88}
    reviewed_p370=json.loads((Path(ROOT)/"docs/singing-oracle-delta-p370.json").read_text())["formats"]["phone" if scope else "primary"]
    delta_p370={d["index"]:d for d in reviewed_p370["changed"]}
    assert set(delta_p370)=={25,84,88}
    reviewed_p371=json.loads((Path(ROOT)/"docs/singing-oracle-delta-p371.json").read_text())["formats"]["phone" if scope else "primary"]
    delta_p371={d["index"]:d for d in reviewed_p371["changed"]}
    assert set(delta_p371)=={25,84,85,88}
    reviewed_p374=json.loads((Path(ROOT)/"docs/singing-oracle-delta-p374.json").read_text())["formats"]["phone" if scope else "primary"]
    delta_p374={d["index"]:d for d in reviewed_p374["changed"]}
    assert set(delta_p374)=={85,88}
    reviewed_p377=json.loads((Path(ROOT)/"docs/singing-oracle-delta-p377.json").read_text())["formats"]["phone" if scope else "primary"]
    delta_p377={d["index"]:d for d in reviewed_p377["changed"]}
    assert set(delta_p377)=={2,88,93,100}
    reviewed_p378=json.loads((Path(ROOT)/"docs/singing-oracle-delta-p378.json").read_text())["formats"]["phone" if scope else "primary"]
    delta_p378={d["index"]:d for d in reviewed_p378["changed"]}
    assert set(delta_p378)=={88}
    reviewed_p390=json.loads((Path(ROOT)/"docs/singing-oracle-delta-p390.json").read_text())["formats"]["phone" if scope else "primary"]
    delta_p390={d["index"]:d for d in reviewed_p390["changed"]}
    assert set(delta_p390)=={97}
    reviewed_p392=json.loads((Path(ROOT)/"docs/singing-oracle-delta-p392.json").read_text())["formats"]["phone" if scope else "primary"]
    delta_p392={d["index"]:d for d in reviewed_p392["changed"]}
    assert set(delta_p392)=={2,25,84,85,88,93,100}
    reviewed_p394=json.loads((Path(ROOT)/"docs/singing-oracle-delta-p394.json").read_text())["formats"]["phone" if scope else "primary"]
    delta_p394={d["index"]:d for d in reviewed_p394["changed"]}
    assert set(delta_p394)=={2,88,93,100}
    reviewed_p400=json.loads((Path(ROOT)/"docs/singing-oracle-delta-p400.json").read_text())["formats"]["phone" if scope else "primary"]
    delta_p400={d["index"]:d for d in reviewed_p400["changed"]}
    assert set(delta_p400)=={2,25,84,88,93,100}
    reviewed_p404=json.loads((Path(ROOT)/"docs/singing-oracle-delta-p404.json").read_text())["formats"]["phone" if scope else "primary"]
    delta_p404={d["index"]:d for d in reviewed_p404["changed"]}
    assert set(delta_p404)=={25,84,88,97}
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.wait_for_function("!navigator.onLine")
        for case in cases:
            r=page.evaluate("""async c=>{
              const r=await SoundSearch.run(c.q,c.options);
              return {metadata:{variants:r.variants,last:r.last,performedLast:r.performedLast,missing:r.missing,estimated:r.estimated,informal:r.informal,openingMissing:r.openingMissing,phraseError:r.phraseError},
                rows:r.rows.map(x=>[x.word,x.strength,x.score,x.type,x.raw,x.adjustedQuery,x.adjustedWord,x.syl,x.m,x.shared,x.on,x.opening||"",!!x.regional,!!x.variant,!!x.fragment,!!x.abbreviation,!!x.vocalExpression,x.genreWord||"",x.dropped||"",x.original])};
            }""",case)
            latest=delta_p370.get(case["index"])
            newest=delta_p369.get(case["index"])
            newer=delta_p367.get(case["index"])
            delta=deltas.get(case["index"])
            current=delta_p371.get(case["index"])
            newest_review=delta_p374.get(case["index"])
            newest404=delta_p404.get(case["index"])
            if newest404:
                assert (newest404["q"],newest404["options"])==(case["q"],case["options"])
                assert len(r["rows"])==newest404["after"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest404["new_digest"]
                assert not newest404["modified"] and not newest404["removed"]
                expected_added={25:{"cashier's","premier's"},84:{"cashier's","premier's"},88:{"baseball's","report's","resort's","resorts'"},97:{"trustees'"}}
                assert {e["row"][0] for e in newest404["added"]}==expected_added[case["index"]]
                for entry in sorted(newest404["added"],key=lambda x:x["index"],reverse=True):
                    assert r["rows"].pop(entry["index"])==entry["row"]
                assert len(r["rows"])==newest404["before"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest404["old_digest"]
            newest400=delta_p400.get(case["index"])
            if newest400:
                assert (newest400["q"],newest400["options"])==(case["q"],case["options"])
                assert len(r["rows"])==newest400["after"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest400["new_digest"]
                assert not newest400["modified"] and not newest400["removed"]
                expected_added={2:{"whereby"},25:{"admins"},84:{"admins"},88:{"bake-offs","criss-cross"},93:{"whereby"},100:{"whereby"}}
                assert {e["row"][0] for e in newest400["added"]}==expected_added[case["index"]]
                for entry in sorted(newest400["added"],key=lambda x:x["index"],reverse=True):
                    assert r["rows"].pop(entry["index"])==entry["row"]
                assert len(r["rows"])==newest400["before"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest400["old_digest"]
            newest394=delta_p394.get(case["index"])
            if newest394:
                assert (newest394["q"],newest394["options"])==(case["q"],case["options"])
                assert len(r["rows"])==newest394["after"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest394["new_digest"]
                assert not newest394["modified"] and not newest394["removed"]
                assert {e["row"][0] for e in newest394["added"]}==({"dolled","dolling"} if case["index"]==88 else {"unrivalled"})
                for entry in sorted(newest394["added"],key=lambda x:x["index"],reverse=True):
                    assert r["rows"].pop(entry["index"])==entry["row"]
                assert len(r["rows"])==newest394["before"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest394["old_digest"]
            newest392=delta_p392.get(case["index"])
            if newest392:
                assert (newest392["q"],newest392["options"])==(case["q"],case["options"])
                assert len(r["rows"])==newest392["after"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest392["new_digest"]
                assert not newest392["modified"]
                expected_added={2:{"towelling"},85:{"subletting"},88:{"parcelling","modelled","marvelling","parcelled"},93:{"towelling"},100:{"towelling"}}
                expected_removed={25:{"devilled"},84:{"devilled"},88:{"metalled","towelling"}}
                assert {e["row"][0] for e in newest392["added"]}==expected_added.get(case["index"],set())
                assert {e["row"][0] for e in newest392["removed"]}==expected_removed.get(case["index"],set())
                for entry in sorted(newest392["added"],key=lambda x:x["index"],reverse=True):
                    assert r["rows"].pop(entry["index"])==entry["row"]
                for entry in sorted(newest392["removed"],key=lambda x:x["index"]):
                    r["rows"].insert(entry["index"],entry["row"])
                assert len(r["rows"])==newest392["before"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest392["old_digest"]
            newest390=delta_p390.get(case["index"])
            if newest390:
                assert (newest390["q"],newest390["options"])==(case["q"],case["options"])
                assert len(r["rows"])==newest390["after"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest390["new_digest"]
                assert not newest390["modified"] and not newest390["removed"]
                assert len(newest390["added"])==1
                entry=newest390["added"][0]
                assert entry["row"][0:2]==["shes",86] and entry["row"][4]==["SH","IY1","Z"]
                assert r["rows"][entry["index"]]==entry["row"]
                r["rows"].pop(entry["index"])
                assert len(r["rows"])==newest390["before"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest390["old_digest"]
            newest378=delta_p378.get(case["index"])
            if newest378:
                assert (newest378["q"],newest378["options"])==(case["q"],case["options"])
                assert len(r["rows"])==newest378["after"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest378["new_digest"]
                assert not newest378["modified"] and not newest378["added"]
                assert len(newest378["removed"])==1 and newest378["removed"][0]["row"][0]=="little-rock"
                e=newest378["removed"][0]
                r["rows"].insert(e["index"],e["row"])
                assert len(r["rows"])==newest378["before"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest378["old_digest"]
            newest377=delta_p377.get(case["index"])
            if newest377:
                assert (newest377["q"],newest377["options"])==(case["q"],case["options"])
                assert len(r["rows"])==newest377["after"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest377["new_digest"]
                assert not newest377["modified"] and not newest377["removed"]
                assert {e["row"][0] for e in newest377["added"]}==({"overbought","sark"} if case["index"]==88 else {"sci-fi"})
                for entry in sorted(newest377["added"],key=lambda x:x["index"],reverse=True):
                    assert r["rows"][entry["index"]]==entry["row"]
                    r["rows"].pop(entry["index"])
                assert len(r["rows"])==newest377["before"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest377["old_digest"]
            if newest_review:
                assert current is not None
                assert (newest_review["q"],newest_review["options"],newest_review["before"],newest_review["old_digest"])==(case["q"],case["options"],current["after"],current["new_digest"])
                assert len(r["rows"])==newest_review["after"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest_review["new_digest"]
                assert not newest_review["modified"] and not newest_review["removed"]
                assert {e["row"][0] for e in newest_review["added"]}=={85:{"suss","sussed"},88:{"farro","overclock","overclocked","uninstall","uninstalled"}}[case["index"]]
                for entry in sorted(newest_review["added"],key=lambda x:x["index"],reverse=True):
                    assert r["rows"][entry["index"]]==entry["row"]
                    r["rows"].pop(entry["index"])
                assert len(r["rows"])==newest_review["before"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest_review["old_digest"]
            if current:
                prior=latest or newest or newer or delta
                expected_count=prior["after"] if prior else case["count"]
                expected_digest=prior["new_digest"] if prior else case["digest"]
                assert (current["q"],current["options"],current["before"],current["old_digest"])==(case["q"],case["options"],expected_count,expected_digest)
                assert len(r["rows"])==current["after"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==current["new_digest"]
                assert not current["modified"] and not current["removed"]
                assert {e["row"][0] for e in current["added"]}=={25:{"'tis"},84:{"'tis"},85:{"'cause"},88:{"'cos","'course"}}[case["index"]]
                for entry in sorted(current["added"],key=lambda x:x["index"],reverse=True):
                    assert r["rows"][entry["index"]]==entry["row"]
                    r["rows"].pop(entry["index"])
                assert len(r["rows"])==current["before"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==current["old_digest"]
            if latest:
                prior=newest or newer or delta
                expected_count=prior["after"] if prior else case["count"]
                expected_digest=prior["new_digest"] if prior else case["digest"]
                assert (latest["q"],latest["options"],latest["before"],latest["old_digest"])==(case["q"],case["options"],expected_count,expected_digest)
                assert len(r["rows"])==latest["after"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==latest["new_digest"]
                assert not latest["modified"] and not latest["removed"]
                assert {e["row"][0] for e in latest["added"]}=={25:{"commish"},84:{"commish"},88:{"photoshopped","bake-off"}}[case["index"]]
                for entry in sorted(latest["added"],key=lambda x:x["index"],reverse=True):
                    assert r["rows"][entry["index"]]==entry["row"]
                    r["rows"].pop(entry["index"])
                assert len(r["rows"])==latest["before"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==latest["old_digest"]
            if newest:
                assert newer is not None
                assert (newest["q"],newest["options"],newest["before"],newest["old_digest"])==(case["q"],case["options"],newer["after"],newer["new_digest"])
                assert len(r["rows"])==newest["after"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest["new_digest"]
                assert not newest["modified"]
                assert {e["row"][0] for e in newest["added"]}=={"question mark"}
                assert {e["row"][0] for e in newest["removed"]}=={"question-mark"}
                for entry in sorted(newest["added"],key=lambda x:x["index"],reverse=True):
                    assert r["rows"][entry["index"]]==entry["row"]
                    r["rows"].pop(entry["index"])
                for entry in sorted(newest["removed"],key=lambda x:x["index"]):
                    assert 0<=entry["index"]<=len(r["rows"])
                    r["rows"].insert(entry["index"],entry["row"])
                assert len(r["rows"])==newest["before"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newest["old_digest"]
            if newer:
                expected_count=delta["after"] if delta else case["count"]
                expected_digest=delta["new_digest"] if delta else case["digest"]
                assert (newer["q"],newer["options"],newer["before"],newer["old_digest"])==(case["q"],case["options"],expected_count,expected_digest)
                assert len(r["rows"])==newer["after"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newer["new_digest"]
                assert not newer["modified"] and not newer["removed"]
                assert {e["row"][0] for e in newer["added"]}==({88:{"amaro"},97:{"indochinese"}}[case["index"]])
                for entry in sorted(newer["added"],key=lambda x:x["index"],reverse=True):
                    assert r["rows"][entry["index"]]==entry["row"]
                    r["rows"].pop(entry["index"])
                assert len(r["rows"])==newer["before"]
                assert hashlib.sha256(json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()).hexdigest()==newer["old_digest"]
            if delta:
                assert (delta["q"],delta["options"],delta["before"],delta["old_digest"])==(case["q"],case["options"],case["count"],case["digest"])
                assert len(r["rows"])==delta["after"]
                data=json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True)
                assert hashlib.sha256(data.encode()).hexdigest()==delta["new_digest"]
                assert not delta["added"] and not delta["modified"]
                assert {x["row"][0] for x in delta["removed"]}=={"st-thomas","thomas'"}
                assert not any(row[0] in {"st-thomas","thomas'"} for row in r["rows"])
                for entry in sorted(delta["removed"],key=lambda x:x["index"]):
                    assert 0<=entry["index"]<=len(r["rows"])
                    r["rows"].insert(entry["index"],entry["row"])
            assert len(r["rows"])==case["count"]
            data=json.dumps(r,ensure_ascii=False,separators=(",",":"),sort_keys=True)
            assert hashlib.sha256(data.encode()).hexdigest()==case["digest"],case


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_source_reviewed_new_name_and_word_quality_p365(browser,site_url,scope):
    """Real leaked names are explicit opt-ins; verified compounds retain their readings."""
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page();page.goto(site_url+scope+"?w=promise")
        expect(page.locator("#status strong")).to_have_text("promise",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");context.set_offline(True)
        page.wait_for_function("!navigator.onLine")
        page.evaluate("""async()=>{
          const cases=[
            ['deceive','I still',['abdulaziz']],
            ['tomorrow','I will never',['alvaro','gennaro','gonzalo','lazaro','navarro','ruffalo']],
            ['memory','I will never',['emory']],
            ['lost','I still',['microsoft','ivory-coast']],
            ['truth','I still',['newport-news','santa-cruz']],
            ['illusion','I still',['susan']],
            ['hope','I still',['terre-haute']],
            ['promise','I will never',["thomas'"]]
          ];
          const names=new Set([...cases.flatMap(c=>c[2]),'st-thomas']);
          for(const [q,line,need] of cases){
            const get=async on=>{const r=await fetch('api/line?'+new URLSearchParams({prev:'I remember '+q,line,names:on?'1':'0',limit:'40'}));if(!r.ok)throw Error(r.status);return r.json()};
            const a=await get(false),b=await get(true);
            const aw=Object.values(a.suggestions).flat().map(x=>x.word),bw=Object.values(b.suggestions).flat().map(x=>x.word);
            if(aw.some(w=>names.has(w))||need.some(w=>!bw.includes(w)))throw Error(q+' explicit names');
            if(q==='hope'&&(a.fits_count!==false||b.fits_count!==true||!a.suggestions.perfect.length))throw Error('Named-only fit fallback');
          }
          const find=async(q,names)=>new Map((await SoundSearch.run(q,{focus:'End rhyme',kind:'Words',range:24,names})).rows.map(x=>[x.word,x]));
          const a=await find('promise',false),b=await find('promise',true);
          for(const w of ['st-thomas',"thomas'"]){if(a.has(w)||b.get(w)?.strength!==100)throw Error('Strict name '+w);}
          const W=soundData().W;
          for(const w of names){if(!W.lex.reviewedWords.get(w)?.names_only||!W.info.get(w)?.pos.includes('n'))throw Error('Name metadata '+w);}
          for(const [w,q,pos,raw] of [['recheck','check','v','R IY1 CH EH1 K'],['non-event','meant','n','N AA1 N IH0 V EH1 N T']]){
            const inf=W.info.get(w),r=(await find(q,false)).get(w);
            if(!inf?.pos.includes(pos)||!inf.prons.some(p=>p.join(' ')==raw)||!r)throw Error('Verified word '+w);
          }
          if(W.lex.reviewedWords.has('eastern-west')||W.info.get('eastern-west')?.pos.length)throw Error('Promoted uncertain spelling');
        }""")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_source_reviewed_new_name_and_word_quality_p367(browser,site_url,scope):
    """All 15 reviewed names stay explicit opt-ins; six legitimate terms remain discoverable."""
    from pathlib import Path
    source=json.loads((Path(ROOT)/"docs/lexical-quality-sources-p367.json").read_text())
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as context:
        page=context.new_page();page.goto(site_url+scope+"?w=promise")
        expect(page.locator("#status strong")).to_have_text("promise",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");context.set_offline(True)
        page.wait_for_function("!navigator.onLine")
        page.evaluate("""async source=>{
          const cases=[
            ['shame','I still',['st-germain'],[]],
            ['memory','I will never',['jeffery'],[]],
            ['promise','I will never',['glonass'],[]],
            ['gone','I still',['gabaldon','mondragon'],[]],
            ['deceive','I will never',['rajiv'],[]],
            ['breath','I will never',['sheth'],[]],
            ['regret','I will never',['bo-shek','vanek'],[]],
            ['truth','I will never',['bluth'],[]],
            ['illusion','I still',['newsom'],[]],
            ['tomorrow','I will never',['barbaro','cesaro','ferraro','shintaro'],['amaro']],
            ['deceive','I still',[],['indochinese']],
            ['breath','I still',[],['uss']],
            ['farewell','I still',[],['adsl']],
            ['west','I still',[],['reinvest','self-professed']]
          ];
          const names=new Set(Object.keys(source).filter(w=>source[w].names_only));
          for(const [q,line,needed,plain] of cases){
            const get=async on=>{const r=await fetch('api/line?'+new URLSearchParams({prev:'I remember '+q,line,names:on?'1':'0',limit:'40'}));if(!r.ok)throw Error(r.status);return r.json()};
            const a=await get(false),b=await get(true);
            const aw=Object.values(a.suggestions).flat().map(x=>x.word),bw=Object.values(b.suggestions).flat().map(x=>x.word);
            if(aw.some(w=>names.has(w))||needed.some(w=>!bw.includes(w))||plain.some(w=>!aw.includes(w)))throw Error(q+' explicit names/terms');
            if(q==='promise'&&(a.fits_count!==false||b.fits_count!==true||!a.suggestions.near.length))throw Error('Named-only fit fallback');
          }
          const W=soundData().W;
          for(const [w,e] of Object.entries(source)){
            const meta=W.lex.reviewedWords.get(w),inf=W.info.get(w);
            if(!meta||!inf||meta.register!==e.register||meta.display!==e.display||
               JSON.stringify([...inf.pos].sort())!==JSON.stringify([...e.pos].sort())||
               !!meta.names_only!==!!e.names_only||W.lex.caseOnly.has(w)!==!!e.names_only||
               ![e.phones,...(e.alternate_phones||[])].every(p=>inf.prons.some(r=>r.join(' ')===p)))throw Error('Reviewed metadata '+w);
          }
          for(const w of ['eastern-west','st-germaine','question-mark','gift-horse','alcohol-drenched']){
            if(W.lex.reviewedWords.has(w)||W.info.get(w)?.pos.length)throw Error('Unverified promotion '+w);
          }
        }""",source["entries"])


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_expression_self_spelling_equivalence_p368(browser,site_url,scope):
    """Reviewed spelling pairs are not their own rhymes; real homophones stay."""
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.wait_for_function("!navigator.onLine")
        page.evaluate("""async()=>{
          const run=async(q,opt={})=>SoundSearch.run(q,{focus:'End rhyme',kind:'All',range:100,...opt});
          for(const [q,other] of [
            ['question mark','question-mark'],['question-mark','question mark'],
            ['gift horse','gift-horse'],['gift-horse','gift horse'],
            ['QUESTION MARK','question-mark'],['gift‐horse','gift horse']]){
            const a=await run(q);
            if(a.rows.some(x=>x.word===other)||!a.variants.length||a.missing.length)throw Error('Self matching '+q);
            const canonical=await run(q.toLowerCase().replace(/[‐-]/g,' '));
            if(JSON.stringify(a.variants)!==JSON.stringify(canonical.variants))throw Error('Changed reading '+q);
          }
          const heart=await run('heart'),remorse=await run('remorse');
          const words=await run('heart',{kind:'Words'});
          if(!heart.rows.some(x=>x.word==='question mark')||heart.rows.some(x=>x.word==='question-mark')||
             !words.rows.some(x=>x.word==='question-mark')||!remorse.rows.some(x=>x.word==='gift horse'&&x.strength===100))throw Error('Lost genuine independent rhyme or duplicate spelling');
          const homophone=await run('there');
          if(!homophone.rows.some(x=>x.word==='their'&&x.strength===100))throw Error('Lost homophone');
          const readAs=await run('qxzqzq',{readAs:'gift-horse'});
          if(readAs.rows.some(x=>x.word==='gift horse'))throw Error('Performed self match');
          const forms=CompoundBoundaryReview.equivalentQueryForms(['well-being'],['well','being']);
          if(forms.size)throw Error('Unreviewed blanket collapse');
          const data=soundData().W;
          if(!data.info.has('question-mark')||!data.info.has('gift-horse'))throw Error('Deleted dictionary entry');
        }""")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_canonical_expression_and_dedup_p369(browser,site_url,scope):
    """Independently verified phrase admission and exact-evidence duplicate policy."""
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        page.evaluate("""async()=>{
          const r=await fetch('data/definitions/q.json');
          const d=await r.json(),senses=d['question mark'];
          if(!r.ok||!senses?.some(x=>x[0]==='noun'&&x[2].includes('interrogation point')))throw Error('Missing canonical WordNet sense');
        }""")
        ctx.set_offline(True)
        page.wait_for_function("!navigator.onLine")
        page.evaluate("""async()=>{
          const match=['question mark','question-mark'];
          const a=await SoundSearch.run('heart',{focus:'End rhyme',kind:'All',range:100});
          const w=await SoundSearch.run('heart',{focus:'End rhyme',kind:'Words',range:100});
          const p=await SoundSearch.run('heart',{focus:'End rhyme',kind:'Phrases',range:100});
          const find=r=>r.rows.filter(x=>match.includes(x.word));
          const aa=find(a),ww=find(w),pp=find(p);
          if(aa.length!==1||ww.length!==1||pp.length!==1||aa[0].word!=='question mark'||ww[0].word!=='question-mark'||pp[0].word!=='question mark')throw Error('Canonical and source rows');
          if(aa[0].strength!==73||ww[0].strength!==73||pp[0].strength!==73||aa[0].type!=='Family'||pp[0].type!=='Family'||
             [aa[0],ww[0],pp[0]].some(x=>x.raw.join(' ')!=='K W EH1 S CH AH0 N M AA1 R K'))throw Error('Reading or classification changed');
          for(const q of match){
            const r=await SoundSearch.run(q,{focus:'End rhyme',kind:'All',range:100});
            if(find(r).length||!r.variants.length||r.missing.length)throw Error('Self expression '+q);
          }
          const bank=await (await fetch('data/expressions.json')).json();
          if(bank['question mark']!=='K W EH1 S CH AH0 N M AA1 R K'||!soundData().W.info.has('question-mark'))throw Error('Lost source entry');
          // Equal public sound evidence coalesces. Different boundaries,
          // strengths, theme flags or readings retain independent evidence.
          const alternate=ww[0],canonical=aa[0],choose=(b=alternate,a=canonical)=>{
            const map=new Map([[a.word,a],[b.word,b]]);
            CompoundBoundaryReview.preferCanonicalExpressions(map);
            return [...map.keys()];
          };
          if(choose().join()!=='question mark')throw Error('Exact coalescence');
          for(const b of [
            {...alternate,strength:72},{...alternate,type:'Identical'},
            {...alternate,raw:['M','AA1','R','K']},{...alternate,mosaic:true},
            {...alternate,on:!alternate.on},{...alternate,record:{...alternate.record,conf:'line'}},
          ])if(choose(b).length!==2)throw Error('Collapsed distinct evidence');
          const other={...alternate,word:'questionmarker'};
          if(choose(other).length!==2)throw Error('Collapsed unreviewed form');
        }""")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_ordinary_and_informal_words_p370(browser,site_url,scope):
    """Verified grammar, slang and contemporary words are not regarded as names."""
    from pathlib import Path
    ledger=json.loads((Path(ROOT)/"docs/lexical-quality-sources-p370.json").read_text())
    past_review={w:e for w,e in json.loads((Path(ROOT)/"docs/lexical-quality-sources-p374.json").read_text())["entries"].items() if w in {"overclocked","uninstalled"}}
    assert set(past_review)=={"overclocked","uninstalled"} and set(past_review)<=set(ledger["held"])
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.wait_for_function("!navigator.onLine")
        page.evaluate("""async ([source,pastReview])=>{
          const W=soundData().W;
          for(const [w,e] of Object.entries(source)){
            const m=W.lex.reviewedWords.get(w),i=W.info.get(w);
            if(!m||!i||m.register!==e.register||W.lex.caseOnly.has(w)||
               JSON.stringify([...i.pos].sort())!==JSON.stringify([...e.pos].sort())||
               ![e.phones,...(e.alternate_phones||[])].every(p=>i.prons.some(a=>a.join(' ')===p)))throw Error('Reviewed word '+w);
          }
          for(const [q,line,w] of [
            ['heart','I still','photoshopped'],['break','I will never','vape'],
            ['remorse','I still',"'course"],['remorse','I will never','bake-off'],
            ['forgive','I still',"'tis"],['forgive','I will never','commish'],
            ['doom','I will never','whom'],['fate','I will never','vape']]){
            const r=await fetch('api/line?'+new URLSearchParams({prev:'I remember '+q,line,names:'0',limit:'40'}));
            if(!r.ok)throw Error('Line HTTP '+r.status);
            const rows=Object.values((await r.json()).suggestions).flat();
            if(!rows.some(x=>x.word===w))throw Error('Default line lacks '+w);
          }
          const broad=await SoundSearch.run('break',{focus:'End rhyme',kind:'Words',range:100,names:false});
          for(const w of ['vape','plait','fete'])if(!broad.rows.some(x=>x.word===w))throw Error('Lost broad word '+w);
          // P374 explicitly verified the previously held inflections while
          // retaining their original derived pronunciation confidence.
          for(const [w,e] of Object.entries(pastReview)){
            const m=W.lex.reviewedWords.get(w),i=W.info.get(w);
            if(!m||m.past_of!==e.past_of||m.url!==e.url||i?.conf!=='derived'||
              JSON.stringify(i.prons)!==JSON.stringify([e.phones.split(' ')]))
              throw Error('Unjustified dictionary promotion '+w);
          }
          // The leading-apostrophe general-search restriction is a separate
          // known behavior. Do not claim it was fixed by metadata alone.
        }""",[ledger["entries"],past_review])


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_documented_leading_elisions_p371(browser, site_url, scope):
    """Four source-reviewed lyric forms must not require the Names setting."""
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        page.evaluate("""async ()=>{
          const expected={"'cause":"Informal reduction","'cos":"Informal / British spelling",
            "'tis":"Poetic contraction","'course":"Informal ellipsis"};
          const {W}=soundData(),lex=W.lex,reviewed=SuggestionLanguage.reviewedLeadingElision;
          for(const [word,register] of Object.entries(expected)){
            const entry=lex.informalWords.get(word)||lex.reviewedWords.get(word);
            if(entry?.register!==register||!entry.source||!entry.url||!reviewed(word,lex))throw Error(word);
            const counterfeit={...lex,caseOnly:new Set([word])};
            if(reviewed(word,counterfeit))throw Error('case-only '+word);
          }
          for(const word of ["'m","'n","'em","'s","'d","cause","anything"])
            if(reviewed(word,lex))throw Error('unreviewed '+word);
          for(const [query,words] of [["fizz",["'tis"]],["buzz",["'cause","'cos"]],["horse",["'course"]]]){
            const opts={focus:"End rhyme",kind:"Words",range:100};
            const ordinary=await SoundSearch.run(query,opts);
            const names=await SoundSearch.run(query,{...opts,names:true});
            const clean=await SoundSearch.run(query,{...opts,clean:true});
            for(const word of words){
              const a=ordinary.rows.find(x=>x.word===word),b=names.rows.find(x=>x.word===word),c=clean.rows.find(x=>x.word===word);
              if(!a||!b||!c)throw Error('missing '+word+' '+query);
              const signature=x=>[x.word,x.strength,x.score,x.raw,x.adjustedQuery,x.type];
              if(JSON.stringify(signature(a))!==JSON.stringify(signature(b))||
                 JSON.stringify(signature(a))!==JSON.stringify(signature(c)))throw Error('reading '+word);
              if((await SoundSearch.run(word,opts)).rows.some(x=>x.word===word))throw Error('self '+word);
            }
            if(ordinary.rows.some(x=>["'m","'n","'em"].includes(x.word)))throw Error('fragment');
          }
        }""")


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_derived_verbs_and_farro_p374(browser, site_url, scope):
    """Sourced lexical status must not promote derived phones to dictionary confidence."""
    from pathlib import Path
    entries=json.loads((Path(ROOT)/"docs/lexical-quality-sources-p374.json").read_text())["entries"]
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        ctx.set_offline(True)
        page.evaluate("""async entries=>{
          const {W}=soundData();
          const queries={overclock:"lock",overclocked:"locked",uninstall:"fall",
            uninstalled:"called",suss:"bus",sussed:"trust",farro:"tomorrow"};
          for(const [word,entry] of Object.entries(entries)){
            const rec=W.info.get(word),review=W.lex.reviewedWords.get(word),confidence=entry.past_of?"derived":"dict";
            if(!rec||rec.conf!==confidence||!review||review.url!==(word==="farro"?"https://dictionary.cambridge.org/pronunciation/english/farro":entry.url)||
              JSON.stringify(rec.prons)!==JSON.stringify([entry.phones.split(" "),...(word==="farro"?[["F","AE1","R","OW0"]]:[])])||
              JSON.stringify([...rec.pos].sort())!==JSON.stringify([...entry.pos].sort()))
              throw Error("record mismatch "+word);
            if(W.lex.caseOnly.has(word))throw Error("incorrect names restriction "+word);
            const r=await SoundSearch.run(queries[word],{kind:"Words",focus:"End rhyme",range:100});
            const match=r.rows.find(x=>x.word===word);
            if(!match||match.record.conf!==confidence)throw Error("not discovered "+word);
          }
          const nithered=W.info.get("nithered");
          if(nithered.conf!=="derived"||JSON.stringify(nithered.prons)!==JSON.stringify([["N","IH1","DH","AH0","D"]]))
            throw Error("prior vowel-final inflection regressed");
        }""",entries)



@pytest.mark.parametrize("scope", ["", "phone/"])
@pytest.mark.parametrize("width", [320,360])
def test_diagnostics_touch_survives_async_pack_status_p375(browser,site_url,scope,width):
    """Natural async status must not retarget a touch between down/up."""
    with browser.new_context(viewport={"width":width,"height":800},has_touch=True) as ctx:
        page=ctx.new_page()
        page.add_init_script("""(()=>{
          const keys=Cache.prototype.keys;
          Cache.prototype.keys=async function(...args){
            if(window.__packGate){
              await new Promise(resolve=>window.__releasePackGate=resolve);
              window.__packGate=false;
            }
            return keys.apply(this,args);
          };
        })()""")
        page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        ctx.set_offline(True)
        page.locator("#t-pad").tap()
        draft="A private invented lyric for a test\nI put another notion to rest"
        page.locator("#pad").fill(draft)
        expect(page.locator("#pad")).to_have_value(draft)
        expect(page.locator("#scheme")).to_contain_text("AA",timeout=30000)
        page.evaluate("""async()=>{
          await new Promise(requestAnimationFrame);await new Promise(requestAnimationFrame);
          window.__packGate=true;document.querySelector('#devicePanel').open=true;
        }""")
        page.wait_for_function("typeof window.__releasePackGate==='function'")
        button=page.locator("#diagnose");button.scroll_into_view_if_needed()
        before=button.bounding_box();assert before
        x=before["x"]+before["width"]/2;y=before["y"]+before["height"]/2
        hit="([x,y])=>document.elementFromPoint(x,y)?.id"
        assert page.evaluate(hit,[x,y])=="diagnose"
        cdp=ctx.new_cdp_session(page)
        cdp.send("Input.dispatchTouchEvent",{"type":"touchStart","touchPoints":[{"x":x,"y":y}]})
        page.evaluate("window.__releasePackGate()")
        expect(page.locator("#packState")).not_to_have_text("")
        page.evaluate("async()=>{await new Promise(requestAnimationFrame);await new Promise(requestAnimationFrame)}")
        after=button.bounding_box()
        assert after and abs(after["y"]-before["y"])<1 and page.evaluate(hit,[x,y])=="diagnose"
        cdp.send("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]})
        report=page.locator("#devicePanel pre");expect(report).to_be_visible()
        result=json.loads(report.inner_text())
        assert result["online"] is False and result["controlled"] is True
        assert draft not in json.dumps(result)
        assert page.locator("#pack").get_attribute("aria-describedby")=="packState"


@pytest.mark.parametrize("scope",["","phone/"])
def test_source_reviewed_words_and_two_farro_readings_p377(browser,site_url,scope):
    from pathlib import Path
    evidence=json.loads((Path(ROOT)/"docs/lexical-quality-sources-p377.json").read_text())
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.evaluate("""async evidence=>{
          const {W}=soundData(),opts={kind:"Words",focus:"End rhyme",range:0};
          const q={spake:"break",sark:"mark",hong:"song",overbought:"thought","sci-fi":"goodbye"};
          for(const [w,e] of Object.entries(evidence.entries)){
            const record=W.info.get(w),review=W.lex.reviewedWords.get(w);
            if(record.conf!=="dict"||review.url!==e.url||JSON.stringify(record.prons)!==JSON.stringify([e.phones.split(" ")])||
              JSON.stringify([...record.pos].sort())!==JSON.stringify([...e.pos].sort())||W.lex.caseOnly.has(w))throw Error("review "+w);
            const match=(await SoundSearch.run(q[w],opts)).rows.find(x=>x.word===w);
            if(!match||match.strength!==100)throw Error("strict match "+w);
          }
          const farro=W.info.get("farro");
          if(JSON.stringify(farro.prons)!==JSON.stringify([["F","AA1","R","OW0"],["F","AE1","R","OW0"]]))throw Error("farro variants");
          for(const q of ["sorrow","barrow"]){
            const match=(await SoundSearch.run(q,opts)).rows.find(x=>x.word==="farro");
            if(!match||match.strength!==100)throw Error("farro strict match "+q);
          }
          const reverse=await SoundSearch.run("farro",opts);
          for(const q of ["sorrow","barrow"])if(!reverse.rows.some(x=>x.word===q&&x.strength===100))throw Error("farro reverse "+q);
          for(const q of ["borrow","tomorrow"]){
            if((await SoundSearch.run(q,opts)).rows.some(x=>x.word==="farro"))throw Error("strict stress mismatch "+q);
            const flexible=(await SoundSearch.run(q,{...opts,range:100})).rows.find(x=>x.word==="farro");
            if(!flexible||flexible.strength!==73||flexible.type!=="Family")throw Error("farro stress-aware family "+q);
          }
        }""",evidence)


@pytest.mark.parametrize("scope",["","phone/"])
def test_source_reviewed_personal_and_place_names_p378(browser,site_url,scope):
    from pathlib import Path
    entries=json.loads((Path(ROOT)/"docs/lexical-quality-sources-p378.json").read_text())["entries"]
    prior=json.loads((Path(ROOT)/"docs/lexical-quality-unclassified-p377.json").read_text())["rows"]
    queries={r["word"]:r["occurrences"][0][0] for r in prior if r["word"] in entries}
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.evaluate("""async ({entries,queries})=>{
          const {W}=soundData(),opts={kind:"Words",focus:"End rhyme",range:100};
          for(const [w,e] of Object.entries(entries)){
            const rec=W.info.get(w),review=W.lex.reviewedWords.get(w);
            if(!rec||rec.conf!=="dict"||JSON.stringify(rec.prons)!==JSON.stringify([e.phones,...(e.alternate_phones||[])].map(p=>p.split(" ")))||
              JSON.stringify(rec.pos)!==JSON.stringify(["n"])||!W.lex.caseOnly.has(w)||review.display!==e.display||review.url!==e.url)
              throw Error("reviewed name "+w);
            const q=queries[w];
            const a=await SoundSearch.run(q,opts),b=await SoundSearch.run(q,{...opts,names:true});
            if(a.rows.some(x=>x.word===w)||!b.rows.some(x=>x.word===w))throw Error("names opt-in "+w+" "+q);
          }
          for(const w of ["spake","sark","hong","overbought","sci-fi","farro"])if(W.lex.caseOnly.has(w))throw Error("ordinary word withheld "+w);
          for(const w of ["mumbai's","dubai's","madrid's"])if(W.info.get(w).conf!=="derived"||W.lex.reviewedWords.get(w)?.possessive_of+"'s"!==w)throw Error("incorrect derived confidence or source "+w);
        }""",{"entries":entries,"queries":queries})


@pytest.mark.parametrize("scope",["","phone/"])
def test_documented_proper_possessives_keep_derived_confidence_p379(browser,site_url,scope):
    from pathlib import Path
    source=json.loads((Path(ROOT)/"docs/lexical-quality-sources-p379.json").read_text())
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.evaluate("""async source=>{
          const {W}=soundData(),opts={kind:"Words",focus:"End rhyme",range:100};
          const queries={"mumbai's":"survive","dubai's":"alive","madrid's":"forgive"};
          for(const [w,e] of Object.entries(source.entries)){
            const base=e.possessive_of,rec=W.info.get(w),root=W.info.get(base),review=W.lex.reviewedWords.get(w);
            if(!rec||rec.conf!=="derived"||root.conf!=="dict"||!W.lex.caseOnly.has(base)||!W.lex.caseOnly.has(w)||
              JSON.stringify(root.prons)!==JSON.stringify([source.base_phones[base].split(" ")])||
              JSON.stringify(rec.prons)!==JSON.stringify([[...root.prons[0],"Z"]])||
              JSON.stringify(rec.pos)!==JSON.stringify(["n"])||review.possessive_of!==base||review.display!==e.display)throw Error("derived name "+w);
            const a=await SoundSearch.run(queries[w],opts),b=await SoundSearch.run(queries[w],{...opts,names:true});
            if(a.rows.some(x=>x.word===w)||!b.rows.some(x=>x.word===w&&x.record.conf==="derived"))throw Error("derived names opt-in "+w);
            const line=await (await fetch('api/line?'+new URLSearchParams({prev:'I remember '+queries[w],line:'I will never',names:'0',limit:'40'}))).json();
            if(Object.values(line.suggestions).flat().some(x=>x.word===w))throw Error("default line name "+w);
          }
        }""",source)


@pytest.mark.parametrize("scope",["","phone/"])
def test_unsaved_pad_warning_survives_copy_and_suno_feedback_p382(browser,site_url,scope):
    """Never let successful or failed clipboard feedback mask a conflicting draft."""
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        ctx.add_init_script("""Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async text=>{window.__copied=text}}})""")
        writer=ctx.new_page();writer.goto(site_url+scope+"#pad")
        writer.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        writer.locator("#pad").fill("Original synthetic draft")
        expect(writer.locator("#padSaved")).to_have_text("Saved")
        ctx.set_offline(True);stale=ctx.new_page();stale.goto(site_url+scope+"#pad")
        expect(stale.locator("#pad")).to_have_value("Original synthetic draft")
        writer.locator("#pad").fill("Newer synthetic draft")
        expect(writer.locator("#padSaved")).to_have_text("Saved")
        private="Unsaved synthetic conflicting edit"
        stale.locator("#pad").fill(private)
        saved=stale.locator("#padSaved");transfer=stale.locator("#padTransferStatus")
        expect(saved).to_contain_text("different draft is saved")
        expect(transfer).to_be_hidden()
        stale.locator("#padSuno").tap()
        expect(transfer).to_have_text("Suno copy")
        expect(transfer).to_be_visible()
        assert stale.evaluate("window.__copied")==private
        expect(saved).to_contain_text("different draft is saved")
        stale.evaluate("""()=>{navigator.clipboard.writeText=async()=>{throw new DOMException('Denied','NotAllowedError')};document.execCommand=cmd=>{window.__copied=getSelection().toString()||document.querySelector('#pad').value;return cmd==='copy'}}""")
        stale.locator("#padCopy").tap()
        expect(transfer).to_have_text("Copied")
        expect(saved).to_contain_text("different draft is saved")
        assert stale.evaluate("window.__copied")==private
        stale.evaluate("()=>{document.execCommand=()=>false}")
        stale.locator("#padCopy").tap()
        expect(transfer).to_contain_text("Copy failed")
        expect(saved).to_contain_text("different draft is saved")
        # A delayed earlier request must not overwrite the newest outcome.
        stale.evaluate("""()=>{window.__pending=[];navigator.clipboard.writeText=text=>new Promise((resolve,reject)=>__pending.push({text,resolve,reject}))}""")
        stale.locator("#padCopy").tap();stale.locator("#padSuno").tap()
        stale.wait_for_function("__pending.length===2")
        stale.evaluate("__pending[1].resolve()")
        expect(transfer).to_have_text("Suno copy")
        stale.evaluate("__pending[0].reject(new Error('stale copy'))")
        expect(transfer).to_have_text("Suno copy")
        expect(saved).to_contain_text("different draft is saved")
        key=("phone-" if scope else "")+"rhymer-pad"
        assert stale.evaluate("k=>localStorage.getItem(k)",key)=="Newer synthetic draft"
        expect(stale.locator("#pad")).to_have_value(private)
        # Equal current saved content is safe; clean state restores the original single feedback line.
        stale.locator("#pad").fill("Newer synthetic draft")
        expect(saved).to_have_text("Saved")
        expect(transfer).to_be_hidden()
        stale.evaluate("()=>{navigator.clipboard.writeText=async text=>{window.__copied=text}}")
        stale.locator("#padSuno").tap()
        expect(saved).to_have_text("Suno copy")
        expect(transfer).to_be_hidden()


@pytest.mark.parametrize("scope",["","phone/"])
@pytest.mark.parametrize("width",[320,360])
def test_conflicting_draft_recovery_saves_version_without_overwrite_p383(browser,site_url,scope,width):
    """One explicit recovery action keeps both drafts; failures never replace the editor."""
    with browser.new_context(viewport={"width":width,"height":800},has_touch=True) as ctx:
        writer=ctx.new_page();writer.goto(site_url+scope+"#pad")
        writer.wait_for_function("!!navigator.serviceWorker.controller",timeout=60000)
        writer.locator("#pad").fill("Shared synthetic draft")
        expect(writer.locator("#padSaved")).to_have_text("Saved")
        ctx.set_offline(True);stale=ctx.new_page();stale.goto(site_url+scope+"#pad")
        expect(stale.locator("#pad")).to_have_value("Shared synthetic draft")
        key=("phone-" if scope else "")+"rhymer-pad"
        history=("phone-" if scope else "")+"rhymer-snapshots-v1"
        external="Newer synthetic draft\nWith another line"
        local="My unsaved synthetic edit\nWith a different line"
        writer.locator("#pad").fill(external);expect(writer.locator("#padSaved")).to_have_text("Saved")
        stale.locator("#pad").fill(local);expect(stale.locator("#padSaved")).to_contain_text("different draft is saved")
        recovery=stale.locator("#padRecoverDraft")
        expect(recovery).to_be_visible()
        box=recovery.bounding_box();assert box["width"]>=48 and box["height"]>=48
        assert stale.evaluate("document.documentElement.scrollWidth<=innerWidth")

        # Snapshot quota failure: neither text nor stored draft may change.
        stale.evaluate("""({key,history})=>{
          const set=Storage.prototype.setItem,get=Storage.prototype.getItem;
          window.__padWrites=[];window.__historyFault=true;window.__readFault=false;
          Storage.prototype.setItem=function(k,v){
            if(k===key)__padWrites.push(v);
            if(k===history&&window.__historyFault)throw new DOMException('Full','QuotaExceededError');
            return set.call(this,k,v);
          };
          Storage.prototype.getItem=function(k){
            if(k===key&&window.__readFault)throw new DOMException('Denied','SecurityError');
            return get.call(this,k);
          };
        }""",{"key":key,"history":history})
        recovery.tap()
        expect(stale.locator("#padSaved")).to_contain_text("Could not save")
        expect(stale.locator("#pad")).to_have_value(local)
        expect(recovery).to_be_visible()
        assert stale.evaluate("k=>localStorage.getItem(k)",key)==external

        # History succeeds but actual latest-draft read fails. Do not replace.
        stale.evaluate("()=>{window.__historyFault=false;window.__readFault=true}")
        recovery.tap()
        expect(stale.locator("#padSaved")).to_contain_text("Could not load")
        expect(stale.locator("#pad")).to_have_value(local)
        expect(recovery).to_be_visible()
        assert stale.evaluate("k=>JSON.parse(localStorage.getItem(k)).some(v=>v.text===document.querySelector('#pad').value&&v.manual)",history)

        # The successful explicit recovery performs no pad storage write.
        stale.evaluate("()=>{window.__readFault=false}")
        recovery.tap()
        expect(stale.locator("#pad")).to_have_value(external)
        expect(stale.locator("#padSaved")).to_contain_text("other edit is in draft history")
        expect(recovery).to_be_hidden()
        expect(stale.locator("#pad")).to_be_focused()
        assert stale.evaluate("window.__padWrites")==[]
        assert stale.evaluate("k=>localStorage.getItem(k)",key)==external
        assert stale.evaluate("([k,t])=>JSON.parse(localStorage.getItem(k)).some(v=>v.text===t&&v.manual)",[history,local])
        next_draft=external+"\nNew deliberate continuation"
        stale.locator("#pad").fill(next_draft)
        expect(stale.locator("#padSaved")).to_have_text("Saved")
        writes=stale.evaluate("window.__padWrites")
        assert writes and all(value==next_draft for value in writes)
        stale.reload();expect(stale.locator("#pad")).to_have_value(next_draft)
        stale.locator("#versions summary").tap()
        expect(stale.locator("#versions pre").filter(has_text=local.split("\n")[0])).to_have_text(local)


@pytest.mark.parametrize("scope",["","phone/"])
def test_source_reviewed_common_personal_names_p387(browser,site_url,scope):
    from pathlib import Path
    entries=json.loads((Path(ROOT)/"docs/lexical-quality-sources-p387.json").read_text())["entries"]
    prior=json.loads((Path(ROOT)/"docs/lexical-quality-unclassified-p379.json").read_text())["rows"]
    queries={r["word"]:r["occurrences"][0][0] for r in prior if r["word"] in entries}
    assert set(queries)==set(entries)
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.evaluate("""async ({entries,queries})=>{
          const {W}=soundData(),opts={kind:"Words",focus:"End rhyme",range:100};
          for(const [w,e] of Object.entries(entries)){
            const rec=W.info.get(w),review=W.lex.reviewedWords.get(w);
            if(!rec||rec.conf!=="dict"||JSON.stringify(rec.prons)!==JSON.stringify([e.phones,...(e.alternate_phones||[])].map(p=>p.split(" ")))||
              JSON.stringify(rec.pos)!==JSON.stringify(["n"])||!W.lex.caseOnly.has(w)||!review.names_only||review.display!==e.display||review.url!==e.url)
              throw Error("reviewed name "+w);
            const q=queries[w];
            const a=await SoundSearch.run(q,opts),b=await SoundSearch.run(q,{...opts,names:true});
            if(a.rows.some(x=>x.word===w)||!b.rows.some(x=>x.word===w))throw Error("names opt-in "+w+" "+q);
          }
          for(const w of ["spake","sark","hong","overbought","sci-fi","farro","cate","otto"])
            if(W.lex.reviewedWords.get(w)?.names_only)throw Error("ordinary or held word withheld "+w);
        }""",{"entries":entries,"queries":queries})


@pytest.mark.parametrize("scope",["","phone/"])
def test_source_reviewed_surname_cohort_p388(browser,site_url,scope):
    from pathlib import Path
    entries=json.loads((Path(ROOT)/"docs/lexical-quality-sources-p388.json").read_text())["entries"]
    prior=json.loads((Path(ROOT)/"docs/lexical-quality-unclassified-p387.json").read_text())["rows"]
    groups={}
    for r in prior:
        if r["word"] in entries:
            groups.setdefault(r["occurrences"][0][0],[]).append(r["word"])
    assert {w for words in groups.values() for w in words}==set(entries)
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.evaluate("""async ({entries,groups})=>{
          const {W}=soundData(),opts={kind:"Words",focus:"End rhyme",range:100};
          for(const [w,e] of Object.entries(entries)){
            const rec=W.info.get(w),review=W.lex.reviewedWords.get(w);
            if(!rec||rec.conf!=="dict"||JSON.stringify(rec.prons)!==JSON.stringify([e.phones,...(e.alternate_phones||[])].map(p=>p.split(" ")))||
              JSON.stringify(rec.pos)!==JSON.stringify(["n"])||!W.lex.caseOnly.has(w)||!review.names_only||review.display!==e.display||review.url!==e.url)
              throw Error("reviewed surname "+w);
          }
          for(const [q,words] of Object.entries(groups)){
            const a=await SoundSearch.run(q,opts),b=await SoundSearch.run(q,{...opts,names:true});
            const ordinary=new Set(a.rows.map(x=>x.word)),named=new Set(b.rows.map(x=>x.word));
            for(const w of words)if(ordinary.has(w)||!named.has(w))throw Error("surname opt-in "+w+" "+q);
          }
          for(const w of ["foley","serrano","romano","shaikh","tong","otto","cate","clarke","sharpe","broome","coombe","broun"])
            if(W.lex.reviewedWords.get(w)?.names_only)throw Error("held ordinary/ambiguous word withheld "+w);
        }""",{"entries":entries,"groups":groups})


@pytest.mark.parametrize("scope",["","phone/"])
def test_reviewed_plural_and_proper_possessives_p390(browser,site_url,scope):
    """Correct a historical false derivation, retain opt-in possessives."""
    from pathlib import Path
    entries=json.loads((Path(ROOT)/"docs/lexical-quality-sources-p390.json").read_text())["entries"]
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=shes")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.evaluate("""async entries=>{
          const {W}=soundData(),strict={kind:"Words",focus:"End rhyme",range:0};
          if(JSON.stringify(W.info.get("she").prons)!==JSON.stringify([["SH","IY1"]]))throw Error("base altered");
          for(const [word,e] of Object.entries(entries)){
            const rec=W.info.get(word),review=W.lex.reviewedWords.get(word);
            if(JSON.stringify(rec.prons)!==JSON.stringify([e.phones.split(" ")])||
               JSON.stringify(rec.pos)!==JSON.stringify(["n"])||!review||review.url!==e.url)
              throw Error("reviewed exact entry "+word);
            if(e.possessive_of||e.plural_of){
              if(rec.conf!=="derived")throw Error("promoted confidence "+word);
            }else if(rec.conf!=="dict")throw Error("lost base "+word);
          }
          const shes=await SoundSearch.run("shes",strict);
          if(JSON.stringify(shes.variants)!==JSON.stringify([["SH","IY1","Z"]]))throw Error("wrong plural query");
          const cheese=await SoundSearch.run("cheese",strict);
          if(!cheese.rows.some(x=>x.word==="shes"&&x.strength===100))throw Error("missing correct plural rhyme");
          const old=await (await fetch("api/line?prev=I+remember+forgive&line=I+still&limit=40")).json();
          if(old.suggestions.near.some(x=>x.word==="shes"))throw Error("obsolete near suggestion");
          for(const [q,words] of [["cheese",["louie's","jolie's"]],["bills",["mcgill's"]],["walls",["nepal's"]]]){
            const ordinary=await SoundSearch.run(q,strict),named=await SoundSearch.run(q,{...strict,names:true});
            for(const w of words){
              const row=named.rows.find(x=>x.word===w);
              if(ordinary.rows.some(x=>x.word===w)||!row||row.strength!==100||row.record.conf!=="derived")
                throw Error("proper possessive opt-in "+q+" "+w);
            }
          }
        }""",entries)


@pytest.mark.parametrize("scope",["","phone/"])
def test_reviewed_verb_exception_derivations_p392(browser,site_url,scope):
    """Check actual offline results, base readings and both spelling directions."""
    from pathlib import Path
    source=json.loads((Path(ROOT)/"docs/lexical-quality-sources-p392.json").read_text())
    source["subsequent"]=json.loads((Path(ROOT)/"docs/lexical-quality-sources-p395.json").read_text())["entries"]
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=modelled")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.evaluate("""async source=>{
          const {W}=soundData(),strict={kind:"Words",focus:"End rhyme",range:0};
          for(const [word,e] of Object.entries(source.entries)){
            const rec=W.info.get(word),review=W.lex.reviewedWords.get(word);
            const expected=[e.phones,...(e.alternate_phones||[])].map(p=>p.split(" "));
            if(JSON.stringify(rec.prons)!==JSON.stringify(expected)||!rec.pos.includes("v")||
               rec.conf!=="derived"||!review||review.url!==e.url)throw Error("derived record "+word);
            const result=await SoundSearch.run(word,strict);
            if(JSON.stringify(result.variants)!==JSON.stringify(expected))throw Error("query reading "+word);
          }
          for(const [a,b] of [["modelled","modeled"],["labelling","labeling"],["levelling","leveling"],
            ["marvelling","marveling"],["revelled","reveled"],["parcelling","parceling"]]){
            for(const [q,w] of [[a,b],[b,a]]){
              const result=await SoundSearch.run(q,strict);
              if(!result.rows.some(x=>x.word===w&&x.strength===100))throw Error("missing corrected spelling "+q+" -> "+w);
            }
          }
          for(const [word,h] of Object.entries(source.held)){
            const rec=W.info.get(word),later=source.subsequent[word];
            if(later){
              if(later.previous_phones!==h.lead.old||JSON.stringify(rec.prons)!==JSON.stringify([later.phones,...(later.alternate_phones||[])].map(p=>p.split(" "))))
                throw Error("subsequent verified reading "+word);
            }else if(JSON.stringify(rec.prons[0])!==JSON.stringify(h.lead.old.split(" "))||
               (!["palled","palling"].includes(word)&&rec.prons.length!==1))
              throw Error("ambiguous reading changed "+word);
          }
        }""",source)


@pytest.mark.parametrize("scope",["","phone/"])
def test_multiple_verb_bases_pal_pall_p393(browser,site_url,scope):
    """New ordinary homograph readings are independently selectable, old one retained."""
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=palled")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.evaluate("""async()=>{
          const {W}=soundData(),strict={kind:"Words",focus:"End rhyme",range:0};
          for(const [word,suffix,queries] of [["palled",["D"],["lolled","called","corralled"]],
              ["palling",["IH0","NG"],["falling","calling","corralling"]]]){
            const expected=["AA1","AO1","AE1"].map(v=>["P",v,"L",...suffix]);
            const record=W.info.get(word),review=W.lex.reviewedWords.get(word);
            if(JSON.stringify(record.prons)!==JSON.stringify(expected)||record.conf!=="derived"||
               !record.pos.includes("v")||!review?.meaning.includes("pal ("))throw Error("homograph reading "+word);
            const all=await SoundSearch.run(word,strict);
            if(JSON.stringify(all.variants)!==JSON.stringify(expected))throw Error("missing query readings "+word);
            for(let i=0;i<3;i++){
              const q=queries[i],inverse=await SoundSearch.run(q,strict),chosen=await SoundSearch.run(word,{...strict,pron:String(i)});
              if(!inverse.rows.some(x=>x.word===word&&x.strength===100)||!chosen.rows.some(x=>x.word===q&&x.strength===100))
                throw Error("missing exact selectable reading "+word+" / "+i+" / "+q);
            }
          }
        }""")


@pytest.mark.parametrize("scope",["","phone/"])
def test_direct_reading_and_phrasal_corrections_p394(browser,site_url,scope):
    """False near/exact matches caused by wrong vowel/stress and missing phrasal POS."""
    from pathlib import Path
    entries=json.loads((Path(ROOT)/"docs/lexical-quality-sources-p394.json").read_text())["entries"]
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=baled")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.evaluate("""async entries=>{
          const {W}=soundData(),strict={kind:"Words",focus:"End rhyme",range:0};
          for(const [word,e] of Object.entries(entries)){
            const rec=W.info.get(word);
            if(JSON.stringify(rec.prons)!==JSON.stringify([e.phones.split(" ")])||
               !e.pos.every(p=>rec.pos.includes(p))||
               rec.conf!==(["doll","dolled"].includes(word)?"dict":"derived"))
               throw Error("corrected lexical record "+word);
          }
          for(const [a,b] of [["baled","failed"],["paling","sailing"],["unrivalled","unrivaled"],["palled","dolled"],["palling","dolling"]]){
            for(const [q,w] of [[a,b],[b,a]]){
              const r=await SoundSearch.run(q,strict);
              if(!r.rows.some(x=>x.word===w&&x.strength===100))throw Error("corrected strict rhyme "+q+" -> "+w);
            }
          }
          for(const [q,w] of [["corralled","baled"],["corralling","paling"],["lolled","unrivalled"]]){
            const r=await SoundSearch.run(q,strict);
            if(r.rows.some(x=>x.word===w))throw Error("obsolete false rhyme "+q+" -> "+w);
          }
        }""",entries)


@pytest.mark.parametrize("scope",["","phone/"])
def test_duel_jewel_documented_variants_p395(browser,site_url,scope):
    from pathlib import Path
    entries=json.loads((Path(ROOT)/"docs/lexical-quality-sources-p395.json").read_text())["entries"]
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=duelling")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.evaluate("""async entries=>{
          const {W}=soundData(),strict={kind:"Words",focus:"End rhyme",range:0};
          for(const [word,e] of Object.entries(entries)){
            const expected=[e.phones,...(e.alternate_phones||[])].map(p=>p.split(" "));
            const rec=W.info.get(word),result=await SoundSearch.run(word,strict);
            if(JSON.stringify(rec.prons)!==JSON.stringify(expected)||
               JSON.stringify(result.variants)!==JSON.stringify(expected)||
               rec.conf!==(word==="duel"?"dict":"derived"))
              throw Error("documented variant "+word);
          }
          for(const [a,b] of [["duelled","dueled"],["duelling","dueling"],["jewelled","jeweled"]]){
            for(const [q,w] of [[a,b],[b,a]]){
              const r=await SoundSearch.run(q,strict);
              if(!r.rows.some(x=>x.word===w&&x.strength===100))throw Error("spelling counterpart "+q+" -> "+w);
            }
          }
        }""",entries)


@pytest.mark.parametrize("scope",["","phone/"])
def test_bounded_ordinary_search_memo_p397(browser,site_url,scope):
    """Actual UI reuses small deterministic results, never private/dynamic ones."""
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=hello")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.evaluate("""()=>{document.querySelector('#kind').value='Words';document.querySelector('#range').value='24';
          window.memoCalls=[];const original=SoundSearch.run;
          SoundSearch.run=async (word,options)=>{const result=await original(word,options);
            memoCalls.push({word,kind:options.kind,rows:result.rows.length});return result}
        }""")
        def query(word):
            previous=page.evaluate("memoCalls.length")
            page.evaluate("""async word=>{
              const s=document.querySelector('#status'),q=document.querySelector('#q');
              await new Promise((resolve,reject)=>{
                const stop=setTimeout(()=>{observer.disconnect();reject(Error('pending search'))},30000);
                const observer=new MutationObserver(()=>{if(['done','empty','error'].includes(s.dataset.state)){clearTimeout(stop);observer.disconnect();resolve()}});
                observer.observe(s,{attributes:true,childList:true,subtree:true});
                q.value=word;q.dispatchEvent(new Event('input',{bubbles:true}));document.querySelector('#f').requestSubmit();
              });
            }""",word)
            state=page.locator("#status").get_attribute("data-state")
            assert state in ("done","empty")
            observed=page.evaluate("""()=>({status:document.querySelector('#status').innerText,
              rows:[...document.querySelectorAll('#results .w')].map(x=>[x.dataset.w,x.innerText,x.closest('li')?.value])})""")
            return page.evaluate("memoCalls.length")-previous,observed
        first,rows=query("banjo")
        assert first==1
        assert 0<page.evaluate("memoCalls.at(-1).rows")<=512
        again,repeat=query("banjo")
        assert again==0 and repeat==rows
        # The memo stores sound rows, not stale rendered word-bank state.
        star=page.locator("#results .star").first
        saved_word=star.get_attribute("data-save")
        star.tap()
        expect(star).to_have_attribute("aria-pressed","true")
        assert query("banjo")[0]==0
        exact_star=page.locator("#results .star").filter(has_text="★").first
        assert exact_star.get_attribute("data-save")==saved_word
        expect(exact_star).to_have_attribute("aria-pressed","true")
        exact_star.tap()
        assert query("banjo")[0]==0
        expect(page.locator("#results .star").first).to_have_attribute("aria-pressed","false")
        page.evaluate("document.querySelector('#range').value='0'")
        assert query("banjo")[0]==1
        page.evaluate("document.querySelector('#range').value='24'")
        assert query("banjo")== (0,rows)
        # A cache entry is keyed by every control, bounded to four result sets.
        for word in ("tickets","motion","fields","light"):
            assert query(word)[0]==1
            assert 0<page.evaluate("memoCalls.at(-1).rows")<=512,word
        assert query("banjo")[0]==1  # evicted, not stale
        assert query("banjo")[0]==0
        # Unknown/estimated, large lists, and authored content bypass the cache.
        assert query("fogret")[0]==query("fogret")[0]==1
        page.evaluate("document.querySelector('#range').value='100'")
        assert query("forget")[0]==1
        assert page.evaluate("memoCalls.at(-1).rows")>512
        assert query("forget")[0]==1
        page.evaluate("""()=>{document.querySelector('#kind').value='My lyric lines';
          document.querySelector('#pad').value='I see the night\\nI want the light';}""")
        first,old=query("bright");assert first==1
        page.evaluate("document.querySelector('#pad').value='I lost my sight'")
        second,new=query("bright");assert second==1 and new!=old
        assert any("sight" in x[0] for x in new["rows"])
        page.evaluate("""()=>{document.querySelector('#kind').value='Words';document.querySelector('#range').value='24';}""")
        query("light")
        page.evaluate("document.querySelector('#readAs').value='night'")
        assert query("light")[0]==query("light")[0]==1
        page.evaluate("""()=>{document.querySelector('#readAs').value='';
          const select=document.querySelector('#theme');
          select.value=select.querySelector('optgroup option').value;
          document.querySelector('#themeToggle').checked=true;}""")
        assert query("light")[0]==query("light")[0]==1


@pytest.mark.parametrize("scope",["","phone/"])
def test_ranking_invariant_full_response_p398(browser,site_url,scope):
    """Keep the complete original response, not just the result count."""
    from pathlib import Path
    proof=json.loads((Path(ROOT)/"docs/ranking-invariant-p398.json").read_text())
    fmt=scope or "primary"
    cases=next(r["data"] for r in proof if (r["pair"],r["format"],r["variant"])==(1,fmt,"baseline"))
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        page.evaluate("""async()=>{await SoundSearch.run('love',{focus:'End rhyme',mode:'Related words only'});}""")
        ctx.set_offline(True)
        page.evaluate("""async cases=>{
          const digest=async obj=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',
            new TextEncoder().encode(JSON.stringify(obj)))),v=>v.toString(16).padStart(2,'0')).join('');
          for(const c of cases){
            const r=await SoundSearch.run(c.q,{focus:'Vowel echoes',...c.o});
            if(r.rows.length!==c.count||r.phraseError!==c.phraseError||await digest(r)!==c.sha256)
              throw Error("Exact ranking response changed "+c.q+" "+JSON.stringify(c.o));
          }
        }""",cases)


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_ordinary_pos_p400(browser,site_url,scope):
    from pathlib import Path
    entries=json.loads((Path(ROOT)/"docs/lexical-quality-sources-p400.json").read_text())["entries"]
    queries={"admin":"maddening","admins":"wins","reperfusion":"fusion","reconnect":"connect",
             "reconnects":"connects","whereby":"buy","drive-by":"buy",
             "criss-cross":"cross","bake-offs":"coughs","get-well":"well"}
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=connect")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.evaluate("""async ({entries,queries})=>{
          const {W}=soundData(),base={kind:"Words",focus:"End rhyme",range:100,mode:"Rhymes only"};
          for(const [word,e] of Object.entries(entries)){
            const rec=W.info.get(word);
            const expected=[e.phones,...(e.alternate_phones||[])].map(p=>p.split(" "));
            if(rec.conf!=="dict"||JSON.stringify(rec.prons)!==JSON.stringify(expected)||
               JSON.stringify(rec.pos)!==JSON.stringify([...e.pos].sort()))throw Error("record "+word);
            for(const pos of e.pos){
              const r=await SoundSearch.run(queries[word],{...base,pos});
              if(!r.rows.some(x=>x.word===word)||r.rows.some(x=>!x.record.pos.includes(pos)))
                throw Error("filter "+word+" "+pos+" "+queries[word]);
            }
          }
        }""",{"entries":entries,"queries":queries})


@pytest.mark.parametrize("scope", ["", "phone/"])
def test_reviewed_ordinary_possessive_p404(browser,site_url,scope):
    from pathlib import Path
    entries=json.loads((Path(ROOT)/"docs/lexical-quality-sources-p404.json").read_text())["entries"]
    queries={"trustees'":"trees","reports'":"courts","resorts'":"courts","report's":"courts",
             "resort's":"courts","baseball's":"calls","cashier's":"years","premier's":"years"}
    with browser.new_context(viewport={"width":360,"height":800},has_touch=True) as ctx:
        page=ctx.new_page();page.goto(site_url+scope+"?w=trees")
        expect(page.locator("#status")).to_have_attribute("data-state","done",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller");ctx.set_offline(True)
        page.evaluate("""async ({entries,queries})=>{
          const {W}=soundData(),base={kind:"Words",focus:"End rhyme",range:0,mode:"Rhymes only",pos:"n"};
          for(const [word,e] of Object.entries(entries)){
            const rec=W.info.get(word),expected=[e.phones,...(e.alternate_phones||[])].map(p=>p.split(" "));
            if(rec.conf!=="dict"||JSON.stringify(rec.prons)!==JSON.stringify(expected)||
               JSON.stringify(rec.pos)!=='["n"]'||W.lex.caseOnly.has(word))throw Error("record "+word);
            const r=await SoundSearch.run(queries[word],base);
            if(!r.rows.some(x=>x.word===word&&x.strength===100)||r.rows.some(x=>!x.record.pos.includes("n")))
              throw Error("filter "+word+" "+queries[word]);
          }
        }""",{"entries":entries,"queries":queries})
