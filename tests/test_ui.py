import os, re, pytest
from playwright.sync_api import sync_playwright, expect
SHOTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "screenshots")
SIZES = {"mobile": (375, 812), "tablet": (768, 1024), "desktop": (1366, 900)}

@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(); yield b; b.close()

@pytest.fixture(params=list(SIZES))
def page(request, browser):
    w, h = SIZES[request.param]
    ctx = browser.new_context(viewport={"width": w, "height": h}); pg = ctx.new_page()
    errors = []; pg.on("pageerror", lambda e: errors.append(e))
    pg.size_name = request.param; yield pg
    ctx.close(); assert not errors, errors

def shot(pg, name): pg.screenshot(path=os.path.join(SHOTS, f"{pg.size_name}-{name}.png"), full_page=True)

def test_results(page, base_url):
    page.goto(base_url); shot(page, "initial")
    page.fill("#q", "silver"); page.click("#go")
    expect(page.locator('.tier[data-tier="perfect"]')).to_be_visible()
    expect(page.locator(".w", has_text="quicksilver")).to_be_visible()
    assert page.locator('.group h3').count() >= 2
    w = page.evaluate("document.documentElement.scrollWidth"); assert w <= SIZES[page.size_name][0]
    shot(page, "results")

def test_autosuggest_and_keyboard(page, base_url):
    page.goto(base_url); page.type("#q", "oran", delay=30)
    expect(page.locator('#sug li[data-w="orange"]')).to_be_visible(); shot(page, "autosuggest")
    page.keyboard.press("ArrowDown"); assert page.input_value("#q").startswith("oran")
    page.locator('#sug li[data-w="orange"]').dispatch_event("mousedown")
    expect(page.locator("#status")).to_have_attribute("data-state", re.compile("done|empty"))
    assert page.input_value("#q") == "orange"

def test_filters_ui(page, base_url):
    page.goto(base_url + "/?w=cat"); expect(page.locator("#status")).to_have_attribute("data-state", "done")
    page.locator("#filters summary").click()
    page.select_option("#syl", "1")
    expect(page.locator(".tier[data-tier=perfect] .group h3")).to_have_text("1 syllable")
    expect(page.locator(".tier[data-tier=slant]")).to_have_count(0)
    page.click(".w >> nth=0"); expect(page.locator("#status")).to_have_attribute("data-state", re.compile("done|empty"))

def test_loading_state(page, base_url):
    held = []
    page.route("**/api/rhymes*", lambda r: held.append(r))  # hold the request open
    page.goto(base_url); page.fill("#q", "night"); page.click("#go")
    expect(page.locator("#status")).to_have_attribute("data-state", "loading")
    expect(page.locator(".skel").first).to_be_visible(); shot(page, "loading")
    page.wait_for_function("true"); assert held; held[0].continue_()
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=10000)


def test_reduced_motion_in_search_and_suggestions(page, base_url):
    page.emulate_media(reduced_motion="reduce")
    page.goto(base_url + "/?w=night")
    expect(page.locator("#status")).to_have_attribute("data-state", "done")
    assert page.locator("html").evaluate("el => getComputedStyle(el).scrollBehavior") == "auto"
    tier = page.locator(".tier").first
    assert tier.evaluate("el => getComputedStyle(el).animationName") == "none"

    page.fill("#q", "oran")
    expect(page.locator('#sug li[data-w="orange"]')).to_be_visible()
    assert page.locator("#sug").evaluate("el => getComputedStyle(el).animationName") == "none"
    page.keyboard.press("ArrowDown")
    expect(page.locator("#sug li[aria-selected=true]")).to_have_count(1)

    page.emulate_media(reduced_motion="no-preference")
    assert page.locator("html").evaluate("el => getComputedStyle(el).scrollBehavior") == "smooth"
    assert tier.evaluate("el => getComputedStyle(el).animationName") == "fade"


def test_empty_state(page, base_url):
    page.goto(base_url); page.locator("#filters summary").click(); page.fill("#maxl", "2"); page.fill("#q", "orange"); page.click("#go")
    expect(page.locator("#empty")).to_be_visible()
    assert page.locator("#empty").evaluate("el=>getComputedStyle(el,'::before').content") in ("none","normal")
    assert page.locator("#empty").evaluate("el=>getComputedStyle(el).fontFamily===getComputedStyle(document.body).fontFamily")
    shot(page, "empty")

