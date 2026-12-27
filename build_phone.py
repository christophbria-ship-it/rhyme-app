"""Build the isolated phone preview after hashing the stable site."""
from pathlib import Path
import json, shutil, subprocess, sys, tempfile


def build(root, out):
    root, out = Path(root), Path(out)
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        shutil.copytree(root / "static", work / "static")
        shutil.copytree(root / "phone", work, dirs_exist_ok=True)
        # Use the same reviewed source definitions and inflection references
        # in both formats; do not rebuild with the older preview-only lexicon.
        for name in ("engine.py", "build_index.py", "build_lexicon.py", "dictionary_codec.py"):
            shutil.copy(root / name, work)
        for name in ("data", "worker"):
            (work / name).symlink_to(root / name, target_is_directory=True)
        js = work / "static"
        for path in js.glob("*.js"):
            source = path.read_text()
            for prefix in ("rhymer-", "sound-sheet-", "song-collections"):
                source = source.replace(prefix, "phone-" + prefix)
            path.write_text(source)
        html = js / "index.html"
        html.write_text(html.read_text().replace("<body>", '<body><div class="testflag">Phone test · Separate drafts</div>').replace('</body>', '<script src="drafts.js"></script></body>'))
        manifest = js / "manifest.webmanifest"
        metadata = json.loads(manifest.read_text())
        metadata["name"] += " · Test"
        metadata["short_name"] += " Test"
        # Manifest IDs resolve against the start URL origin, not against
        # the manifest's folder. "./" otherwise aliases the primary app.
        # Preserve the established primary identity; isolate the phone test.
        metadata["id"] = "/words-that-kind-of-sound-similar-test"
        manifest.write_text(json.dumps(metadata, indent=2) + "\n")
        subprocess.run([sys.executable, str(work / "build_static.py")], cwd=work, check=True)
        shutil.copytree(work / "site", out / "phone")
