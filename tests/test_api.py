import json, urllib.request, urllib.error, pytest
def get(base, path):
    try:
        with urllib.request.urlopen(base + path) as r: return r.status, r.read(), r.headers
    except urllib.error.HTTPError as e: return e.code, e.read(), e.headers

def test_health(base_url):
    c, b, _ = get(base_url, "/api/health"); assert c == 200 and json.loads(b)["words"] > 120000
def test_rhymes(base_url):
    c, b, headers = get(base_url, "/api/rhymes?word=Silver&syllables=3&limit=10"); d = json.loads(b)
    assert c == 200 and d["word"] == "silver" and "elapsed_ms" in d
    wall, cpu = headers["Server-Timing"].split(", ")
    assert wall == f"rhyme;dur={d['elapsed_ms']:.2f}"
    assert cpu.startswith("rhyme-cpu;dur=")
    assert headers.get("X-Rhyme-Context-Switches") is None
    cpu_ms = float(cpu.removeprefix("rhyme-cpu;dur="))
    assert cpu_ms >= 0 and d["elapsed_ms"] >= 0
    status = headers.get("X-Rhyme-Timing-Clock-Status")
    if cpu_ms > d["elapsed_ms"]:
        # Independent clocks are not forced into a physically plausible range.
        # A reported disagreement must be explicitly identified, not rounded away.
        expected = f"cpu-exceeds-wall; excess-ms={cpu_ms-d['elapsed_ms']:.2f}"
        assert status == expected or (status and status.startswith(expected + "; raw-wall-ms="))
        if "; raw-wall-ms=" in status:
            assert float(status.split("; raw-wall-ms=",1)[1]) >= 0
    else:
        assert status is None
    assert all(x["syllables"] == 3 for x in d["perfect"] + d["near"] + d["slant"])
@pytest.mark.parametrize("cpu_ns,raw_ns", [(500_000_000, 563_990_000),
                                             (563_960_000, 563_990_000),
                                             (563_960_000, None)])
def test_rhyme_clock_disagreement_is_explicit_p366(base_url, monkeypatch, capsys, cpu_ns, raw_ns):
    import server
    # The real HTTP path still executes the query; inject only the three
    # independently sampled clocks to reproduce the exact hosted discrepancy.
    wall_values = iter((10_000, 563_820_000))
    cpu_values = iter((20_000, 20_000 + cpu_ns))
    raw_values = iter((30_000, 30_000 + raw_ns)) if raw_ns is not None else iter((None,None))
    monkeypatch.setattr(server, "_wall_clock_ns", lambda: next(wall_values))
    monkeypatch.setattr(server, "_cpu_clock_ns", lambda: next(cpu_values))
    monkeypatch.setattr(server, "_raw_wall_clock_ns", lambda: next(raw_values))
    capsys.readouterr()
    c,b,h = get(base_url, "/api/rhymes?word=Silver&syllables=3&limit=10")
    d=json.loads(b)
    assert c==200 and d["word"]=="silver" and d["elapsed_ms"]==563.81
    assert h["Server-Timing"]==f"rhyme;dur=563.81, rhyme-cpu;dur={cpu_ns/1e6:.2f}"
    assert all(x["syllables"]==3 for x in d["perfect"]+d["near"]+d["slant"])
    logs=capsys.readouterr().err.splitlines()
    if cpu_ns==500_000_000:
        assert h.get("X-Rhyme-Timing-Clock-Status") is None and not logs
    else:
        expected="cpu-exceeds-wall; excess-ms=0.15"
        if raw_ns is not None: expected+="; raw-wall-ms=563.99"
        assert h["X-Rhyme-Timing-Clock-Status"]==expected
        assert len(logs)==1
        event=json.loads(logs[0])
        assert event["severity"]=="warning" and event["error_type"]=="TimingClockInconsistency"
        assert event["route"]=="/api/rhymes" and event["function"]=="finish_rhyme_clocks" and event["line"]>0
        assert (event["wall_ms"],event["thread_cpu_ms"])==(563.81,563.96)
        assert event["raw_monotonic_ms"]==(563.99 if raw_ns is not None else None)
        assert "Silver" not in logs[0] and "syllables" not in logs[0]

def test_suggest(base_url):
    c, b, _ = get(base_url, "/api/suggest?q=ora"); assert c == 200 and "orange" in json.loads(b)["suggestions"]