def test_error_states(page, base_url):
    page.goto(base_url); page.click("#go")
    expect(page.locator(".err")).to_contain_text("enter a word"); shot(page, "error-blank")
    page.route("**/api/rhymes*", lambda r: r.fulfill(status=500, content_type="application/json", body='{"error":"internal error"}'))
    page.fill("#q", "cat"); page.click("#go"); expect(page.locator(".err")).to_contain_text("internal error"); shot(page, "error-server")
    page.unroute("**/api/rhymes*"); page.route("**/api/rhymes*", lambda r: r.abort())
    page.fill("#q", "dog"); page.click("#go"); expect(page.locator(".err")).to_be_visible(); shot(page, "error-network")

def test_beige_contrast_at_360(page, base_url):
    if page.size_name != "mobile": return
    page.set_viewport_size({"width": 360, "height": 740})
    page.goto(base_url + "/?w=snow")
    expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    ratios = page.evaluate("""() => {
      const L = css => { const [r,g,b] = css.match(/\\d+/g).map(Number).slice(0,3).map(v => { v/=255; return v<=0.04045 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); }); return 0.2126*r+0.7152*g+0.0722*b; };
      const ratio = (fg, bg) => { const a=L(fg), b=L(bg); return (Math.max(a,b)+0.05)/(Math.min(a,b)+0.05); };
      const cs = el => getComputedStyle(el);
      const word = cs(document.querySelector(".tier .w"));
      const rows = [...document.querySelectorAll(".tier .rhyme-row")].slice(0, 2);
      const outlines = rows.map(cs), ordinalColors = rows.map(r => cs(r.querySelector(".rhyme-rank")).color);
      const body = cs(document.body), h1 = cs(document.querySelector('h1')), sub = cs(document.querySelector('.sub')), go = cs(document.querySelector('#go'));
      return {
        text: ratio(body.color, body.backgroundColor),
        title: ratio(h1.color, body.backgroundColor),
        muted: ratio(sub.color, body.backgroundColor),
        button: ratio(go.color, go.backgroundColor),
        wordOutline: Math.min(...outlines.map(r => ratio(r.borderTopColor, r.backgroundColor))),
        wordText: Math.min(...outlines.map(r => ratio(word.color, r.backgroundColor))),
        ordinal: Math.min(...outlines.map((r, i) => ratio(ordinalColors[i], r.backgroundColor))),
        differentRows: outlines.length === 2 && outlines[0].backgroundColor !== outlines[1].backgroundColor,
        width: document.documentElement.scrollWidth
      };
    }""")
    assert ratios["text"] >= 4.5 and ratios["title"] >= 4.5 and ratios["muted"] >= 4.5 and ratios["button"] >= 4.5, ratios
    assert ratios["wordOutline"] >= 3 and ratios["wordText"] >= 4.5 and ratios["ordinal"] >= 4.5, ratios
    assert ratios["differentRows"], ratios
    assert ratios["width"] <= 360
    page.goto(base_url + "/#pad")
    verse = "saved on this device\nstill here"
    page.fill("#pad", verse)
    assert page.evaluate("localStorage.getItem('rhymer-pad')") == verse
    page.reload()
    expect(page.locator("#pad")).to_have_value(verse)
    assert page.evaluate("document.documentElement.scrollWidth") <= 360

def assert_word_outline(loc):
    assert loc.is_visible()
    styles = loc.evaluate("""el => {
      const s = getComputedStyle(el);
      return [s.borderTopStyle, parseFloat(s.borderTopWidth), s.borderTopColor];
    }""")
    assert styles[0] in ("solid", "dashed") and styles[1] >= 1
    assert styles[2] not in ("transparent", "rgba(0, 0, 0, 0)")


def test_beige_word_outlines(page, base_url):
    page.goto(base_url)
    assert page.locator("body").evaluate("""el => {
      const {backgroundColor, backgroundImage} = getComputedStyle(el);
      return [backgroundColor, backgroundImage];
    }""") == ["rgb(216, 198, 171)", "none"]
    page.fill("#q", "nigh")
    suggestion = page.locator('#sug li[data-w="night"]')
    expect(suggestion).to_be_visible()
    assert_word_outline(suggestion)
    page.keyboard.press("ArrowDown")
    assert_word_outline(suggestion)
    page.fill("#q", "night")
    page.click("#go")
    expect(page.locator("#status")).to_have_attribute("data-state", "done")
    assert_word_outline(page.locator('.tier .rhyme-row').filter(has=page.locator('.w[data-w="light"]')).first)
    page.locator("#historyBox summary").click()
    assert_word_outline(page.get_by_role("button", name="night", exact=True).and_(page.locator(".recent-word")))
    assert page.evaluate("document.documentElement.scrollWidth") <= SIZES[page.size_name][0]


