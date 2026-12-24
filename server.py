"""Stdlib HTTP server for the rhyme app. Usage: python server.py [port]"""
import json, os, sys, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from engine import Engine
ROOT = os.path.dirname(os.path.abspath(__file__))
ENGINE = Engine()
SORTS = {"score", "freq", "alpha", "length", "syllables"}
POS = {"n", "v", "adj", "adv", "interj"}
# Optional, local benchmark instrumentation only; normal serving is unchanged.
_DIAGNOSTIC_SWITCHES = os.environ.get("RHYME_DIAG_SWITCHES") == "1"
try:
    import resource
    _THREAD_RUSAGE = getattr(resource, "RUSAGE_THREAD", None)
except ImportError:
    _THREAD_RUSAGE = None

def thread_switches():
    if _DIAGNOSTIC_SWITCHES and _THREAD_RUSAGE is not None:
        usage = resource.getrusage(_THREAD_RUSAGE)
        return usage.ru_nvcsw, usage.ru_nivcsw
    return None

def ints(v):
    return [int(x) for x in v.split(",") if x.strip()] if v else None

class Server(ThreadingHTTPServer):
    request_queue_size = 256
    daemon_threads = True

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body, ctype="application/json", *, timing=None, switches=None):
        b = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", ctype)
        if timing is not None:
            self.send_header("Server-Timing", timing)
        if switches is not None:
            self.send_header("X-Rhyme-Context-Switches", f"{switches[0]},{switches[1]}")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        """POST /api/analyze {"text"}, /api/rank_lines {"line", "lines"}, /api/verify {"word", "items"},
        /api/ai/lines and /api/ai/brainstorm (proxies to the AI worker)."""
        try:
            path = urlparse(self.path).path
            if path not in ("/api/analyze", "/api/rank_lines", "/api/verify", "/api/ai/lines", "/api/ai/brainstorm"): return self.send(404, {"error": "not found"})
            n = int(self.headers.get("Content-Length", 0))
            if n < 0: return self.send(400, {"error": "invalid body length"})
            # The bounded analysis body includes lyric text and optional per-token
            # pronunciation selections; the engine separately limits lyric length.
            limit = 1024 * 1024 if path == "/api/analyze" else 100000
            if n > limit: return self.send(413, {"error": "body too large"})
            raw = self.rfile.read(n) or b"{}"
            if path.startswith("/api/ai/"): return self.ai_proxy(raw, path.rsplit("/", 1)[1])
            body = json.loads(raw)
            if not isinstance(body, dict): return self.send(400, {"error": "body must be an object"})
            if path == "/api/rank_lines": return self.send(200, ENGINE.rank_lines(body.get("line"), body.get("lines"), sense=body.get("sense")))
            if path == "/api/verify": return self.send(200, ENGINE.verify(body.get("word") or "", body.get("items")))
            if not isinstance(body.get("text"), str): return self.send(400, {"error": "missing 'text'"})
            plan = body.get("plan")
            if plan is not None and not isinstance(plan, str): return self.send(400, {"error": "invalid plan"})
            return self.send(200, ENGINE.analyze(body["text"], plan=plan, combinations=body.get("combinations") is True, readings=body.get("readings")))
        except ValueError as e:
            self.send(400, {"error": str(e)})
        except Exception:
            self.send(500, {"error": "internal error"})
    def ai_proxy(self, raw, kind="lines"):
        """Server version: forward to the Cloudflare worker (RHYMER_AI_URL), authenticating with RHYMER_AI_KEY server-side."""
        import urllib.request, urllib.error
        base = os.environ.get("RHYMER_AI_URL", "").rstrip("/")
        if not base: return self.send(503, {"error": "AI line writer is not configured on this server"})
        if len(raw) > 8000: return self.send(413, {"error": "request too large"})
        req = urllib.request.Request(base + "/" + kind, data=raw, method="POST",
                                     headers={"Content-Type": "application/json", "X-Rhymer-Key": os.environ.get("RHYMER_AI_KEY", ""),
                                              "CF-Connecting-IP": self.client_address[0]})
        try:
            with urllib.request.urlopen(req, timeout=30) as r: return self.send(r.status, r.read())
        except urllib.error.HTTPError as e: return self.send(e.code, e.read())
        except Exception: return self.send(502, {"error": "AI service unreachable"})
    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query, keep_blank_values=True).items()}
        try:
            if u.path == "/api/health":
                return self.send(200, {"ok": True, "words": len(ENGINE.words)})
            if u.path == "/api/suggest":
                return self.send(200, {"suggestions": ENGINE.suggest(q.get("q", ""), int(q.get("limit", 8)), verified_words=q.get("verified_words") in ("1", "true"))})
            if u.path == "/api/rhymes":
                if not q.get("word", "").strip(): return self.send(400, {"error": "missing 'word' parameter"})
                sort = q.get("sort", "score")
                if sort not in SORTS: return self.send(400, {"error": "invalid sort"})
                pos = q.get("pos", "").split(",") if q.get("pos") else None
                if pos and not set(pos) <= POS: return self.send(400, {"error": "invalid pos"})
                switch_start = thread_switches()
                t = time.perf_counter()
                cpu_start = time.thread_time()
                mm = int(q["min_match"]) if q.get("min_match") else None
                r = ENGINE.rhymes(q["word"], syllables=ints(q.get("syllables")), pos=pos,
                                  min_len=int(q["min_len"]) if q.get("min_len") else None,
                                  max_len=int(q["max_len"]) if q.get("max_len") else None,
                                  min_freq=float(q["min_freq"]) if q.get("min_freq") else None,
                                  sort=sort, limit=min(int(q.get("limit", 300)), 5000),
                                  theme=q.get("theme") or None, theme_only=q.get("theme_only") in ("1", "true"),
                                  min_match=mm, verified_words=q.get("verified_words") in ("1", "true"))
                cpu_ms = (time.thread_time() - cpu_start) * 1000
                elapsed_ms = round((time.perf_counter() - t) * 1000, 2)
                switch_end = thread_switches()
                switches = tuple(b-a for a,b in zip(switch_start,switch_end)) if switch_start is not None else None
                r["elapsed_ms"] = elapsed_ms
                timing = f"rhyme;dur={elapsed_ms:.2f}, rhyme-cpu;dur={cpu_ms:.2f}"
                return self.send(200, r, timing=timing, switches=switches)
            if u.path == "/api/themes":
                return self.send(200, {"themes": [{"id": k, "label": v, "size": len(ENGINE.themes[k])} for k, v in ENGINE.theme_labels.items()]})
            if u.path == "/api/related":
                if not q.get("word", "").strip(): return self.send(400, {"error": "missing 'word' parameter"})
                return self.send(200, ENGINE.related(q["word"], limit=min(int(q.get("limit", 300)), 1000),
                                                     min_freq=float(q["min_freq"]) if q.get("min_freq") else None,
                                                     phrases=min(int(q.get("phrases", 80)), 300)))
            if u.path == "/api/analyze":
                if "text" not in q: return self.send(400, {"error": "missing 'text' parameter"})
                return self.send(200, ENGINE.analyze(q["text"], plan=q.get("plan") or None, combinations=q.get("combinations") == "1"))
            if u.path == "/api/line":
                if not q.get("prev", "").strip(): return self.send(400, {"error": "missing 'prev' parameter"})
                return self.send(200, ENGINE.line_help(q["prev"], q.get("line", ""), theme=q.get("theme") or None,
                                                       limit=min(int(q.get("limit", 40)), 500), theme_only=q.get("theme_only") in ("1","true")))
            if u.path.startswith("/api/"): return self.send(404, {"error": "not found"})
            path = "index.html" if u.path in ("/", "") else u.path.lstrip("/")
            f = os.path.normpath(os.path.join(ROOT, "static", path))
            if not f.startswith(os.path.join(ROOT, "static")) or not os.path.isfile(f):
                return self.send(404, b"not found", "text/plain")
            ct = {"html": "text/html", "js": "application/javascript", "css": "text/css"}.get(f.rsplit(".", 1)[-1], "application/octet-stream")
            with open(f, "rb") as stream:
                body = stream.read()
            if path == "app.js":
                # Match the static builds' shared word-bank runtime assembly.
                with open(os.path.join(ROOT, "static", "word-bank.js"), "rb") as stream:
                    body = stream.read() + body
            self.send(200, body, ct + "; charset=utf-8")
        except ValueError as e:
            self.send(400, {"error": str(e)})
        except Exception as e:
            self.send(500, {"error": "internal error"})

def serve(port=8765, workers=None):
    """Pre-fork: bind once, fork N worker processes (copy-on-write index) that all accept on the socket."""
    import gc, signal
    workers = workers or int(os.environ.get("WORKERS", min(4, os.cpu_count() or 1)))
    s = Server(("0.0.0.0", port), H)
    # The startup index lives for the lifetime of the server. Avoid scanning
    # it during requests even with one worker, and share pages after fork.
    # Objects allocated for requests still participate in cyclic collection.
    gc.freeze()
    print(f"listening on :{port} with {workers} workers", flush=True)
    if workers <= 1: return s.serve_forever()
    kids = []
    for _ in range(workers):
        pid = os.fork()
        if pid == 0:
            try: s.serve_forever()
            finally: os._exit(0)
        kids.append(pid)
    def stop(*_):
        for k in kids:
            try: os.kill(k, signal.SIGTERM)
            except ProcessLookupError: pass
        os._exit(0)
    signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGINT, stop)
    for k in kids: os.waitpid(k, 0)

if __name__ == "__main__": serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8765)
