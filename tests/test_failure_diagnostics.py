import os
import shutil
import subprocess
import sys
from pathlib import Path


def test_ci_annotations_include_locations_and_omit_private_values(tmp_path):
    shutil.copyfile(Path(__file__).with_name("conftest.py"), tmp_path / "conftest.py")
    scenario = tmp_path / "test_failures.py"
    scenario.write_text('''
import pytest
from types import SimpleNamespace

def measure(secret):
    assert False, secret

def test_layout(record_property):
    record_property("expected_max_width", 320)
    record_property("observed_document_width", 354)
    measure("private-lyric-layout")

@pytest.fixture
def broken_fixture():
    raise RuntimeError("private-fixture-message")

def test_setup(broken_fixture):
    raise RuntimeError("fixture did not fail")

class Page:
    url = 'http://127.0.0.1/rhyme-app/?w=private-search'
    viewport_size = {'width': 360, 'height': 800}
    def is_closed(self):
        return False
    def locator(self, selector):
        assert selector == 'html'
        return SimpleNamespace(evaluate=lambda code, timeout: [
            (503, '/rhyme-app/data/words-2.json'),
        ])

@pytest.fixture
def browser():
    stale = Page()
    stale.viewport_size = {'width': 999, 'height': 999}
    return SimpleNamespace(contexts=[SimpleNamespace(pages=[stale])])

def test_browser(browser):
    browser.contexts[0].pages.append(Page())
    raise TimeoutError("private-timeout-message")
''', encoding="utf-8")
    summary = tmp_path / "summary.md"
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"], cwd=tmp_path, timeout=30,
        capture_output=True, text=True, env={**os.environ,
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTEST_ADDOPTS": "",
            "GITHUB_ACTIONS": "true", "GITHUB_STEP_SUMMARY": str(summary),
            "GITHUB_SHA": "diagnostic-test-revision"},
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert "2 failed, 1 error" in result.stdout
    annotations = [line for line in result.stdout.splitlines() if line.startswith("::error file=")]
    assert len(annotations) == 3
    report = summary.read_text(encoding="utf-8")
    locations = {line.strip(): number for number, line in enumerate(scenario.read_text().splitlines(), 1)}
    for statement, function in [
        ("assert False, secret", "measure"),
        ('raise RuntimeError("private-fixture-message")', "broken_fixture"),
        ('raise TimeoutError("private-timeout-message")', "test_browser"),
    ]:
        number = locations[statement]
        assert any(f"file=test_failures.py,line={number}::" in line for line in annotations)
        assert f"test_failures.py:{number} in {function}" in report
    assert report.count("commit=diagnostic-test-revision") == 3
    assert "Document width 354px exceeded viewport 320px" in report
    assert "viewport=360x800" in report and "HTTP 503 /rhyme-app/data/words-2.json" in report
    assert "999x999" not in report
    assert "private-" not in report + "".join(annotations)