def test_theme(page, base_url):
    page.goto(base_url + "/?w=cat"); expect(page.locator("#status")).to_have_attribute("data-state", "done")
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(216, 198, 171)"
    assert page.evaluate("getComputedStyle(document.querySelector('h1')).color") == "rgb(43, 32, 22)"
    assert page.evaluate("getComputedStyle(document.body).color") == "rgb(33, 25, 16)"
    assert "Fraunces" in page.evaluate("getComputedStyle(document.querySelector('h1')).fontFamily")
    assert page.locator(".logo").is_visible()
    r = page.evaluate("getComputedStyle(document.querySelector('.rhyme-row')).borderRadius"); assert float(r.rstrip("px")) >= 8
    assert page.evaluate("getComputedStyle(document.querySelector('.tier')).boxShadow") != "none"

# ---- songwriting UI ----
VERSE = "I walked along the lonely shore\nThe waves were crashing at my feet\nI couldn't take it anymore\nMy heart was skipping every beat\n\nSilver moon and orange sky\nWatch the city lights go by"

def test_tabs(page, base_url):
    page.goto(base_url)
    for t in ("line", "pad", "rhymes"):
        page.click(f"#t-{t}"); expect(page.locator(f"#tab-{t}")).to_be_visible()
        expect(page.locator(f"#t-{t}")).to_have_attribute("aria-selected", "true")
        for o in {"rhymes", "line", "pad"} - {t}: expect(page.locator(f"#tab-{o}")).to_be_hidden()
    page.goto(base_url + "/#pad"); expect(page.locator("#tab-pad")).to_be_visible()

def test_theme_toggle(page, base_url):
    page.goto(base_url + "/?w=night")
    expect(page.locator("#results .w[data-w=light]")).to_be_visible()
    expect(page.locator("#themeToggle")).not_to_be_checked()
    page.locator(".switch").click()
    expect(page.locator("#themeToggle")).to_be_checked()
    expect(page.locator("#theme")).to_have_value("related")
    expect(page.locator("#results .w[data-w=light].on")).to_be_visible()
    expect(page.locator("#results .w[data-w=evening], #relCard, #bsToggle")).to_have_count(0)
    page.select_option("#theme", "night")
    expect(page.locator(".tier .w.on[data-w=light]")).to_be_visible()
    page.check("#themeOnly")
    expect(page.locator(".tier .w:not(.on)")).to_have_count(0)
    page.reload()
    expect(page.locator("#themeToggle")).to_be_checked()
    expect(page.locator("#theme")).to_have_value("night")
    page.locator(".switch").click()
    expect(page.locator("#theme")).to_be_disabled()
    expect(page.locator(".tier .w.on")).to_have_count(0)

def test_line_helper(page, base_url):
    page.goto(base_url + "/#line"); page.click("#lineGo"); expect(page.locator("#lineStatus .err")).to_be_visible()
    page.click("#lineSample"); expect(page.locator("#lineStatus")).to_have_attribute("data-state", "done")
    expect(page.locator("#lineStatus")).to_contain_text("needs 3 more syllables")
    sups = page.locator('#lineOut .tier[data-tier="perfect"] .sugw sup').all_inner_texts(); assert sups and set(sups) == {"3"}
    assert page.locator(".mrow").count() == 2 and page.locator(".mw").count() >= 10
    page.wait_for_timeout(350); shot(page, "line-helper")
    first = page.locator('#lineOut .tier[data-tier="perfect"] .sugw').first; w = first.get_attribute("data-w"); first.click()
    expect(page.locator("#curLine")).to_have_value("My heart was skipping " + w)
    expect(page.locator("#lineStatus")).to_contain_text("already as long")
    assert page.evaluate("document.documentElement.scrollWidth") <= SIZES[page.size_name][0]

