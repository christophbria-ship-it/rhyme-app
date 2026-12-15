// Search the static dictionary by sound. Keep the original API for line and pad tools.
window.SoundSearch = (() => {
  const expressions = fetch("data/expressions.json")
    .then((r) => r.json())
    .catch((e) => {
      console.error("Phrase index", e);
      return null;
    });
  let extras,
    alternate,
    phraseError = false;
  const add = (map, k, v) => {
    if (!map.has(k)) map.set(k, []);
    map.get(k).push(v);
  };
  const small =
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(
      " ",
    );
  function number(n) {
    if (n < 20) return small[n];
    if (n < 100)
      return (
        "x x twenty thirty forty fifty sixty seventy eighty ninety".split(" ")[
          Math.floor(n / 10)
        ] + (n % 10 ? " " + small[n % 10] : "")
      );
    for (const [unit, name] of [
      [1e9, "billion"],
      [1e6, "million"],
      [1000, "thousand"],
      [100, "hundred"],
    ])
      if (n >= unit)
        return (
          number(Math.floor(n / unit)) +
          " " +
          name +
          (n % unit ? " " + number(n % unit) : "")
        );
  }
  const normalize = (s) =>
    s
      .toLowerCase()
      .replace(/[’‘]/g, "'")
      .replace(/\b\d+\b/g, (x) =>
        x.length > 12 || x.startsWith("0")
          ? Array.from(x, (d) => small[d]).join(" ")
          : number(+x),
      )
      .match(/[a-z]+(?:['-][a-z]+)*'?/g) || [];
  const coarse =
    /\b(?:fuck\w*|motherfuck\w*|shit\w*|cunts?|assholes?|bitch\w*|dicks?|piss\w*|bullshit|cock|pussy|bastard\w*)\b/;
  function resolve(text, W) {
    const tokens = normalize(
      text.replace(/([a-z])\1{2,}/gi, (seq, c) => c + c),
    ).flatMap((t) => (W.info.has(t) ? [t] : t.split("-")));
    for (let i = 0; i < tokens.length; i++) {
      const t = tokens[i];
      if (
        /([a-z])\1{2,}/i.test(text) &&
        (!W.info.has(t) || W.info.get(t).conf === "g2p") &&
        /(.)\1/.test(t) &&
        W.info.has(t.replace(/(.)\1/g, "$1"))
      )
        tokens[i] = t.replace(/(.)\1/g, "$1");
    }
    const last = tokens.at(-1) || "";
    if (!last) return { tokens, last, variants: [], missing: [text] };
    let informal = /([a-z])\1{2,}/i.test(text),
      missing = [],
      variants = [[]],
      estimated = false;
    for (const [i, t] of tokens.entries()) {
      let record = W.info.get(t),
        drop = false;
      if (!record && /in'$/.test(t)) {
        record = W.info.get(t.slice(0, -1) + "g");
        drop = !!record;
        informal ||= drop;
      }
      if (!record) {
        missing.push(t);
        if (i === tokens.length - 1) variants = [];
        continue;
      }
      estimated ||= record.conf === "g2p";
      const prefix = variants[0];
      variants = record.prons.map((raw) =>
        prefix.concat(
          drop && raw.at(-1) === "NG" ? [...raw.slice(0, -1), "N"] : raw,
        ),
      );
    }
    return { tokens, last, variants, missing, informal, estimated };
  }
  const stress = (p) =>
    p
      .filter((x) => /\d/.test(x))
      .map((x) => x.at(-1))
      .join("");
  const pattern = (p) => stress(p).replaceAll("2", "1");
  const genres = {
    Rap: "street flow beat mic crew bars block track freestyle money grind hustle bass verse hip hop rap stage",
    Country:
      "truck road river dirt home town whiskey guitar bar train country farm boots beer horse",
    Rock: "fire scream rage guitar night heart break loud blood wild rock stage electric",
    Folk: "mountain water valley trees wood road earth moon wind river sea rain stone sky",
  };
  const accents = {
    Nonrhotic: (p) =>
      p
        .filter(
          (x, i) => !(x === "R" && /\d/.test(p[i - 1]) && !/\d/.test(p[i + 1])),
        )
        .map((x) => x.replace(/^ER0/, "AH0")),
    North: (p) => p.map((x) => x.replace(/^AH1/, "UH1")),
    Merged: (p) => p.map((x) => x.replace(/^AO/, "AA")),
    Sung: (p) =>
      p.map((x, i) =>
        i === p.length - 1 && x === "NG" && p[i - 1] === "IH0" ? "N" : x,
      ),
  };
  async function run(text, o = {}) {
    await window.RHYME_READY;
    const {
      W,
      keys,
      strip,
      isV,
      segments,
      closeCodaScore,
      matched,
      verifiedResultWord,
      relatedSet,
      assocEnsure,
      relatedCore,
      tail,
    } = window.soundData();
    if (!extras) {
      const data = await expressions;
      phraseError = !data;
      extras = new Map();
      alternate = new Map();
      for (const [word, raw] of Object.entries(data || {})) {
        const ph = raw.split(" "),
          tokens = word.split(" ");
        if (tokens.some((t) => !W.info.has(t) || W.info.get(t).conf === "g2p"))
          continue;
        add(extras, keys(ph).asson, [
          word,
          {
            prons: [ph],
            freq: Math.min(...tokens.map((t) => W.info.get(t).freq)),
            pos: [],
            conf: "phrase",
          },
        ]);
      }
      for (const word of W.words) {
        const inf = W.info.get(word);
        if (inf.conf === "g2p") continue;
        for (const ph of inf.prons) {
          const i = ph.findLastIndex((x) => x.endsWith("2"));
          if (i >= 0 && ph.slice(0, i).some((x) => x.endsWith("1")))
            add(alternate, ph.slice(i).map(strip).join(" "), word);
        }
      }
    }
    const query = resolve(text, W),
      { variants, last } = query,
      rows = new Map(),
      mode = o.mode || "Rhymes only",
      focus = o.focus || "End rhyme",
      wide = Number(o.range ?? 24);
    const adapt = accents[o.accent] || ((p) => p);
    const result = { ...query, rows: [], phraseError };
    if (!last || !variants.length) {
      if (last.length > 2)
        result.spelling = W.words
          .filter(
            (w) =>
              Math.abs(w.length - last.length) <= 1 &&
              w[0] === last[0] &&
              verifiedResultWord(w) &&
              typo(w, last),
          )
          .sort((a, b) => W.info.get(b).freq - W.info.get(a).freq)
          .slice(0, 5);
      return result;
    }
    let themed = W.tsets[o.theme],
      related = new Set();
    if (mode !== "Rhymes only" || o.theme === "related") {
      try {
        if (await assocEnsure(last)) {
          if (o.theme === "related") themed = relatedSet(last);
          if (mode !== "Rhymes only")
            related = new Set(relatedCore(last, 0, null, 0).associations);
        }
      } catch (e) {
        result.offline = true;
        console.warn("Associations unavailable", e);
      }
    }
    const genre = new Set((genres[o.genre] || "").split(" "));
    const active =
      variants[+o.pron] && o.pron !== "" ? [variants[+o.pron]] : variants;
    for (const original of active) {
      const target = adapt(original),
        k = keys(target),
        end = tail(target),
        sig = segments(target),
        beat = pattern(target),
        suffix = end.map(strip).join(" ");
      const secondary = end.findLastIndex((x) => x.endsWith("2"));
      const landing =
        secondary > 0 ? end.slice(secondary).map(strip).join(" ") : "";
      const pool = new Map();
      function collect(ids) {
        if (ids)
          for (const id of ids) {
            const w = W.words[id];
            if (!pool.has(w)) pool.set(w, W.info.get(w));
          }
      }
      if (mode !== "Related words only") {
        if (focus === "Beginning" || focus === "Embedded" || o.accent) {
          for (const w of W.words) {
            const record = W.info.get(w);
            if (
              record.conf !== "g2p" &&
              record.prons.some((p) =>
                focus === "Beginning"
                  ? strip(p[0]) === strip(target[0])
                  : focus === "Embedded"
                    ? p.includes(end[0])
                    : p.some(
                        (x) =>
                          x === end[0] ||
                          strip(x) === strip(end[0]) ||
                          /^(AA|AO|AH|ER)/.test(x),
                      ),
              )
            )
              pool.set(w, record);
          }
        } else {
          collect(W.idx.perfect.get(k.perfect));
          if (wide >= 18 && landing) {
            collect(W.idx.perfect.get(landing));
            for (const w of alternate.get(landing) || [])
              pool.set(w, W.info.get(w));
          }
          if (wide >= 18 && sig.length > 1) collect(W.idx.conson.get(k.conson));
          if (wide > 0 || focus !== "End rhyme") {
            for (const { sig: other, ids } of (
              W.assonsig.get(k.asson) || new Map()
            ).values()) {
              if (
                wide >= 26 ||
                focus !== "End rhyme" ||
                closeCodaScore(sig, other)
              )
                collect(ids);
            }
            if (wide >= 60 || focus === "Consonance")
              collect(W.idx.conson.get(k.conson));
            for (const w of alternate.get(suffix) || [])
              pool.set(w, W.info.get(w));
          }
        }
        if (o.kind !== "Words")
          for (const [v, items] of extras)
            if (
              v === k.asson ||
              (wide >= 18 && v === strip(end[secondary] || "")) ||
              o.accent ||
              focus !== "End rhyme" ||
              wide >= 60
            )
              for (const [w, inf] of items) pool.set(w, inf);
      }
      for (const w of related) pool.set(w, W.info.get(w));
      for (const [word, record] of pool) {
        const phrase = record.conf === "phrase";
        if (
          !phrase &&
          !verifiedResultWord(word) &&
          !(
            record.conf === "dict" &&
            record.freq >= 4.5 &&
            !W.lex.caseOnly.has(word)
          ) &&
          !(o.names && record.conf === "dict" && W.lex.caseOnly.has(word))
        )
          continue;
        if (
          (word.startsWith("'") && !o.names) ||
          word === query.tokens.join(" ") ||
          word.split(" ").at(-1) === last ||
          (o.clean && coarse.test(word))
        )
          continue;
        if (
          (o.kind === "Phrases" && !phrase) ||
          (o.kind === "Words" && phrase) ||
          (o.count && word.split(" ").length !== +o.count)
        )
          continue;
        if (
          (o.pos && !record.pos.includes(o.pos)) ||
          (o.minl && word.length < +o.minl) ||
          (o.maxl && word.length > +o.maxl) ||
          (o.freq && record.freq < +o.freq) ||
          (o.rare && record.freq >= 3)
        )
          continue;
        const on = !!themed && word.split(" ").some((t) => themed.has(t));
        if (o.only && o.theme && !on) continue;
        for (const raw of record.prons) {
          const ph = adapt(raw),
            meter = pattern(ph),
            syl = meter.length;
          if (
            (o.syl && !o.syl.split(",").includes(String(syl))) ||
            (o.stress && !meter.endsWith(o.stress)) ||
            (o.cadence && meter !== beat)
          )
            continue;
          if (
            (o.start && strip(ph[0]) !== o.start.toUpperCase()) ||
            (o.end && strip(ph.at(-1)) !== o.end.toUpperCase())
          )
            continue;
          const ck = keys(ph),
            m = matched(target, ph),
            ct = tail(ph),
            same = ck.perfect === k.perfect,
            asson = k.asson === ck.asson,
            cons = k.conson === ck.conson && /[^* ]/.test(k.conson),
            exact = same && pattern(ct) === pattern(end);
          if (o.match && m < +o.match) continue;
          let type = "",
            strength = 0;
          if (mode !== "Related words only") {
            if (focus === "Beginning") {
              if (strip(target[0]) === strip(ph[0])) {
                type = "Beginning";
                strength =
                  strip(target[1] || "") === strip(ph[1] || "") ? 86 : 66;
              }
            } else if (focus === "Embedded") {
              if (
                (" " + ph.map(strip).join(" ") + " ").includes(
                  " " + suffix + " ",
                ) &&
                !same
              ) {
                type = "Embedded";
                strength = 80;
              }
            } else if (focus === "Consonance") {
              if (cons) {
                type = "Consonance";
                strength = same ? 100 : 64;
              }
            } else if (focus === "Assonance") {
              if (asson) {
                type = "Assonance";
                strength = same ? 100 : 70;
              }
            } else if (exact) {
              strength = 100;
              type =
                ph.map(strip).join(" ") === target.map(strip).join(" ")
                  ? "Identical"
                  : "Perfect";
            } else if (
              landing &&
              (ck.perfect === landing ||
                (ct.slice(-landing.split(" ").length).map(strip).join(" ") ===
                  landing &&
                  ct.at(-landing.split(" ").length).endsWith("2")))
            ) {
              type = "Secondary stress";
              strength = 82;
            } else if (
              cons &&
              sig.length > 1 &&
              strip(ct[0]) === strip(end[0]) &&
              pattern(ct) === pattern(end) &&
              ct.every((x, i) => strip(x) === strip(end[i]) || x.endsWith("0"))
            ) {
              type = "Weak vowel shift";
              strength = 84;
            } else if (asson) {
              const close = closeCodaScore(sig, segments(ph));
              if (close) {
                type = "Close";
                strength = 79 + Math.round(10 * close);
              } else if (k.family === ck.family) {
                type = "Family";
                strength = 73;
              } else if (
                Math.abs(ct.length - end.length) === 1 &&
                [ct, end]
                  .sort((a, b) => b.length - a.length)
                  .some(
                    (a, i, arr) =>
                      !i &&
                      a.some(
                        (_, j) =>
                          a
                            .filter((_, l) => l !== j)
                            .map(strip)
                            .join(" ") === arr[1].map(strip).join(" "),
                      ),
                  )
              ) {
                type = ct.length > end.length ? "Additive" : "Subtractive";
                strength = 69;
              } else {
                type = "Slant";
                strength = 40 + Math.round((18 * m) / Math.max(1, syl));
              }
            } else if (
              m &&
              ph.slice(-end.length).map(strip).join(" ") === suffix
            ) {
              type = "Stress shift";
              strength = 82;
            } else if (cons) {
              type = "Half rhyme";
              strength = 48;
            }
            if (focus === "End rhyme" && strength < 100 - wide) strength = 0;
          }
          if (!strength) {
            if (!related.has(word)) continue;
            type = "Related";
            strength = 0;
          }
          if (
            phrase &&
            m >= 2 &&
            m > stress(W.info.get(word.split(" ").at(-1)).prons[0]).length &&
            type === "Perfect"
          )
            type = "Mosaic";
          if (xword(original, raw, query.tokens, W, m) && type === "Perfect")
            type = "Cross-word";
          const backing = target.filter(isV).map(strip),
            other = ph.filter(isV).map(strip);
          let shared = 0;
          while (
            shared < Math.min(backing.length, other.length) &&
            backing.at(-1 - shared) === other.at(-1 - shared)
          )
            shared++;
          const score =
            strength +
            Math.max(0, shared - 1) * (type === "Secondary stress" ? 2 : 0.3) -
            (W.lex.stop.has(word) ? 6 : 0) -
            (record.conf === "derived" ? 1 : 0) +
            Math.min(3, m) * 2 +
            Math.min(5, record.freq) * 1.35 +
            (beat === meter ? 3 : 0) +
            (on ? 1.25 : 0) +
            (word.split(" ").some((w) => genre.has(w)) ? 3 : 0) -
            (phrase ? 1 : 0);
          if (!rows.has(word) || rows.get(word).score < score)
            rows.set(word, {
              word,
              record,
              raw,
              original,
              syl,
              m,
              on,
              type,
              strength,
              score,
              regional:
                ck.perfect !== keys(raw).perfect ||
                k.perfect !== keys(original).perfect,
            });
        }
      }
    }
    const by = {
      alpha: (a, b) => a.word.localeCompare(b.word),
      freq: (a, b) => b.record.freq - a.record.freq,
      length: (a, b) => a.word.length - b.word.length,
      syllables: (a, b) => a.syl - b.syl,
      strength: (a, b) => b.strength - a.strength,
    };
    result.rows = [...rows.values()].sort(
      (a, b) =>
        Number(!a.strength) - Number(!b.strength) ||
        by[o.sort]?.(a, b) ||
        0 ||
        b.score - a.score ||
        a.word.localeCompare(b.word),
    );
    return result;
  }
  function xword(original, raw, tokens, W, m) {
    return (
      tokens.length > 1 &&
      m > stress(W.info.get(tokens.at(-1))?.prons[0] || original).length
    );
  }
  function typo(a, b) {
    if (a.length < b.length) return typo(b, a);
    let i = 0;
    while (i < b.length && a[i] === b[i]) i++;
    return (
      a.slice(i + 1) === b.slice(i + (a.length === b.length ? 1 : 0)) ||
      (a.slice(i, i + 2) ===
        b
          .slice(i, i + 2)
          .split("")
          .reverse()
          .join("") &&
        a.slice(i + 2) === b.slice(i + 2))
    );
  }
  return { run, stress, resolve };
})();