@pytest.mark.parametrize("q,code", [("/api/rhymes", 400), ("/api/rhymes?word=", 400), ("/api/rhymes?word=%3Cscript%3E", 400),
    ("/api/rhymes?word=cat&sort=bogus", 400), ("/api/rhymes?word=cat&pos=xyz", 400), ("/api/rhymes?word=cat&syllables=a", 400),
    ("/api/nope", 404), ("/../server.py", 404), ("/static/../server.py", 404)])
def test_errors(base_url, q, code):
    c, b, _ = get(base_url, q); assert c == code
def test_static(base_url):
    c, b, h = get(base_url, "/"); assert c == 200 and b"Words That Kind of Sound Similar . Com" in b and "text/html" in h["Content-Type"]
    assert get(base_url, "/app.js")[0] == 200 and get(base_url, "/app.css")[0] == 200
def test_oov_api(base_url):
    d = json.loads(get(base_url, "/api/rhymes?word=snorkelbiscuit")[1]); assert d["known"] is False

# ---- songwriting endpoints ----
def post(base, path, body):
    import urllib.request
    req = urllib.request.Request(base + path, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read())

def test_themes_api(base_url):
    c, b, _ = get(base_url, "/api/themes"); d = json.loads(b)
    assert c == 200 and len(d["themes"]) == 20 and d["themes"][0] == {"id": "love", "label": "Love & romance", "size": d["themes"][0]["size"]}

def test_rhymes_theme_api(base_url):
    d = json.loads(get(base_url, "/api/rhymes?word=night&theme=night&theme_only=1")[1])
    assert d["theme"] == "night" and d["perfect"] and all(x["themed"] for x in d["perfect"])
    assert get(base_url, "/api/rhymes?word=night&theme=bogus")[0] == 400

def test_min_match_and_plan_api(base_url):
    d = json.loads(get(base_url, "/api/rhymes?word=nation&min_match=2&limit=20")[1])
    assert d["perfect"] and all(x["matched_syllables"] >= 2 for x in d["perfect"]) and d["near"] == [] and d["slant"] == []
    assert get(base_url, "/api/rhymes?word=nation&min_match=9")[0] == 400
    c, d = post(base_url, "/api/analyze", json.dumps({"text": "[Chorus]\nthe cat\nthe hat", "plan": "AABB"}).encode())
    assert c == 200 and d["scheme"] == "AA" and d["lines"][0]["section"] == "Chorus" and d["plan"] == "AABB"
    assert "\n".join(l["text"] for l in d["lines"]) == "[Chorus]\nthe cat\nthe hat"
    assert post(base_url, "/api/analyze", json.dumps({"text": "the cat", "plan": "nope"}).encode())[0] == 400

def test_analyze_api(base_url):
    import urllib.parse
    d = json.loads(get(base_url, "/api/analyze?text=" + urllib.parse.quote("the cat\nthe hat"))[1]); assert d["scheme"] == "AA"
    c, d = post(base_url, "/api/analyze", json.dumps({"text": "roses are red\nviolets are blue\nsugar is sweet\nand so are you"}).encode())
    assert c == 200 and d["scheme"] == "ABCB" and d["total_lines"] == 4
    assert get(base_url, "/api/analyze")[0] == 400
    assert post(base_url, "/api/analyze", b"not json")[0] == 400 and post(base_url, "/api/analyze", b'{"text": 5}')[0] == 400
    assert post(base_url, "/api/analyze", json.dumps({"text": "x" * 60001}).encode())[0] == 400
    assert post(base_url, "/api/nope", b"{}")[0] == 404

def test_line_api(base_url):
    import urllib.parse
    d = json.loads(get(base_url, "/api/line?" + urllib.parse.urlencode({"prev": "The waves were crashing at my feet", "line": "My heart was skipping", "theme": "love"}))[1])
    assert d["needed"] == 3 and d["theme"] == "love" and all(x["syllables"] == 3 for x in d["suggestions"]["perfect"])
    assert get(base_url, "/api/line?prev=")[0] == 400 and get(base_url, "/api/line?prev=hello&theme=zz")[0] == 400