def test_lyrics_pad(page, base_url):
    page.goto(base_url + "/#pad"); page.fill("#pad", VERSE)
    expect(page.locator("#scheme")).to_contain_text("ABAB AA")
    expect(page.locator("#padLines .syl")).to_have_count(6)
    assert page.locator("#padLines .syl").all_inner_texts()[:2] == ["8", "8"]
    expect(page.locator("#padStats")).to_contain_text("6 lines"); expect(page.locator("#padSaved")).to_have_text("Saved")
    page.wait_for_timeout(350); shot(page, "lyrics-pad")
    page.reload(); expect(page.locator("#pad")).to_have_value(VERSE); expect(page.locator("#scheme")).to_contain_text("ABAB AA")
    page.locator('.endw[data-w="feet"]').click(); expect(page.locator("#tab-rhymes")).to_be_visible()
    expect(page.locator("#q")).to_have_value("feet"); expect(page.locator('.w[data-w="beat"]').first).to_be_visible()
    page.goto(base_url + "/#pad"); page.once("dialog", lambda d: d.accept()); page.click("#padClear")
    expect(page.locator("#pad")).to_have_value(""); expect(page.locator("#padStats")).to_contain_text("will appear here")

def test_word_bank_suno_scheme_and_multis(page, base_url):
    page.goto(base_url + "/?w=nation"); expect(page.locator("#status")).to_have_attribute("data-state", "done", timeout=30000)
    page.locator("#filters summary").click()
    page.select_option("#match", "2")
    expect(page.locator("#status")).to_contain_text("multi-syllable ×2+")
    sups = page.locator('#results > .tier .w sup').all_inner_texts()
    assert sups and all(s.startswith("×") and int(s[1:]) >= 2 for s in sups)
    assert page.locator('#results > .tier[data-tier="slant"]').count() == 0
    word = page.locator('#results > .tier .w').first.get_attribute("data-w")
    page.locator('#results > .tier .star').first.click()
    expect(page.locator("#bankCount")).to_have_text("1")
    page.locator("#bankBox").evaluate("el => el.open = true")
    assert word in page.locator("#bankList").inner_text()
    page.goto(base_url + "/#pad")
    page.fill("#pad", "[Verse 1]\nkeep this line")
    page.locator("#padBankBox").evaluate("el => el.open = true")
    page.locator("#padBank .bins").click()
    expect(page.locator("#pad")).to_have_value("[Verse 1]\nkeep this line " + word)
    assert page.evaluate("localStorage.getItem('rhymer-pad')").startswith("[Verse 1]\nkeep this line")
    page.once("dialog", lambda d: d.accept()); page.click("#padClear")
    expect(page.locator("#pad")).to_have_value("")
    assert page.evaluate("localStorage.getItem('rhymer-bank')") and word in page.evaluate("localStorage.getItem('rhymer-bank')")
    page.click('[data-tag="Chorus"]')
    expect(page.locator("#pad")).to_have_value("[Chorus]\n")
    page.fill("#pad", "[Chorus]\nlet it go\n\n[Verse 1]\nthrough the snow")
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.click("#padSuno")
    expect(page.locator("#padSaved")).to_have_text("Suno copy")
    assert page.evaluate("navigator.clipboard.readText()") == page.locator("#pad").input_value()
    with page.expect_download() as dl:
        page.click("#padSunoDl")
    got = dl.value
    assert got.suggested_filename == "lyrics-suno.txt"
    assert open(got.path(), encoding="utf-8").read() == page.locator("#pad").input_value()
    expect(page.locator("#scheme")).to_contain_text("A A")
    expect(page.locator("#padLines .stag")).to_have_count(2)
    page.fill("#pad", "the cat\nthe dog\nthe hat\nthe log")
    page.fill("#padPlan", "AABB")
    expect(page.locator(".pnote").first).to_contain_text("should rhyme")
    expect(page.locator(".plan-miss").first).to_be_visible()
    page.fill("#padPlan", "ABAB")
    expect(page.locator(".plan-hit").first).to_be_visible()
    expect(page.locator(".pnote")).to_have_count(0)
    page.fill("#padPlan", "nope")
    expect(page.locator(".pnote")).to_contain_text("A through H")
    if page.size_name == "mobile":
        page.set_viewport_size({"width": 360, "height": 740})
        page.locator("#bankBox").evaluate("el => el.open = true")
        page.locator("#padBankBox").evaluate("el => el.open = true")
        assert page.evaluate("document.documentElement.scrollWidth") <= 360

def test_lyrics_pad_error(page, base_url):
    page.route("**/api/analyze", lambda r: r.fulfill(status=500, content_type="application/json", body='{"error":"internal error"}'))
    page.goto(base_url + "/#pad"); page.fill("#pad", "hello world")
    expect(page.locator("#padStats .err")).to_contain_text("internal error")


