"""Offline reproduction of historical 353b8fc association artifacts; no writes except report."""
import argparse
import collections
import gzip
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

import numpy as np

GLOVE_SHA = "4934d4708bf3d65f28fc984dbbfa18af9cbd2505d166a7258a1a957808559b43"
NBR_SHA = "90e57611eb71077ada9fd0b011fd0206de8ec13d035aced40b81b1a4d549c6a2"
WN_SHA = "cbda5ea6eef7f36a97a43d4a75f85e07fccbb4f23657d27b4ccbc93e2646ab59"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def unit(matrix):
    norm = np.linalg.norm(matrix, axis=1, keepdims=True)
    return np.where(norm > 0, matrix / np.maximum(norm, 1e-9), 0).astype(np.float32)


def reproduce(root, glove, numberbatch, nltk_data, current):
    from pathlib import Path
    wordnet_zip = nltk_data / "corpora/wordnet.zip"
    source_hashes = {key: digest(path) for key, path in (
        ("glove", glove), ("numberbatch", numberbatch), ("wordnet", wordnet_zip))}
    if source_hashes != {"glove": GLOVE_SHA, "numberbatch": NBR_SHA, "wordnet": WN_SHA}:
        raise ValueError("Source archive digest mismatch")
    with glove.open("rb") as f:
        if hashlib.file_digest(f, "md5").hexdigest() != "40ec481866001177b8cd4cb0df92924f":
            raise ValueError("Gensim published checksum mismatch")
    wordnet_matches = {}
    with zipfile.ZipFile(wordnet_zip) as z:
        for f in sorted((root / "data/wordnet").iterdir()):
            wordnet_matches[f.name] = z.read("wordnet/" + f.name) == f.read_bytes()
    if not all(wordnet_matches.values()):
        raise ValueError("Historical WordNet files differ from verified archive")
    sys.path.insert(0, str(root))
    import build_index
    from engine import STOPWORDS, _stem_clash, phrase_phones
    import nltk
    nltk.data.path[:] = [str(nltk_data)]
    from nltk.corpus import wordnet as wn
    data = root / "data"
    assoc = data / "assoc"
    v = json.loads((assoc / "vocab.json").read_text())
    raw, freq, pos, _ = build_index.load()
    info = {w: {"prons": [" ".join(p) for p in pl], "freq": round(freq.get(w, 0.), 2),
                "pos": sorted(pos.get(w) or build_index.infer_pos(w, pos))}
            for w, pl in raw.items() if "." not in w}
    del raw, freq, pos
    words, gl = [], []
    with gzip.open(glove, "rt") as f:
        if next(f).strip() != "400000 100":
            raise ValueError("Wrong GloVe release dimensions")
        for _, line in zip(range(60000), f):
            word, values = line.split(" ", 1)
            if re.fullmatch("[a-z]+", word) and word in info and len(word) > 1:
                words.append(word)
                gl.append(np.fromstring(values, sep=" ", dtype=np.float32))
    if words != v["words"]:
        raise ValueError("Historical vocabulary selection differs")
    count, dim, k_gen = len(words), v["dim"], v["k_gen"]
    idx = {w: i for i, w in enumerate(words)}
    phrases = [(text, source, text.replace("-", " ").split()) for text, source in
               (line.split("\t") for line in (data / "phrases.txt").read_text().splitlines())]
    terms = set(words) | {"_".join(toks) for _, _, toks in phrases}
    nb, cn_keys, rows = {}, [], 0
    with gzip.open(numberbatch, "rt") as f:
        if next(f).strip() != "516782 300":
            raise ValueError("Wrong Numberbatch release dimensions")
        for line in f:
            w, values = line.split(" ", 1)
            rows += 1
            if w in terms:
                vec = np.fromstring(values, sep=" ", dtype=np.float32)
                if vec.shape != (300,):
                    raise ValueError("Invalid Numberbatch row")
                nb[w] = vec
            if "_" in w:
                cn_keys.append(w)
    if rows != 516782:
        raise ValueError("Incomplete Numberbatch archive")
    a, b = np.sqrt(0.4), np.sqrt(0.6)
    G = unit(np.stack(gl))
    del gl
    Nm = unit(np.stack([nb.get(w, np.zeros(300, np.float32)) for w in words]))
    C = unit(np.hstack([a * G, b * Nm]))
    mu = C.mean(0)
    _, sv, vt = np.linalg.svd(C[::2] - mu, full_matrices=False)
    projection = vt[:dim].T

    def q8(matrix):
        x = (matrix - mu) @ projection
        x /= np.maximum(np.abs(x).max(1, keepdims=True), 1e-9)
        return np.round(x * 127).astype(np.int8)

    def svowels(pronunciations):
        out = []
        for pron in pronunciations:
            vs = [build_index.strip(x) for x in build_index.rhyme_tail(pron.split())
                  if build_index.strip(x) in build_index.VOWELS]
            if vs and vs[0] not in out:
                out.append(vs[0])
        return out

    hashes, failures = {}, []

    def compare(name, rebuilt):
        old = (assoc / name).read_bytes()
        hashes[name] = {"original": hashlib.sha256(old).hexdigest(),
                        "reproduced": hashlib.sha256(rebuilt).hexdigest()}
        if old != rebuilt:
            failures.append(name)

    groups = collections.defaultdict(list)
    C8 = q8(C)
    for i, w in enumerate(words):
        ss = wn.synsets(w)
        if ss and sum(1 for x in ss if x.instance_hypernyms()) / len(ss) >= .8:
            continue
        for vowel in svowels(info[w]["prons"]):
            groups[vowel].append(i)
    for vowel, ids in groups.items():
        compare(f"g-{vowel}.bin", np.array(ids, "<u2").tobytes() + C8[ids].tobytes())
    print("Group shards compared", len(groups), flush=True)
    gen = np.full((count, k_gen), 65535, np.uint16)
    Q = np.zeros_like(C)
    for start in range(0, count, 2048):
        sim = C[start:start+2048] @ C.T
        for i in range(sim.shape[0]):
            sim[i, start+i] = -1
        top = np.argpartition(-sim, 60, axis=1)[:, :60]
        for r in range(sim.shape[0]):
            i = start + r
            order = top[r][np.argsort(-sim[r, top[r]])]
            good = [j for j in order if not _stem_clash(words[i], words[j]) and words[j] not in STOPWORDS]
            gen[i, :min(k_gen, len(good))] = good[:k_gen]
            Q[i] = C[i] + .5 * C[good[:10]].mean(0) if good else C[i]
        del top, sim
        print(f"{min(start+2048,count)}/{count} query vectors", flush=True)
    Q8 = q8(unit(Q))
    per = v["q_per_shard"]
    for sh in range(v["q_shards"]):
        compare(f"q-{sh:02d}.bin", b"".join(Q8[i].tobytes() + gen[i].astype("<u2").tobytes()
                 for i in range(sh*per, min(count, (sh+1)*per))))

    pg = collections.defaultdict(list)
    for text, source, toks in phrases:
        ph = phrase_phones(toks, info)
        if not ph:
            continue
        term = "_".join(toks)
        if term in nb:
            nv = nb[term]
        else:
            cs = [Nm[idx[t]] for t in toks if t in idx and t not in STOPWORDS] or [Nm[idx[t]] for t in toks if t in idx]
            if not cs:
                continue
            nv = np.mean(cs, 0)
        gs = [G[idx[t]] for t in toks if t in idx and t not in STOPWORDS] or [G[idx[t]] for t in toks if t in idx]
        gv = np.mean(gs, 0) if gs else np.zeros(100, np.float32)
        vec = np.hstack([a * gv / max(np.linalg.norm(gv), 1e-9), b * nv / max(np.linalg.norm(nv), 1e-9)])
        for vowel in svowels([" ".join(ph)]):
            pg[vowel].append((text, " ".join(ph), source, vec))
    for vowel, items in pg.items():
        compare(f"p-{vowel}.json", json.dumps([[t,p,s] for t,p,s,_ in items], separators=(",", ":")).encode())
        compare(f"p-{vowel}.bin", q8(unit(np.stack([x[3] for x in items]))).tobytes())

    lyric = set()
    for _, source, toks in phrases:
        if source in ("ai", "wikt"):
            lyric.update(toks)
    for theme in json.loads((data / "themes.json").read_text()).values():
        lyric.update(theme["words"])
    lyric_ids = sorted(idx[w] for w in lyric if w in idx)
    rebuilt_vocab = {"version": 2, "dim": dim, "lyric": lyric_ids, "k_gen": k_gen, "q_shards": v["q_shards"],
                     "q_per_shard": per, "words": words, "groups": {k: len(x) for k,x in groups.items()},
                     "phrase_groups": {k: len(x) for k,x in pg.items()}, "source": v["source"]}
    compare("vocab.json", json.dumps(rebuilt_vocab, separators=(",", ":")).encode())
    # Source-specific regeneration, retaining original independently sourced earlier rows.
    bad_end = set("a an the of to and or but for with at by from as than that my your his her our their its is are was were be into onto upon very".split())
    placeholder = re.compile(r"\b(one's|someone|someone's|something|oneself|somebody|sb|sth|etc)\b")
    old_cn = {text for text, source, _ in phrases if source == "cn"}
    entries = {text: source for text, source, _ in phrases if source != "cn"}
    for w in cn_keys:
        toks = w.split("_")
        p0 = info.get(toks[0], {}).get("pos", [])
        if len(toks) != 2 or not ("v" in p0 or "adj" in p0):
            continue
        if not all(re.fullmatch("[a-z]+", t) and t in info and len(t)>1 and info[t]["freq"]>=4.7 for t in toks):
            continue
        s = " ".join(toks).lower().replace("’", "'").replace("‘", "'").strip()
        s = re.sub(r"\s+", " ", re.sub(r"[^a-z' \-]", " ", s)).strip()
        t = s.replace("-", " ").split()
        if s and not placeholder.search(s) and 2<=len(t)<=6 and t[-1] not in bad_end and t[-1] in info and info[t[-1]]["freq"]>=2.5 and all(x.strip("'") in info for x in t):
            entries.setdefault(s, "cn")
    new_cn = {text for text, source in entries.items() if source == "cn"}
    raw_phrases = "".join(f"{s}\t{src}\n" for s,src in sorted(entries.items())).encode()
    historical = set(p.name for p in assoc.iterdir() if p.is_file())
    if historical != set(hashes):
        raise ValueError("Incomplete historical artifact inventory")
    current_sha = {p.name: digest(p) for p in sorted(current.iterdir()) if p.is_file()}
    current_delta = {k: {"historical": hashes.get(k,{}).get("original"), "current": current_sha.get(k)}
                     for k in sorted(historical | current_sha.keys()) if hashes.get(k,{}).get("original") != current_sha.get(k)}
    return {"source_hashes": source_hashes, "wordnet_verified_members": wordnet_matches,
            "dependencies": {"numpy": np.__version__, "nltk": nltk.__version__},
            "vocabulary": count, "numberbatch_rows": rows, "numberbatch_matched_words": sum(w in nb for w in words),
            "group_rows": sum(map(len, groups.values())), "group_unique_words": len({i for ids in groups.values() for i in ids}),
            "query_rows": count, "phrase_rows": sum(map(len, pg.values())), "pca_variance": float((sv[:dim]**2).sum()/(sv**2).sum()),
            "cn_old_count": len(old_cn), "cn_reproduced_count": len(new_cn), "cn_missing": sorted(old_cn-new_cn),
            "cn_added": sorted(new_cn-old_cn), "raw_phrase_exact_given_original_non_cn_rows": raw_phrases == (data/"phrases.txt").read_bytes(),
            "raw_phrase_sha256": hashlib.sha256(raw_phrases).hexdigest(), "all_artifact_hashes": hashes,
            "exact_artifacts": len(hashes)-len(failures), "mismatched_artifacts": failures,
            "current_assoc_delta": current_delta}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("historical", "glove", "numberbatch", "nltk-data", "current-assoc", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    result = reproduce(args.historical.resolve(), args.glove, args.numberbatch, args.nltk_data.resolve(), args.current_assoc)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    if result["mismatched_artifacts"] or not result["raw_phrase_exact_given_original_non_cn_rows"] or result["cn_missing"] or result["cn_added"]:
        raise SystemExit("Reproduction differed; report preserved")