# ---- related + AI proxy ----
def test_related_api(base_url):
    d = json.loads(get(base_url, "/api/related?word=snow&limit=50")[1])
    assert d["in_vocab"] and "cold" in [x["word"] for x in d["related"]] and d["phrases"]
    assert get(base_url, "/api/related")[0] == 400 and get(base_url, "/api/related?word=%3Cx%3E")[0] == 400
    d = json.loads(get(base_url, "/api/rhymes?word=night&theme=related&theme_only=1")[1])
    assert d["perfect"] and all(x["themed"] for x in d["perfect"]) and "light" in [x["word"] for x in d["perfect"]]

def test_rank_lines_api(base_url):
    c, d = post(base_url, "/api/rank_lines", json.dumps({"line": "falling snow", "lines": ["the night is cold", "we let it go"]}).encode())
    assert c == 200 and [x["tier"] for x in d["lines"]] == ["perfect", "assonant"]
    assert post(base_url, "/api/rank_lines", json.dumps({"line": "", "lines": []}).encode())[0] == 400
    assert post(base_url, "/api/rank_lines", b"[1]")[0] == 400

def test_verify_api(base_url):
    c, d = post(base_url, "/api/verify", json.dumps({"word": "snow", "items": ["glow", "let it go", "banana"]}).encode())
    assert c == 200 and [x["text"] for x in d["items"]] == ["glow", "let it go"] and d["items"][1]["group"] == "phrase"
    assert post(base_url, "/api/verify", json.dumps({"word": "snow", "items": "x"}).encode())[0] == 400
    assert post(base_url, "/api/verify", b"nope")[0] == 400

def test_related_api_big(base_url):
    d = json.loads(get(base_url, "/api/related?word=heart")[1])
    assert len(d["related"]) >= 100 and len(d["phrases"]) >= 20 and {"perfect", "multi", "slant"} <= {x["group"] for x in d["related"]}