# ---- related rhymes + AI line writer (worker mocked) ----
import json as _json
AI_LINES = ["The world is hushed and white below", "I feel the bitter winter wind blow", "The city sleeps in frozen light",
            "Our footprints fading as we go", "Feeling the winter in my bones", "walking through the falling snow"]

BRAINSTORM = {"perfect": ["glow", "tableau", "zzqx"], "multi": ["let it go", "overflow"], "slant": ["cold"], "phrases": ["white glow", "below zero", "banana bread"]}

def _ai_body(route):
    from urllib.parse import urlparse, parse_qs
    q = parse_qs(urlparse(route.request.url).query).get("q")
    return _json.loads(q[0] if q else (route.request.post_data or "{}"))

def mock_ai(page, lines=AI_LINES, status=200, seen=None, bs=BRAINSTORM):
    def h(route):
        body = _ai_body(route)
        if "brainstorm" in route.request.url:
            if bs is None: return route.fulfill(status=503, content_type="application/json", body='{"error":"not configured"}')
            return route.fulfill(status=200, content_type="application/json", body=_json.dumps({**bs, "model": "@cf/meta/mock"}))
        if seen is not None: seen.append(body)
        if status != 200: return route.fulfill(status=status, content_type="application/json", body=_json.dumps({"error": "AI service error"}))
        out = [l for l in lines if l not in body.get("exclude", [])] or ["A brand new line that ends in glow"]
        route.fulfill(status=200, content_type="application/json", body=_json.dumps({"lines": out[:30], "model": "@cf/meta/mock", "ms": 5}))
    page.route("**/api/ai/**", h)

def test_themed_search_does_not_call_cloud_brainstorm(page, base_url):
    page.add_init_script("localStorage.setItem('rhymer-bs', '1')")
    seen = []
    page.on("request", lambda request: seen.append(request.url))
    page.goto(base_url + "/?w=snow")
    page.locator(".switch").click()
    expect(page.locator("#results .w[data-w=glow].on")).to_be_visible()
    expect(page.locator("#relCard, #bsToggle, #results [data-w=cold]")).to_have_count(0)
    assert not any("api/related" in url or "/brainstorm" in url for url in seen)



def test_ai_line_writer(page, base_url):
    seen = []; mock_ai(page, seen=seen)
    page.goto(base_url + "/#line"); page.click("#aiGo"); expect(page.locator("#aiLine .err")).to_contain_text("Write a lyric line")
    page.fill("#prevLine", "walking through the falling snow"); page.select_option("#aiLine .aimood", "love"); page.click("#aiGo")
    expect(page.locator("#aiLine")).to_have_attribute("data-state", "done")
    expect(page.locator("#aiGo")).to_have_text("AI write lines")
    expect(page.locator("#aiLine .aihead h2")).to_have_text("AI lines")
    tiers = [t.lower() for t in page.locator("#aiLine .ail .tb:not(.tx)").all_inner_texts()]
    assert tiers[:3] == ["perfect"] * 3 and "repeat" not in tiers and "none" not in tiers, tiers
    scores = [int(t) for t in page.locator("#aiLine .ail .sc").all_inner_texts()]; assert scores == sorted(scores, reverse=True) and scores[0] >= 60
    texts = page.locator("#aiLine .ail .txt").all_inner_texts(); assert "walking through the falling snow" not in texts and "The city sleeps in frozen light" not in texts
    b = seen[0]; assert b["line"] == "walking through the falling snow" and b["mood"] == "love" and b["end_word"] == "snow" and b["count"] == 24
    assert b["syllables"] == 7 and "glow" in b["rhymes"] and "exclude" not in b and "calling" in b["echo"]["words"] and "DUM" in b["rhythm"]
    expect(page.locator("#aiLine .aistatus")).to_contain_text("AI candidates")
    page.wait_for_timeout(350); shot(page, "ai-lines")
    page.locator("#aiLine .cp").first.click(); expect(page.locator("#aiLine .cp").first).to_have_text("Copied ✓")
    n = page.locator("#aiLine .ail").count()
    page.click("#aiLine .aimore"); expect(page.locator("#aiLine .ail")).to_have_count(n + 1)
    assert len(seen) == 2 and len(seen[1]["exclude"]) == 6 and seen[1]["seed"] == 1

