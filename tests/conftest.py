import sys, os, threading, pytest
import html
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
@pytest.fixture(scope="session")
def engine():
    import server; return server.ENGINE
@pytest.fixture(scope="session")
def base_url():
    import server
    from http.server import ThreadingHTTPServer
    s = ThreadingHTTPServer(("127.0.0.1", 0), server.H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_address[1]}"
    s.shutdown()

_existing_pages = pytest.StashKey[set]()
_app_paths = {"/", "/rhyme-app/", "/rhyme-app/phone/", "/phone/"}
_asset_suffixes = {".js", ".css", ".json", ".webmanifest", ".png", ".svg"}


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_call(item):
    browser = item.funcargs.get("browser")
    if browser is not None:
        item.stash[_existing_pages] = {page for context in browser.contexts for page in context.pages}


def _browser_evidence(item):
    browser = item.funcargs.get("browser")
    if browser is None:
        return
    existing = item.stash.get(_existing_pages, None)
    owned = item.funcargs.get("page")
    for context in browser.contexts:
        for page in context.pages:
            if page.is_closed() or (page is not owned and (existing is None or page in existing)):
                continue
            size = page.viewport_size or {}
            path = urlsplit(page.url).path
            route = path if path in _app_paths else "other page"
            yield f"{route} viewport={size.get('width')}x{size.get('height')}"
            # Keep query strings, page contents and clipboard data out of diagnostics.
            failures = page.locator("html").evaluate("""() => performance.getEntriesByType('resource')
                .filter(r => r.responseStatus >= 400 && new URL(r.name).origin === location.origin).slice(-6)
                .map(r => [r.responseStatus, new URL(r.name).pathname])""", timeout=1000)
            for status, path in failures:
                asset = Path(path)
                # App assets have plain filenames. Exclude dynamic URLs and user text.
                if asset.suffix in _asset_suffixes and all(c.isascii() and (c.isalnum() or c in "/_.-") for c in path):
                    yield f"HTTP {status} {path}"


def _escape(value, *, field=False):
    escaped = (value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A"))
    return escaped.replace(",", "%2C").replace(":", "%3A") if field else escaped


def _report_failure(item, call, report):
    root = item.config.rootpath.resolve()
    frames = []
    for entry in call.excinfo.traceback:
        path = Path(str(entry.path)).resolve()
        if path.is_relative_to(root) and "site-packages" not in path.parts:
            frames.append((path.relative_to(root).as_posix(), entry.lineno + 1, entry.name))
    path, line, function = frames[-1] if frames else (
        item.location[0], (item.location[1] or 0) + 1, item.name)
    error = type(call.excinfo.value).__name__
    nodeid = report.nodeid.split("[", 1)[0]
    details = [
        f"{datetime.now(timezone.utc).isoformat()} ERROR {report.when} {nodeid}",
        f"{path}:{line} in {function} | {error}",
        f"commit={os.getenv('GITHUB_SHA', 'local')} platform={sys.platform} Python={sys.version.split()[0]}",
    ]
    try:
        details.extend(_browser_evidence(item))
    except Exception as exc:
        details.append(f"Browser diagnostics unavailable ({type(exc).__name__})")
    measurements = dict(report.user_properties)
    expected = measurements.get("expected_max_width")
    observed = measurements.get("observed_document_width")
    if type(expected) is int and type(observed) is int:
        details.append(f"Document width {observed}px exceeded viewport {expected}px")
    elif error == "TimeoutError":
        details.append("Operation timed out. See the test traceback for the failed step.")
    elif error == "AssertionError":
        details.append("Assertion failed. See the test traceback for expected and observed values.")
    # Keep the project stack, without arbitrary messages, source text or locals.
    if frames:
        details.append("Project stack (most recent call last)")
        details.extend(f"  {file}:{number} in {name}" for file, number, name in frames)
    message = "\n".join(details)
    report.sections.append(("Failure location", message))
    if os.getenv("GITHUB_ACTIONS") == "true":
        terminal = item.config.pluginmanager.get_plugin("terminalreporter")
        if terminal:
            terminal.write_line(f"\n::error file={_escape(path, field=True)},line={line}::{_escape(message)}")
        if summary := os.getenv("GITHUB_STEP_SUMMARY"):
            with open(summary, "a", encoding="utf-8") as out:
                out.write("### Test failure\n\n<pre>" + html.escape(message) + "</pre>\n\n")


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_makereport(item, call):
    result = yield
    report = result.get_result()
    if report.failed and call.excinfo is not None:
        try:
            _report_failure(item, call, report)
        except Exception as exc:
            # A reporting error must never replace the original failure.
            report.sections.append(("Diagnostic error", type(exc).__name__))