def test_ai_proxy(base_url, monkeypatch):
    import threading
    from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
    got = {}
    class W(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_POST(self):
            got["path"] = self.path; got["key"] = self.headers.get("X-Rhymer-Key"); got["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            b = json.dumps({"lines": ["we let it go"], "model": "mock"}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    s = ThreadingHTTPServer(("127.0.0.1", 0), W); threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.delenv("RHYMER_AI_URL", raising=False)
    assert post(base_url, "/api/ai/lines", b'{"line":"x"}')[0] == 503
    monkeypatch.setenv("RHYMER_AI_URL", f"http://127.0.0.1:{s.server_address[1]}"); monkeypatch.setenv("RHYMER_AI_KEY", "k123")
    c, d = post(base_url, "/api/ai/lines", json.dumps({"line": "falling snow", "count": 6}).encode())
    assert c == 200 and d["lines"] == ["we let it go"] and got == {"path": "/lines", "key": "k123", "body": {"line": "falling snow", "count": 6}}
    assert post(base_url, "/api/ai/lines", json.dumps({"line": "x" * 9000}).encode())[0] == 413
    c, d = post(base_url, "/api/ai/brainstorm", json.dumps({"word": "snow"}).encode())
    assert c == 200 and got["path"] == "/brainstorm" and got["body"] == {"word": "snow"}
    s.shutdown()


def test_full_song_post_boundaries(base_url):
    def analyze(text):
        return post(base_url, "/api/analyze", json.dumps({"text": text, "plan": "ABAB"}).encode())

    song = "night\n" * 1999 + "light"
    song = song.ljust(60000)
    status, data = analyze(song)
    assert status == 200 and data["total_lines"] == 2000
    assert data["lines"][-1]["end"] == "light"
    assert data["lines"][-1]["plan"] == "miss"
    assert len(data["plan_notes"]) == 1999
    assert analyze("🎵" * 30000)[0] == 200
    for text in [song + "x", "🎵" * 30000 + "x", "a\n" * 2000]:
        status, data = analyze(text)
        assert status == 400 and "60,000 characters and 2,000 lines" in data["error"]
    assert analyze("night\nlight")[1]["scheme"] == "AA"


def test_single_worker_excludes_startup_index_from_request_gc(monkeypatch):
    import gc
    import server
    events = []

    class Listener:
        def __init__(self, address, handler):
            assert handler is server.H
            events.append("bound")

        def serve_forever(self):
            events.append("serve")

    monkeypatch.setattr(server, "Server", Listener)
    monkeypatch.setattr(gc, "freeze", lambda: events.append("freeze"))
    server.serve(0, workers=1)
    assert events == ["bound", "freeze", "serve"]


def test_optional_rhyme_combinations_api(base_url, engine):
    from urllib.parse import urlencode
    text="seed\nread\nred\n\ncat\ncap\nmat"
    c, default=post(base_url,"/api/analyze",json.dumps({"text":text}).encode())
    assert c==200 and "rhyme_combinations" not in default
    c, enabled=post(base_url,"/api/analyze",json.dumps({"text":text,"combinations":True}).encode())
    assert c==200 and enabled==engine.analyze(text,combinations=True)
    c,b,_=get(base_url,"/api/analyze?"+urlencode({"text":text,"combinations":"1"}))
    assert c==200 and json.loads(b)==enabled


def test_analyze_api_explicit_occurrence_readings(base_url):
    text="read\nseed\nread\nred"
    choices={"0":{"0":{"norm":"read","phones":"R IY1 D"}},
             "2":{"0":{"norm":"read","phones":"R EH1 D"}}}
    c,d=post(base_url,"/api/analyze",json.dumps({"text":text,"readings":choices,"combinations":True}).encode())
    assert c==200 and d["scheme"]=="AABB" and d["rhyme_density"]==0.667
    assert [d["lines"][i]["words"][0]["selected"] for i in (0,2)]==[1,0]
    assert "\n".join(line["text"] for line in d["lines"])==text
    assert [g["lines"] for g in d["rhyme_combinations"] if g["tier"]=="perfect"]
    c,bad=post(base_url,"/api/analyze",json.dumps({"text":text,"readings":[]}).encode())
    assert c==400 and "choices" in bad["error"]
    forged={"0":{"0":{"norm":"read","phones":"R Z Z Z"}}}
    c,d=post(base_url,"/api/analyze",json.dumps({"text":text,"readings":forged}).encode())
    assert c==200 and d["scheme"]=="AAAB" and "selected" not in d["lines"][0]["words"][0]
    c,d=post(base_url,"/api/analyze",json.dumps({"text":"ill\nstyle","readings":{"0":{"0":{"norm":"i'll","phones":"AY1 L"}}}}).encode())
    assert c==200 and d["scheme"]=="AA" and d["lines"][0]["words"][0]["word"]=="ill"


@pytest.mark.parametrize("theme",["love","related"])
def test_line_helper_honors_required_theme(base_url,engine,theme):
    query={"prev":"I walk alone at night","line":"I search","theme":theme,"theme_only":"1"}
    status,body,_=get(base_url,"/api/line?"+urllib.parse.urlencode(query))
    assert status==200
    actual=json.loads(body)
    assert actual==engine.line_help(query["prev"],query["line"],theme=theme,theme_only=True)
    rows=[row for tier in actual["suggestions"].values() for row in tier]
    assert rows and all(row["themed"] for row in rows)

@pytest.mark.parametrize("names",["0","1"])
def test_line_helper_proper_name_api_parity(base_url,engine,names):
    prev,cur="The waves were crashing at my feet","My heart was skipping"
    status,body,_=get(base_url,"/api/line?"+urllib.parse.urlencode({"prev":prev,"line":cur,"names":names}))
    assert status==200
    assert json.loads(body)==engine.line_help(prev,cur,include_names=names=="1")


@pytest.mark.parametrize("word,pos,target",[("love","prep","of"),("go","conj","although")])
def test_reviewed_function_word_pos_filter_p326(base_url,word,pos,target):
    c,b,_=get(base_url,f"/api/rhymes?word={word}&pos={pos}&limit=200")
    assert c==200
    d=json.loads(b);rows=d["perfect"]+d["near"]+d["slant"]
    assert target in {r["word"] for r in rows}
    assert all(pos in r["pos"] for r in rows)

@pytest.mark.parametrize("names",["0","1"])
@pytest.mark.parametrize("classified",["0","1"])
def test_line_helper_classified_api_parity_p411(base_url,engine,names,classified):
    prev,cur="I remember shame","I will never"
    status,body,_=get(base_url,"/api/line?"+urllib.parse.urlencode(
        {"prev":prev,"line":cur,"names":names,"classified_only":classified}))
    assert status==200
    assert json.loads(body)==engine.line_help(prev,cur,include_names=names=="1",classified_only=classified=="1")