def test_ai_fallback(page, base_url):
    mock_ai(page, status=502)
    page.goto(base_url + "/#line"); page.fill("#prevLine", "walking through the falling snow"); page.click("#aiGo")
    expect(page.locator("#aiLine")).to_have_attribute("data-state", "fallback")
    expect(page.locator("#aiLine .note")).to_contain_text("AI unavailable"); expect(page.locator("#aiLine .fbw").first).to_be_visible()
    page.wait_for_timeout(300); shot(page, "ai-fallback")
    page.unroute("**/api/ai/**"); page.context.set_offline(True)
    page.click("#aiGo"); expect(page.locator("#aiLine .note")).to_contain_text("offline"); page.context.set_offline(False)

def test_ai_lyrics_pad(page, base_url):
    seen = []; mock_ai(page, seen=seen)
    page.goto(base_url + "/#pad"); page.fill("#pad", "Cold wind across the frozen lake\nwalking through the falling snow"); page.click("#padAI")
    expect(page.locator("#aiPad")).to_have_attribute("data-state", "done")
    expect(page.locator("#padAI")).to_have_text("AI next line")
    expect(page.locator("#aiPad .aihead h2")).to_have_text("AI lines")
    assert seen[0]["line"] == "walking through the falling snow" and seen[0]["context"] == "Cold wind across the frozen lake"
    page.locator("#aiPad .ins").first.click()
    expect(page.locator("#pad")).to_have_value("Cold wind across the frozen lake\nwalking through the falling snow\nThe world is hushed and white below")
    expect(page.locator("#scheme")).to_contain_text("ABB"); expect(page.locator("#density")).to_contain_text("Rhyme density")
    page.wait_for_timeout(300); shot(page, "ai-pad")


def test_brand_and_keyboard_access(page, base_url):
    page.goto(base_url)
    brand = "Words That Kind of Sound Similar . Com"
    expect(page).to_have_title(brand)
    expect(page.get_by_role("heading", level=1)).to_have_text(brand)
    assert page.evaluate("document.documentElement.scrollWidth") <= SIZES[page.size_name][0]
    page.locator("#t-rhymes").focus()
    page.keyboard.press("ArrowRight")
    expect(page.locator("#t-line")).to_be_focused()
    expect(page.locator("#tab-line")).to_be_visible()
    page.keyboard.press("End")
    expect(page.locator("#t-pad")).to_be_focused()
    expect(page.locator("#tab-pad")).to_be_visible()
    page.keyboard.press("Home")
    expect(page.locator("#tab-rhymes")).to_be_visible()
    field = page.get_by_role("combobox", name="Word", exact=True)
    field.fill("oran")
    expect(field).to_have_attribute("aria-expanded", "true")
    field.press("ArrowDown")
    selected = page.locator("#sug [aria-selected=true]")
    name = selected.inner_text()
    assert field.input_value() == "oran"
    field.press("Enter")
    expect(field).to_have_value(name)
    expect(field).to_have_attribute("aria-expanded", "false")
    expect(page.locator("#status")).to_have_attribute("data-state", re.compile("done|empty"))


def test_existing_lyrics_and_word_bank_survive_brand_change(page, base_url):
    page.goto(base_url)
    page.evaluate("""() => {
        localStorage.setItem('rhymer-pad', 'A lyric saved in the old app');
        localStorage.setItem('rhymer-bank', JSON.stringify([{text: 'old favorite', kind: 'word'}]));
    }""")
    page.goto(base_url + "/#pad")
    page.reload()
    expect(page.locator("#pad")).to_have_value("A lyric saved in the old app")
    expect(page.locator("#padBankCount")).to_have_text("1")
    page.locator("#padBankBox summary").click()
    expect(page.locator("#padBank").get_by_text("old favorite", exact=True)).to_be_visible()


def test_old_sound_alikes_preference_cannot_add_coined_spellings(page, base_url):
    page.add_init_script("localStorage.setItem('rhymer-sound-alikes', '1')")
    page.goto(base_url + "/?w=night")
    expect(page.locator("#results [data-w=light]")).to_be_visible()
    expect(page.locator("#soundCard, #soundMode, #results [data-w=nyte]")).to_have_count(0)

