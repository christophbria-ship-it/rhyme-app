"""Build the isolated phone preview after hashing the stable site."""
from pathlib import Path
import shutil, subprocess, sys, tempfile


def build(root, out):
    root, out = Path(root), Path(out)
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        shutil.copytree(root / "static", work / "static")
        shutil.copytree(root / "phone", work, dirs_exist_ok=True)
        # Use the same reviewed source definitions and inflection references
        # in both formats; do not rebuild with the older preview-only lexicon.
        for name in ("engine.py", "build_index.py", "build_lexicon.py"):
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
        manifest.write_text(manifest.read_text().replace('Sound Similar"', 'Sound Similar Test"').replace('Similar . Com"', 'Similar . Com · Test"'))
        subprocess.run([sys.executable, str(work / "build_static.py")], cwd=work, check=True)
        shutil.copytree(work / "site", out / "phone")
