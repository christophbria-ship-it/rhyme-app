"""Audit the New General Service List (NGSL 1.2) against Python and the static build."""
import csv
import hashlib
import json
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import Engine

NGSL_DIGEST = "2098bab8955a120a9766c6282a51d7d578c6cb0a7d946600d2ffb73ba25a0b44"


class QuietServerHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def read_headwords(csv_path):
    if hashlib.sha256(csv_path.read_bytes()).hexdigest() != NGSL_DIGEST:
        raise ValueError("Expected the audited NGSL 1.2 stats CSV")
    with csv_path.open(encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    ranks = [int(row["SFI Rank"]) for row in rows]
    words = [row["Lemma"].strip().lower() for row in rows]
    if ranks != list(range(1, 2810)) or len(set(words)) != 2809:
        raise ValueError("Expected 2,809 ranked and distinct NGSL 1.2 headwords")
    return words


def main(csv_path):
    engine = Engine()
    words = read_headwords(csv_path)
    expected = {}
    for word in words:
        result = engine.rhymes(word, include=())
        if not result["known"] or result["confidence"] != "dict" or not result["pronunciations"]:
            raise AssertionError(f"Missing dictionary pronunciation for {word!r}")
        expected[word] = [result["pronunciations"], engine.verified_result_word(word)]

    directory = ROOT / "site"
    if not (directory / "index.html").is_file():
        raise FileNotFoundError("Build the static site before auditing")
    handler = partial(QuietServerHandler, directory=directory)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as playwright:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with playwright.chromium.launch() as browser:
                page = browser.new_page(viewport={"width": 360, "height": 800}, has_touch=True)
                page.goto(f"http://127.0.0.1:{server.server_port}/")
                page.evaluate("window.RHYME_READY")
                page.context.set_offline(True)
                inventory = page.evaluate("""words => {
                    const {W, verifiedResultWord} = soundData();
                    return Object.fromEntries(words.map(word => {
                        const reading = W.info.get(word);
                        if (reading?.conf !== 'dict') throw Error("Unverified dictionary word: " + word);
                        return [word, [reading.prons.map(phones => phones.join(' ')), verifiedResultWord(word)]];
                    }));
                }""", words)
                for word in words:
                    if expected[word] != inventory[word]:
                        raise AssertionError(f"Browser and Python dictionary disagree for {word!r}")

                # Exercise the normal browser fetch route at every 58th rank.
                sample = words[::58]
                actual = page.evaluate("""async words => {
                    const results = {};
                    for (const word of words) {
                        const response = await fetch('api/rhymes?' + new URLSearchParams({word, limit: '1'}));
                        if (!response.ok) throw Error('Rhyme search failed for ' + word);
                        const data = await response.json();
                        if (!data.known || data.confidence !== 'dict') throw Error('Unverified query: ' + word);
                        results[word] = data.pronunciations;
                    }
                    return results;
                }""", sample)
                for word in sample:
                    if actual[word] != expected[word][0]:
                        raise AssertionError(f"Offline search reading differs for {word!r}")
        finally:
            server.shutdown()

    non_results = [word for word, (_, eligible) in expected.items() if not eligible]
    print(json.dumps({"headwords": len(words), "dictionary_queries": len(expected),
                      "browser_inventory_matches": len(inventory), "sampled_offline_queries": len(sample),
                      "result_eligible_headwords": len(words) - len(non_results),
                      "lookup_only_headwords": non_results}, ensure_ascii=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
