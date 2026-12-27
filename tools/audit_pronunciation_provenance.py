"""Reproduce raw extra_words.tsv with verified source/model releases, read-only.

Use isolated installations of the two exact wheels and pre-downloaded NLTK
resources; verify their hashes before import. No production dependencies or
network access are required by the app. Exact reproduction proves a matching
input and inference implementation, not the original install or the linguistic
accuracy of the estimated pronunciations.
"""
import argparse
import ast
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
WORDFREQ_WHEEL = "4b1c6ecffc6198be3396d5cf871c4423ca71c907c231348d352dd54d62b97473"
G2P_WHEEL = "2a7aabf1fc7f270fcc3349881407988c9245173c2413debbe5432f4a4f31319f"
WORD_DATA = "dffae8066b78dce0a6667cf5f58e567054f902674667090a7ac8a8a44628b05c"
MODEL_DATA = "b8af35e4596d8dd5836dfd3fe9b2ba4f97b9c311efe8879544cbcfcbd566d8c6"
NLTK_FILES = {
    "corpora/cmudict.zip": "d07cca47fd72ad32ea9d8ad1219f85301eeaf4568f8b6b73747506a71fb5afd6",
    "taggers/averaged_perceptron_tagger.zip": "e1f13cf2532daadfd6f3bc481a49859f0b8ea6432ccdcd83e6a49a5f19008de9",
}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def run(wordfreq_wheel, g2p_wheel, nltk_data):
    assert sha(wordfreq_wheel.read_bytes()) == WORDFREQ_WHEEL
    assert sha(g2p_wheel.read_bytes()) == G2P_WHEEL
    for name, expected in NLTK_FILES.items():
        assert sha((nltk_data / name).read_bytes()) == expected
    os.environ["NLTK_DATA"] = str(nltk_data.resolve())
    # One BLAS thread avoids contention on small recurrent matrix operations.
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["OMP_NUM_THREADS"] = "1"
    from wordfreq import top_n_list
    import wordfreq
    from g2p_en import G2p
    import g2p_en
    assert importlib.metadata.version("wordfreq") == "3.1.1"
    assert importlib.metadata.version("g2p-en") == "2.1.0"
    assert sha((Path(wordfreq.__file__).parent / "data/large_en.msgpack.gz").read_bytes()) == WORD_DATA
    assert sha((Path(g2p_en.__file__).parent / "checkpoint20.npz").read_bytes()) == MODEL_DATA
    # Pin installed inference/tokenization files to the verified release members,
    # not merely to package metadata or the numerical model's filename.
    verified_members = {}
    for wheel, package, module in ((wordfreq_wheel,"wordfreq",wordfreq),(g2p_wheel,"g2p_en",g2p_en)):
        root = Path(module.__file__).parent
        with ZipFile(wheel) as archive:
            members = [name for name in archive.namelist() if name.startswith(package+"/") and
                       (name.endswith(".py") or name.endswith("checkpoint20.npz") or name.endswith("homographs.en"))]
            for name in members:
                assert archive.read(name) == (root / name.removeprefix(package+"/")).read_bytes(), name
            verified_members[package] = len(members)

    prep = ROOT / "prepare_words.py"
    source = ROOT / "data/cmudict.dict"
    cmu = {}
    for line in source.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            w, *phones = line.split()
            cmu.setdefault(re.sub(r"\(\d+\)$", "", w).lower(), phones)
    # Reuse the historical pure derive function verbatim; never execute the
    # original script's import-time generation or write its output files.
    tree = ast.parse(prep.read_text())
    derive = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "derive")
    variables = [n for n in tree.body if isinstance(n, ast.Assign) and
        any(isinstance(x, ast.Name) and x.id in ("VOICELESS", "SIB") for x in n.targets)]
    scope = {"cmu": cmu, "re": re}
    exec(compile(ast.Module(body=variables+[derive], type_ignores=[]), str(prep), "exec"), scope)
    rule = scope["derive"]

    source_rows = (ROOT / "data/extra_words.tsv").read_bytes()
    old = {w: (conf, phones) for w, conf, phones in
        (line.split("\t") for line in source_rows.decode().splitlines())}
    selected = top_n_list("en", 1_000_000, wordlist="large")
    ok = re.compile(r"^[a-z][a-z'\-]*[a-z]$")
    candidates = [w for w in selected if ok.match(w) and w not in cmu and "--" not in w][:262000-len(cmu)]
    model = G2p()
    generated = []
    omitted = []
    differences = []
    derived_count = estimated_count = 0
    for index, w in enumerate(candidates):
        phones = rule(w)
        confidence = "derived"
        if not phones:
            # Exact branches from prepare_words.py, using released predict.
            phones = [p for p in model.predict(w.replace("'", "").replace("-", " ").split()[0]) if p] if " " not in w.replace("-", " ") else [
                p for part in w.replace("'", "").split("-") for p in model.predict(part)]
            confidence = "g2p"
        if not phones:
            omitted.append(w)
        else:
            reading = " ".join(phones)
            generated.append(f"{w}\t{confidence}\t{reading}")
            derived_count += confidence == "derived"
            estimated_count += confidence == "g2p"
            if old.get(w) != (confidence, reading):
                differences.append([w, old.get(w), [confidence, reading]])
        if index % 20000 == 0:
            print(f"{index}/{len(candidates)} candidates", flush=True)
    reconstructed = ("\n".join(generated)+"\n").encode()
    result = {
        "wordfreq_wheel_sha256": WORDFREQ_WHEEL,
        "wordfreq_english_data_sha256": WORD_DATA,
        "g2p_wheel_sha256": G2P_WHEEL,
        "model_sha256": MODEL_DATA,
        "verified_installed_release_members": verified_members,
        "nltk_files_sha256": NLTK_FILES,
        "dependencies": {n: importlib.metadata.version(n) for n in
            ("wordfreq", "g2p-en", "numpy", "nltk", "inflect", "distance")},
        "prepare_words_sha256": sha(prep.read_bytes()),
        "cmudict_sha256": sha(source.read_bytes()),
        "candidate_count": len(candidates),
        "omitted": omitted,
        "derived_rows": derived_count,
        "estimated_rows": estimated_count,
        "generated_rows": len(generated),
        "stored_sha256": sha(source_rows),
        "reconstructed_sha256": sha(reconstructed),
        "exact_bytes": reconstructed == source_rows,
        "changed_rows": differences,
        "missing_rows": sorted(set(old)-{line.split("\t",1)[0] for line in generated}),
    }
    return result

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wordfreq-wheel", type=Path, required=True)
    p.add_argument("--g2p-wheel", type=Path, required=True)
    p.add_argument("--nltk-data", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a=p.parse_args()
    result=run(a.wordfreq_wheel,a.g2p_wheel,a.nltk_data)
    a.output.write_text(json.dumps(result,indent=2)+"\n")
    if not result["exact_bytes"]:
        raise SystemExit("Full reproduction differs; report retained for investigation")