def test_small_phone_rebrand_does_not_overflow(page, base_url):
    if page.size_name != "mobile":
        return
    page.set_viewport_size({"width": 320, "height": 700})
    page.goto(base_url)
    expect(page.get_by_role("heading", level=1)).to_have_text("Words That Kind of Sound Similar . Com")
    assert page.evaluate("document.documentElement.scrollWidth") <= 320
    page.locator("#q").fill("night")
    page.locator("#go").click()
    expect(page.locator("#results .rhyme-list").first).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth") <= 320


def test_recent_searches_persist_and_clear_without_touching_lyrics(page, base_url):
    page.goto(base_url)
    box=page.locator("#historyBox")
    expect(page.locator("#historyCount")).to_have_text("0")
    for word in ("orange", "silver", "orange"):
        page.locator("#q").fill(word)
        page.locator("#go").click()
        expect(page.locator("#status")).to_have_attribute("data-state", "done")
    page.evaluate("localStorage.setItem('rhymer-pad', 'Keep this line')")
    page.reload()
    expect(page.locator("#historyCount")).to_have_text("2")
    box.locator("summary").click()
    expect(box.locator("[data-history]")).to_have_text(["orange", "silver"])
    box.get_by_role("button", name="silver", exact=True).click()
    expect(page.locator("#q")).to_have_value("silver")
    expect(page.locator("#status")).to_have_attribute("data-state", "done")
    # Direct history search deliberately closes the drawer and puts focus
    # on visible results navigation (P211). Reopen to clear history.
    expect(box).not_to_have_attribute("open", "")
    expect(page.locator("#t-rhymes")).to_be_focused()
    box.locator("summary").click()
    expect(box.get_by_role("button", name="Clear recent searches")).to_be_visible()
    box.get_by_role("button", name="Clear recent searches").click()
    expect(page.locator("#historyCount")).to_have_text("0")
    assert page.evaluate("localStorage.getItem('rhymer-pad')") == "Keep this line"


def test_inside_line_reports_perfect_and_near_pairs(page, base_url):
    page.goto(base_url + "/#pad")
    page.locator("#pad").fill("[Chorus]\nBright light cuts the night\nThe month comes once\nCat cat sleeps")
    expect(page.locator("#internalCount")).to_have_text("4")
    page.locator("#internalBox summary").click()
    rows=page.locator("#internalList li")
    expect(rows).to_have_count(4)
    expect(rows.filter(has_text="bright / light")).to_contain_text("Perfect")
    expect(rows.filter(has_text="month / once")).to_contain_text("Near")
    expect(rows.filter(has_text="cat / cat")).to_have_count(0)


def test_fields_and_tickets_keep_close_but_not_loose_rhymes(page, base_url):
    page.goto(base_url + "/?w=fields")
    for word in ("shields", "yields", "wields"):
        expect(page.locator(f'#results > .tier[data-tier="perfect"] [data-w="{word}"]')).to_be_visible()
    expect(page.locator('#results > .tier[data-tier="near"] [data-w="feels"]')).to_be_visible()
    expect(page.locator('#results [data-w=please], #results [data-w=shieldz], #showSlant')).to_have_count(0)
    page.get_by_role("combobox", name="Word").fill("tickets")
    page.get_by_role("button", name="Find rhymes").click()
    expect(page.locator("#results .tier[data-tier=perfect] [data-w=crickets]")).to_be_visible()
    expect(page.locator("#results .tier[data-tier=near] [data-w=biscuits]")).to_be_visible()
    expect(page.locator("#results .tier[data-tier=slant]")).to_have_count(0)

def test_unknown_words_do_not_get_guessed_rhymes(page, base_url):
    page.goto(base_url + "/?w=glorbify")
    expect(page.locator("#empty")).to_contain_text("No verified pronunciation")
    expect(page.locator("#results .rhyme-row")).to_have_count(0)



def test_numbered_rhyme_rows_and_common_shortlist(page, base_url):
    page.emulate_media(reduced_motion="reduce")
    page.goto(base_url + "/?w=forget")
    expect(page.locator("#status")).to_have_attribute("data-state", "done")
    results = page.locator("#results")
    ranks = results.locator(".rhyme-rank")
    assert list(map(int, ranks.all_text_contents())) == list(range(1, ranks.count() + 1))
    assert results.locator(".rhyme-row .w").count() > 30

    common = page.get_by_role("button", name="30 common rhymes")
    common.click()
    expect(common).to_have_attribute("aria-pressed", "true")
    expect(results.locator(".tier[data-tier=perfect] h2")).to_contain_text("Perfect")
    expect(results.locator(".rhyme-row")).to_have_count(30)
    assert list(map(int, ranks.all_text_contents())) == list(range(1, 31))
    words = results.locator(".rhyme-row .w").evaluate_all("(els) => els.map(el => el.dataset.w)")
    assert len(words) == len(set(words)) and {"get", "debt", "regret", "silhouette"} <= set(words)
    assert not {"et", "non-jet", "brett", "annette", "tibet", "burnett", "gillette"}.intersection(words)

    # Read order matches the ranking: left-to-right on desktop, top-to-bottom on phone.
    rows = results.locator(".rhyme-row")
    first, second = rows.nth(0).bounding_box(), rows.nth(1).bounding_box()
    assert first["height"] >= 48
    if page.size_name == "mobile":
        assert first["x"] == second["x"] and second["y"] >= first["y"] + first["height"] + 6
    else:
        assert abs(first["y"] - second["y"]) < 1 and second["x"] > first["x"]
    assert page.evaluate("document.documentElement.scrollWidth") <= SIZES[page.size_name][0]

    first_save = rows.first.get_by_role("button", name="Save to word bank")
    first_save.click()
    expect(rows.first.get_by_role("button", name="Remove from word bank")).to_have_attribute("aria-pressed", "true")
    page.get_by_role("button", name="Full results").click()
    assert rows.count() > 30

    # Switching view with text still in the search box searches the new word.
    page.get_by_role("combobox", name="Word").fill("orange")
    common.click()
    expect(page.locator("#status")).to_contain_text("orange")
    expect(results.locator('.tier[data-tier="near"] [data-w="porridge"]')).to_be_visible()
    expect(results.locator('.tier[data-tier="perfect"]')).to_have_count(0)


def test_opening_home_restores_last_word_and_shortlist(page, base_url):
    page.goto(base_url)
    page.get_by_role("button", name="30 common rhymes").click()
    page.get_by_role("combobox", name="Word").fill("forget")
    page.get_by_role("button", name="Find rhymes").click()
    expect(page.locator("#results .rhyme-row")).to_have_count(30)
    fresh = page.context.new_page()
    fresh.goto(base_url)
    expect(fresh.get_by_role("combobox", name="Word")).to_have_value("forget")
    expect(fresh.get_by_role("button", name="30 common rhymes")).to_have_attribute("aria-pressed", "true")
    expect(fresh.locator("#results .rhyme-row")).to_have_count(30)
    fresh.goto(base_url + "/?w=tickets")
    expect(fresh.get_by_role("combobox", name="Word")).to_have_value("tickets")
    expect(fresh.locator("#results .tier[data-tier=near] [data-w=biscuits]")).to_be_visible()
    fresh.locator("#historyBox summary").click()
    fresh.get_by_role("button", name="Clear recent searches").click()
    fresh.goto(base_url)
    expect(fresh.get_by_role("combobox", name="Word")).to_have_value("")
    fresh.close()


def test_long_scheme_wraps_on_phone(browser, base_url):
    page = browser.new_page(viewport={"width": 360, "height": 760}, has_touch=True)
    page.goto(base_url + "/#pad")
    page.fill("#padPlan", "ABAB")
    song = "night\ncat\nlight\nhat\n" * 125
    page.fill("#pad", song)
    expect(page.locator("#scheme b")).to_have_text("ABAB" * 125, timeout=15000)
    expect(page.locator("#padStats")).to_contain_text("500 lines")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    expect(page.locator("#pad")).to_have_value(song)
    page.close()


def test_legacy_bank_direct_search_preserves_draft_and_private_line(page, base_url):
    page.goto(base_url + "/?w=night")
    expect(page.locator("#status")).to_have_attribute("data-state","done")
    page.click("#t-pad")
    line="Private draft ending in light"
    page.fill("#pad",line)
    page.evaluate("text=>bankToggle(text,'line')",line)
    page.locator("#padBankBox summary").click()
    page.locator("#padBank").get_by_role("button",name="Find rhymes for "+line,exact=True).click()
    expect(page.locator("#tab-rhymes")).to_be_visible()
    expect(page.locator("#q")).to_have_value("light")
    expect(page.locator("#status")).to_have_attribute("data-state","done")
    expect(page.locator("#t-rhymes")).to_be_focused()
    assert "Private" not in page.url
    page.click("#t-pad")
    expect(page.locator("#pad")).to_have_value(line)
