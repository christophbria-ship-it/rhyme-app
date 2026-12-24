// Search the static dictionary by sound. Keep the original API for line and pad tools.
window.SoundSearch = (() => {
  // Share a download across overlapping searches. Only publish a complete index.
  let phraseRequest;
  function requestPhrases(cache = "default") {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 30000);
    const data = fetch("data/expressions.json", {
      signal: controller.signal, cache, integrity: window.soundData().phraseIntegrity,
    })
      .then(async (response) => {
        if (!response.ok) throw Error("Phrase index HTTP " + response.status);
        const entries = await response.json();
        if (!entries || typeof entries !== "object" || Array.isArray(entries))
          throw Error("Invalid phrase index");
        return entries;
      })
      .catch((error) => {
        window.deviceHealth?.log("Phrase download", error);
        console.warn("Phrase download failed", error.name);
        return null;
      })
      .finally(() => clearTimeout(timeout));
    return { data, controller };
  }
  // Overlap the small phrase download with dictionary startup.
  phraseRequest = requestPhrases();
  async function phraseIndex(W, keys) {
    if (extras) return extras;
    const request = (phraseRequest ??= requestPhrases("reload"));
    const timer = setTimeout(() => request.controller.abort(), 4000);
    try {
      const data = await request.data;
      if (extras) return extras;
      if (!data) return null;
      const index = new Map();
      for (const [word, raw] of Object.entries(data)) {
        if (typeof raw !== "string" || !raw.trim())
          throw Error("Invalid phrase pronunciation");
        const ph = raw.split(" "),
          tokens = word.split(" ");
        if (tokens.length < 2 || tokens.some(t => !W.info.has(t) || !["dict", "derived"].includes(W.info.get(t).conf)))
          continue;
        const firstReading = W.info.get(tokens[0]).prons.find(p =>
          p.length < ph.length && p.every((phone, i) =>
            phone.replace(/[012]$/, "") === ph[i].replace(/[012]$/, "")));
        add(index, keys(ph).asson, [
          word,
          {
            prons: [ph],
            freq: Math.min(...tokens.map((t) => W.info.get(t).freq)),
            pos: [],
            conf: "phrase",
            firstEnd: firstReading?.length,
          },
        ]);
      }
      if (!index.size) throw Error("Empty phrase index");
      extras = index;
      return extras;
    } catch (error) {
      window.deviceHealth?.log("Phrase index", error);
      console.warn("Phrase index unavailable", error.name);
      return null;
    } finally {
      clearTimeout(timer);
      if (phraseRequest === request) phraseRequest = null;
    }
  }
  let moodData;
  async function emotionalWords(name) {
    if (!name) return null;
    if (!moodData) {
      const data = await window.soundData().optionalData(
        "data/feelings.json", "json", "Emotion vocabulary",
      );
      moodData = new Map(
        Object.entries(data).map(([name, words]) => [name, new Set(words)]),
      );
    }
    return moodData.get(name);
  }
  let extras;
  const add = (map, k, v) => {
    if (!map.has(k)) map.set(k, []);
    map.get(k).push(v);
  };
  const normalize = (s) =>
    window.soundData().expandNumbers(s)
      .replace(/[‐‑]/g, "-")
      .match(/(?:(?:u\.s|a\.i|i\.[dt])\.?(?![a-zà-öø-ÿ])|['‘’ʼ]?[a-zà-öø-ÿ]+(?:(?:-['‘’ʼ]n['‘’ʼ]-|['‘’ʼ-])[a-zà-öø-ÿ]+)*['‘’ʼ]?)/gi)?.map(window.soundData().caseKey) || [];

  // Keep dictionary elisions (’em, ’cause) and dropped endings (walkin’).
  // A closing quote alone must not turn a known ending into an unknown word.
  function lyricTokens(text, W) {
    let quoted = false;
    return normalize(text).flatMap((raw) => {
      let word = raw.replace(/[’‘ʼ]/g, "'");
      if (word === "'n'") return "'n";
      if (word.startsWith("'") && word.endsWith("'") && W.info.has(word.slice(1, -1)))
        return word.slice(1, -1);
      if (word.startsWith("'") && (raw.startsWith("‘") ||
          (!quoted && !W.info.has(word)))) {
        quoted = true;
        word = word.slice(1);
      }
      if (word.endsWith("'")) {
        const bare = word.slice(0, -1);
        const dropped = word.endsWith("in'") && W.info.get(bare)?.conf !== "dict" &&
          (W.info.has(word) || W.info.has(bare + "g"));
        if (!dropped && (quoted || !W.info.has(word))) word = bare;
        quoted = false;
      }
      return W.info.has(word) || W.lex.aliases.has(word) ? [word] : word.split("-");
    });
  }
  // Match complete tokens, including hyphenated or quoted components.
  // Avoid substring bans on class, assume, cocktail, Dickens and swank.
  const coarse = /\b(?:(?:mother|mind|cluster)?fuck\w*|(?:bull|horse|bat|dog|chicken|dip|jack|ape)?shit\w*|gobshites?|nigg(?:a|er)s?|shat|(?:blow|hand|rim)[ -]?jobs?|titt(?:y|ies)|cumming|douche(?:[ -]?bag)s?|pricks?|cunts?|(?:bad|dead|dumb|jack|smart|hard|wise)?ass(?:es|holes?)?|arse(?:s|holes?)?|bitch\w*|dick(?:head)?s?|piss\w*|cock(?:sucker)?s?|puss(?:y|ies|ys)|bastard\w*|twats?|wank(?:s|ed|ing|ers?)?|crap(?:s|py|ped|ping)?|(?:god)?damn(?:s|ed|ing)?|bollock(?:s|ed|ing)?)\b/i;
  const hasProfanity = text => coarse.test(text);
  function resolveLine(text, W, readings, compress) {
    const data = window.soundData();
    const expanded = readings && data.expandNumbers(text);
    const spans = readings && data.chosenSpans(expanded, readings);
    const speech = part => compress ? compress(part) : part;
    if (!spans?.length) return resolve(speech(text), W);

    // Compress only the gaps. A chosen reading overrides automatic elision.
    const words = [], fixed = new Map();
    const prepared = data.quoteTitles(expanded);
    const gap = part => words.push(...lyricTokens(data.heldReading(speech(part), W), W));
    let start = 0;
    for (const span of spans) {
      gap(prepared.slice(start, span.start));
      fixed.set(words.length, span.phones);
      words.push(span.norm);
      start = span.end;
    }
    gap(prepared.slice(start));
    return resolve(text, W, words, fixed);
  }
  function resolve(text, W, words, fixed) {
    const choices = [];
    const data = window.soundData();
    const readingText = words ? text : data.performedText(data.heldReading(text, W, choices));
    const stretched = readingText !== text;
    const written = words || lyricTokens(readingText, W);
    const tokens = written.map(word => W.lex.aliases.get(word) || word);
    const restored = tokens.some((word, i) => word !== written[i]);
    const last = tokens.at(-1) || "";
    if (!last) return { tokens, last, variants: [], missing: [text] };
    const prefix = [];
    let informal = stretched || restored,
      missing = [],
      variants = [],
      estimated = false, firstEnd;
    for (const [i, t] of tokens.entries()) {
      let record = W.info.get(t),
        drop = false;
      informal ||= W.lex.informalWords.has(t);
      if (!record && /in'$/.test(t)) {
        record = W.info.get(t.slice(0, -1) + "g");
        drop = !!record;
        informal ||= drop;
      }
      if (!record) {
        missing.push(t);
        continue;
      }
      if (record.conf === "derived" && (t.endsWith("in'") || t.endsWith("n't've"))) informal = true;
      estimated ||= record.conf === "g2p";
      // Only the last word offers alternative readings. Build its prefix once.
      const reading = (raw) =>
        drop && raw.at(-1) === "NG" ? [...raw.slice(0, -1), "N"] : raw;
      const prons = fixed?.has(i) ? [fixed.get(i)] : record.prons;
      if (i === tokens.length - 1)
        variants = prons.map((raw) => prefix.concat(reading(raw)));
      else {
        prefix.push(...reading(prons[0]));
        if (!i) firstEnd = prefix.length;
      }
    }
    const result = { tokens, last, variants, missing, informal, estimated, firstEnd };
    // All final-word alternatives share this prefix. Keep its boundary even
    // when the writer overrides the spelling with a different word count.
    result.finalStart = missing.length ? 0 : prefix.length;
    if (restored) result.reading = tokens.join(" ");
    else if (stretched) result.reading = readingText;
    if (choices.length > 1) result.heldChoices = choices;
    return result;
  }
  const stress = (p) =>
    p
      .filter((x) => /\d/.test(x))
      .map((x) => x.at(-1))
      .join("");
  const pattern = (p) => stress(p).replaceAll("2", "1");
  // Expression data has no explicit word offsets. Match the recorded
  // suffix against dictionary alternatives, allowing reduced stress. If
  // the split is uncertain, require a span beyond every possible reading.
  function finalWordSize(record, raw, lastWord, W, strip) {
    if (record.conf === "line")
      return record.finalStart ? stress(raw.slice(record.finalStart)).length : Infinity;
    const readings = W.info.get(lastWord)?.prons;
    if (!readings?.length) return Infinity;
    const matches = readings.filter(p => p.length < raw.length &&
      p.every((phone, i) => strip(phone) === strip(raw[raw.length - p.length + i])));
    return Math.max(...(matches.length ? matches : readings).map(p => stress(p).length));
  }
  const accents = {
    Nonrhotic: (p) =>
      p
        .filter(
          (x, i) => !(x === "R" && /\d/.test(p[i - 1]) && !/\d/.test(p[i + 1])),
        )
        .map((x) => x.replace(/^ER0/, "AH0")),
    North: (p) => p.map((x) => x.replace(/^AH(?=[12]$)/, "UH")),
    Flap: (p) =>
      p.map((x, i) =>
        x === "T" && /[12]$/.test(p[i - 1]) && /0$/.test(p[i + 1]) ? "D" : x,
      ),
    PinPen: (p) =>
      p.map((x, i) =>
        /^(M|N|NG)$/.test(p[i + 1]) ? x.replace(/^EH/, "IH") : x,
      ),
    Cluster: (p) =>
      p.filter(
        (x, i) =>
          !(
            i === p.length - 1 &&
            /^(T|D)$/.test(x) &&
            /^(S|Z|N|F|K|L)$/.test(p[i - 1])
          ),
      ),
    Merged: (p) => p.map((x) => x.replace(/^AO/, "AA")),
    Sung: (p) =>
      p.map((x, i) =>
        i === p.length - 1 && x === "NG" && p[i - 1] === "IH0" ? "N" : x,
      ),
    Rap: (p) => accents.Cluster(accents.Sung(p)),
  };
  // Search existing vowel buckets before applying context-sensitive rules.
  // Keep both possible source vowels. The scoring pass checks stress,
  // neighbouring consonants and the actual adjusted pronunciation.
  const vowelSources = {
    Nonrhotic: ["AH", "ER"],
    North: ["UH", "AH"],
    PinPen: ["IH", "EH"],
    Merged: ["AA", "AO"],
  };
  // Embedded matches can start before the indexed rhyme tail. Test a
  // necessary prefix against the original phones before adapting a reading.
  // Keep both sources of each merger. The full adjusted comparison below
  // still checks nasal context, stress, flapping and final position.
  function collectEmbedded(W, end, accent, strip, isV, collect) {
    const source = vowelSources[accent];
    function possible(phone) {
      const key = strip(phone);
      const tokens = new Set();
      function include(base) {
        if (isV(base)) {
          for (const stress of ["0", "1", "2"]) tokens.add(base + stress);
        } else tokens.add(base);
      }
      include(key);
      if (source && key === source[0]) include(source[1]);
      if (accent === "Flap" && key === "D") include("T");
      if ((accent === "Sung" || accent === "Rap") && key === "N") include("NG");
      return tokens;
    }
    const first = possible(end[0]);
    const second = end.length > 1 && possible(end[1]);
    // Vowelless readings have no vowel bucket. Keep the original scan
    // for these rare queries only, including mixed pronunciations.
    if (!isV(end[0])) {
      for (let id = 0; id < W.words.length; id++) {
        const record = W.info.get(W.words[id]);
        if (record.conf !== "g2p" && record.prons.some(ph => ph.some(p => first.has(p))))
          collect([id]);
      }
      return;
    }
    // A dropped R may sit between the two phones in the source reading.
    if (second && accent === "Nonrhotic") second.add("R");
    for (const vowel of first) {
      const next = W.idx.embedded.get(vowel);
      if (!next) continue;
      if (second) {
        for (const phone of second) collect(next.get(phone));
      } else {
        for (const ids of next.values()) collect(ids);
      }
    }
  }
  function vowelCandidates(accent, first, secondary, final, size) {
    const source = vowelSources[accent];
    const possible = (raw, adjusted) =>
      raw === adjusted || (source && adjusted === source[0] && raw === source[1]);
    return (key) => {
      const vowels = key.startsWith("u:") ? key.slice(2) : key;
      // Weak-vowel shifts may change the final vowel but keep the first
      // stressed sound and syllable count. Other matches agree at the end.
      if (size > 1 && vowels.length === size * 3 - 1 &&
          possible(vowels.slice(0, 2), first)) return true;
      if (!possible(vowels.slice(-2), final)) return false;
      // A stress shift can move the candidate's primary stress later,
      // leaving only part of the matching ending in its index key.
      if (vowels.length < size * 3 - 1) return true;
      const extra = source && (source[0] === first || source[0] === secondary)
        ? source[1] : null;
      return vowels.includes(first) || (secondary && vowels.includes(secondary)) ||
        (extra && vowels.includes(extra));
    };
  }
  // Strict and close rhymes finish on a vowel, the same consonant, or
  // a permitted coda change. Keep possible reductions for full scoring.
  function finalCandidates(accent, sig, closeCodaScore) {
    const last = sig.at(-1).at(-1);
    const allowed = new Set([last]);
    if (last) {
      for (const c of "B P D T G K V F DH TH Z S ZH SH JH CH M N NG".split(" "))
        if (closeCodaScore([[last]], [[c]])) allowed.add(c);
      if (last === "S") allowed.add("TH");
      if (last === "TH") allowed.add("S");
    }
    if (accent === "Nonrhotic") allowed.add("R");
    if (accent === "Cluster" || accent === "Rap") { allowed.add("D"); allowed.add("T"); }
    if (accent === "Sung" || accent === "Rap") allowed.add("NG");
    return (raw) => {
      const phone = raw.at(-1);
      return /[012]$/.test(phone) ? !last : allowed.has(phone);
    };
  }
  // Diversify nearby results without burying a good phrase behind a long
  // list of weaker suggestions. Each rank keeps its original rhyme strength.
  function spreadEndings(rows) {
    const windowSize = 20;
    for (let start = 0; start < rows.length; start += windowSize) {
      const stop = Math.min(start + windowSize, rows.length);
      let firstPhrase = start;
      while (firstPhrase < stop && rows[firstPhrase].record.conf !== "phrase")
        firstPhrase++;
      if (firstPhrase === stop) continue;

      const tiers = new Map();
      for (let pos = start; pos < stop; pos++) {
        const x = rows[pos];
        if (!x.strength) continue;
        let tier = tiers.get(x.strength);
        if (!tier) {
          tier = { slots: [], groups: new Map() };
          tiers.set(x.strength, tier);
        }
        tier.slots.push(pos);
        const ending = x.word.slice(x.word.lastIndexOf(" ") + 1);
        let group = tier.groups.get(ending);
        if (!group) {
          group = [];
          tier.groups.set(ending, group);
        }
        // Keep a phrase in front if it matches more sounds or fits the
        // query's meter better than the standalone word.
        if (group.length && x.word === ending && x.m >= group[0].m &&
            (pattern(group[0].raw) !== pattern(group[0].original) ||
             pattern(x.raw) === pattern(x.original)))
          group.unshift(x);
        else group.push(x);
      }
      for (const { slots, groups } of tiers.values()) {
        if (slots.length === groups.size) continue;
        const rounds = [];
        for (const group of groups.values())
          group.forEach((item, i) => (rounds[i] ??= []).push(item));
        let cursor = 0;
        for (const round of rounds)
          for (const item of round) rows[slots[cursor++]] = item;
      }
    }
    varyOpening(rows);
  }

  // A single ending can fill several consecutive windows. For repeated
  // phrases only, look farther for a comparable alternative. Allow up to
  // two meter bonuses in score, never fewer matched syllables or less strength.
  function varyOpening(rows) {
    const size = 10, margin = 6;
    if (rows.length <= size) return;
    const ending = x => x.word.slice(x.word.lastIndexOf(" ") + 1);
    const shown = new Set(rows.slice(0, size).map(ending));
    if (shown.size === size) return;
    const seen = new Set(), next = new Map();
    for (let i = 0; i < size; i++) {
      const x = rows[i], key = ending(x);
      if (!seen.has(key)) {
        seen.add(key);
        continue;
      }
      if (!x.strength || x.record.conf !== "phrase") continue;
      const start = next.get(x.strength) ?? size;
      for (let j = start; j < rows.length; j++) {
        const y = rows[j];
        if (y.strength !== x.strength || y.m < x.m || y.variant ||
            y.score < x.score - margin || shown.has(ending(y))) continue;
        shown.add(ending(y));
        rows[i] = y;
        // Insert displaced phrases just below the opening, in their original
        // order. Rotate only equal-strength slots so other tiers stay put.
        let carry = x;
        for (let k = start; k <= j; k++) {
          if (rows[k].strength !== x.strength) continue;
          if (carry === x) next.set(x.strength, k + 1);
          [rows[k], carry] = [carry, rows[k]];
        }
        break;
      }
    }
  }
  // Build only for onset searches. Index alternate readings too. Keep
  // stress and nasal context so vowel mergers can select the right buckets.
  const firstPhones = new WeakMap();
  function initialBuckets(W) {
    if (firstPhones.has(W)) return firstPhones.get(W);
    const buckets = new Map();
    for (let id = 0; id < W.words.length; id++) {
      const record = W.info.get(W.words[id]);
      if (record.conf === "g2p") continue;
      for (const ph of record.prons) {
        const nasal = ph[1] === "N" || ph[1] === "M" || ph[1] === "NG";
        const key = nasal ? ph[0] + " N" : ph[0];
        let bucket = buckets.get(key);
        if (!bucket) {
          bucket = { prefix: key.split(" "), ids: [] };
          buckets.set(key, bucket);
        }
        if (bucket.ids.at(-1) !== id) bucket.ids.push(id);
      }
    }
    for (const bucket of buckets.values()) bucket.ids = Uint32Array.from(bucket.ids);
    firstPhones.set(W, buckets);
    return buckets;
  }

  // English onsets are limited to clusters attested at the start of common
  // dictionary words. The boundary remains an estimate for compounds and
  // other words whose morphological boundary differs from the sound pattern.
  const onsetInventories = new WeakMap();
  function knownOnsets(W) {
    if (onsetInventories.has(W)) return onsetInventories.get(W);
    const onsets = new Set();
    for (const record of W.info.values()) {
      if (record.conf !== "dict" || record.freq < 3 || !record.pos.length) continue;
      for (const phones of record.prons) {
        const vowel = phones.findIndex(p => /[012]$/.test(p));
        if (vowel > 1) onsets.add(phones.slice(0, vowel).join(" "));
      }
    }
    onsetInventories.set(W, onsets);
    return onsets;
  }
  function openingKey(phones, focus, isV, strip, onsets) {
    const vowel = phones.findIndex(isV);
    if (vowel < 0) return "";
    if (focus === "Alliteration") return phones.slice(0, vowel).join(" ");
    let stop = vowel + 1;
    if (focus === "First syllable") {
      const next = phones.findIndex((p, i) => i > vowel && isV(p));
      if (next === -1) stop = phones.length;
      else {
        // Keep the first consonant after a stressed lax vowel in the coda.
        if (stop < next && /^(AE|AH|EH|IH|UH)[12]$/.test(phones[vowel])) stop++;
        while (next - stop > 1 && !onsets.has(phones.slice(stop, next).join(" "))) stop++;
      }
    }
    return phones.slice(0, stop).map(strip).join(" ");
  }
  // Echoes can start after the stressed vowel or before it. The stressed
  // rhyme index cannot retrieve both. Share one unadjusted index across accents.
  const phraseEchoes = new WeakMap();
  function echoKey(ph) {
    let last = -1;
    for (let i = ph.length - 1; i >= 0; i--) {
      if (!/[012]$/.test(ph[i])) continue;
      if (last >= 0)
        return ph[i].slice(0, -1) + " " + ph[last].slice(0, -1) +
          " " + ph.slice(last + 1).join(" ");
      last = i;
    }
    return "";
  }
  function* expressionEntries(phrases) {
    for (const entries of phrases.values()) yield* entries;
  }
  function expressionEchoes(index) {
    if (phraseEchoes.has(index)) return phraseEchoes.get(index);
    const buckets = new Map();
    for (const entry of expressionEntries(index)) {
      const ph = entry[1].prons[0];
      let last = "";
      for (let i = ph.length - 1; i >= 0; i--) {
        if (!/[012]$/.test(ph[i])) continue;
        const vowel = ph[i].slice(0, -1);
        if (last) {
          add(buckets, vowel + " " + last, entry);
          break;
        }
        last = vowel;
      }
    }
    phraseEchoes.set(index, buckets);
    return buckets;
  }
  function collectEchoes(W, pool, backing, accent, phrases) {
    const buckets = phrases ? expressionEchoes(phrases) : W.idx.echo;
    const source = vowelSources[accent];
    const originals = v => source && source[0] === v ? [v, source[1]] : [v];
    for (const first of originals(backing.at(-2)))
      for (const last of originals(backing.at(-1)))
        for (const item of buckets.get(first + " " + last) || []) {
          if (phrases) pool.set(item[0], item[1]);
          else pool.set(item, W.info.get(item));
        }
  }
  // Keep the explanation and the sort on the same arithmetic. Only build
  // the list of individual contributions when a writer opens a result.
  const commonFunctionWord = (word, lex) => lex.func.has(word) && lex.stop.has(word);
  function rankScore(strength, fragment, variant, shared, type, functionWord, record,
                     m, sameMeter, on, favored, phrase, dropped, abbreviation, vocalExpression, details) {
    const dropCost = dropped ? 3 : 0;
    const fragmentCost = fragment ? 10 : 0;
    const abbreviationCost = abbreviation ? 10 : 0;
    const vocalCost = vocalExpression ? 6 : 0;
    const variantCost = variant ? 16 : 0;
    const vowels = Math.max(0, shared - 1) * (type === "Secondary stress" ? 2 : 0.3);
    const stopCost = functionWord ? 6 : 0;
    const derivedCost = record.conf === "derived" ? 1 : 0;
    const syllables = Math.min(3, m) * 2;
    const popularity = Math.min(5, record.freq) * 1.35;
    const cadence = sameMeter ? 3 : 0;
    const theme = on ? 1.25 : 0;
    const genre = favored ? 3 : 0;
    const phraseCost = phrase ? 1 : 0;
    if (details) details.push(
      ["Sound strength", strength], ["Short or clipped form", -fragmentCost],
      ["Written abbreviation", -abbreviationCost], ["Vocal expression", -vocalCost],
      ["Dropped final consonant", -dropCost],
      ["Similar spelling", -variantCost], ["Extra matching vowels", vowels],
      ["Common function word", -stopCost], ["Derived reading", -derivedCost],
      ["Matching syllables", syllables], ["Frequency", popularity],
      ["Same stress pattern", cadence], ["Theme", theme],
      ["Favored vocabulary", genre], ["Phrase or line", -phraseCost],
    );
    return strength - dropCost - fragmentCost - abbreviationCost - vocalCost - variantCost + vowels - stopCost - derivedCost +
      syllables + popularity + cadence + theme + genre - phraseCost;
  }
  function ranking(x) {
    const details = [];
    rankScore(x.strength, x.fragment, x.variant, x.shared, x.type,
      commonFunctionWord(x.word, window.soundData().W.lex), x.record, x.m,
      pattern(x.adjustedQuery) === pattern(x.adjustedWord), x.on, x.favored,
      x.record.conf === "phrase" || x.record.conf === "line", x.dropped, x.abbreviation, x.vocalExpression, details);
    return details.filter(([, points]) => points !== 0);
  }
  // Candidate selection and scoring must agree at slider boundaries.
  // A performed secondary beat can outrank a coda change, but stays
  // below an exact dictionary ending. Never raise a reduced vowel.
  const EMPHASIZED = 94;
  const WEAK_VOWEL = 84, SECONDARY = 82, UNSTRESSED = 55, HALF = 48;
  // Both spellings have established uses. Never choose by spelling alone.
  const ambiguous = new Map([
    ["cant", "can't"], ["wont", "won't"], ["ill", "i'll"], ["im", "i'm"],
    ["id", "i'd"], ["well", "we'll"], ["were", "we're"], ["wed", "we'd"],
    ["shell", "she'll"], ["hell", "he'll"], ["shed", "she'd"],
    ["chasin", "chasin'"], ["lovin", "lovin'"],
    ["talkin", "talkin'"], ["whats", "what's"],
  ]);

  const alternateFor=(word,W)=>W.lex.informalChoices[word]?.target||ambiguous.get(word);
  function readingChoices(query, selected, W) {
    const base = query.tokens;
    if (!base.length || query.missing.length || query.estimated) return;
    const current = selected?.tokens || base;
    if (current.length !== base.length || current.some((word, i) =>
        word !== base[i] && alternateFor(base[i],W) !== word)) return;
    const choices = [];
    for (let i = 0; i < base.length; i++) {
      const other = alternateFor(base[i],W);
      if (!other || !["dict", "derived"].includes(W.info.get(other)?.conf)) continue;
      // Keep long verses out of button labels. The ending still has a choice.
      if (base.length > 8 && i !== base.length - 1) continue;
      const next = current.slice();
      next[i] = current[i] === other ? base[i] : other;
      const reset = next.every((word, j) => word === base[j]);
      const example = word => Object.values(W.lex.examples[word] || {})[0];
      const from = example(current[i]), to = example(next[i]);
      const same = from && to && W.info.get(current[i]).prons[0].join(" ") ===
        W.info.get(next[i]).prons[0].join(" ");
      const review=W.lex.informalChoices[base[i]];
      const contextualHint = from && to ? "Word " + (i + 1) + " · “" + from + "” → “" + to + "”" +
        (same ? " · same recorded sounds" : " · different recorded sounds") : "";
      const hint = [contextualHint, review?.hint].filter(Boolean).join(" · ");
      choices.push({ hint, source:review?.url, label: base.length > 8 ? next[i] : next.join(" "),
        value: reset ? "" : next.join(" "), reset });
    }
    if (!choices.length) return;
    query.spellingChoices = choices;
    if (selected) {
      query.last = selected.last;
      query.tokens = current;
      query.reading = current.join(" ");
    }
  }

  // The vowel normally available to sustain is the last primary-stressed
  // nucleus, or the last secondary-stressed nucleus if there is no primary.
  // A held vowel is not proof of an exact rhyme, nor a prediction of melody.
  const sustainedVowel = p => (p.findLast(x => x.endsWith("1")) ||
    p.findLast(x => x.endsWith("2")) || "").replace(/[12]$/, "");
  const sustainedMatch = (a, b) => {
    const x = sustainedVowel(a), y = sustainedVowel(b);
    if (!x || !y) return 0;
    if (x === y) return 86;
    return [x, y].sort().join(" ") === "AW AY" ? 70 : 0;
  };
  // The index is unadjusted: include both source vowels for mergers.
  // Context-dependent adjustments are then checked on the full reading.
  function sustainedBucket(key, anchor, accent) {
    if (!anchor || key.startsWith("u:")) return false;
    const raw = key.split(" ")[0];
    const pair = ({Nonrhotic:["AH","ER"], North:["UH","AH"],
      PinPen:["IH","EH"], Merged:["AA","AO"]})[accent];
    return !!sustainedMatch([anchor+"1"], [raw+"1"]) ||
      !!(pair && raw === pair[1] && sustainedMatch([anchor+"1"], [pair[0]+"1"]));
  }
  // A strict, explicitly selected double-consonance comparison. Require
  // both outer consonants, the same full consonant/vowel-slot frame and
  // the same stress contour, with at least one different vowel.
  const paraFrame = p => {
    const v = x => /[012]$/.test(x);
    return p.length && !v(p[0]) && !v(p.at(-1)) && p.some(v)
      ? p.map(x => v(x) ? "*" : x).join(" ") : "";
  };
  function paraMatch(a,b) {
    const frame=paraFrame(a);
    return !!frame && frame===paraFrame(b) && stress(a)===stress(b) && a.join(" ")!==b.join(" ");
  }
  async function run(text, o = {}) {
    await window.ensureDictionary();
    if (o.theme && o.theme !== "related") await window.ensureThemes?.();
    const {
      W,
      keys,
      strip,
      isV,
      segments,
      closeCodaScore,
      consSim,
      matched,
      verifiedResultWord,
      relatedSet,
      assocEnsure,
      relatedCore,
      tail,
    } = window.soundData();
    const alternate = W.alternate;
    const connected = (input) =>
      input
        .replace(/\bgoing to\b/gi, "gonna")
        .replace(/\bwant to\b/gi, "wanna")
        .replace(/\bgot to\b/gi, "gotta")
        .replace(/\bdo not\b/gi, "don't")
        .replace(/\bi am\b/gi, "I'm")
        .replace(/\bi will\b/gi, "I'll")
        .replace(/\bwe are\b/gi, "we're")
        .replace(/\bit is\b/gi, "it's");
    const reading = o.connected ? connected(text) : text;
    const query = resolve(reading, W);
    if (reading !== text) {
      query.informal = true;
      query.reading ??= reading;
    }
    const writtenEnd = query.heldChoices ? null : query.last;
    const alt = o.readAs?.trim() ? resolve(o.readAs, W) : null;
    readingChoices(query, alt, W);
    if (alt) {
      if (alt.missing.length || alt.estimated || !alt.variants.length)
        throw Error("Use known words in the Read as field or clear it.");
      if (alt.tokens.length === 1 && query.heldChoices?.includes(alt.last)) {
        query.last = alt.last;
        query.tokens = alt.tokens;
        query.reading = alt.last;
      }
      query.variants = alt.variants;
      query.finalStart = alt.finalStart;
      query.firstEnd = alt.firstEnd;
      query.estimated = false;
      query.informal = true;
      query.missing = [];
    }
    // Exclude the performed ending as well as the written one. Otherwise
    // "ill" read as "I'll" can return "I'll" as its own best rhyme.
    const selfEnding = word => word === query.last || word === writtenEnd || word === alt?.last;
    const { variants, last } = query,
      rows = new Map(),
      mode = o.mode || "Rhymes only",
      focus = o.focus || "End rhyme",
      wide = Number(o.range ?? 24);
    const minimum = 100 - wide;
    const emphasize = o.emphasize && focus === "End rhyme" && minimum <= EMPHASIZED;
    // Strict matches count vowels in an unbroken run of identical phones.
    // Vowel mode permits intervening consonants to differ (never met / better yet).
    const vowelMinimum = o.match === "v2" ? 2 : o.match === "v3" ? 3 : 0;
    const strictMinimum = vowelMinimum ? 0 : Number(o.match || 0);
    const queryText = query.tokens.join(" ");
    const syllableOpening = focus === "First syllable";
    const detailedOpening = syllableOpening || focus === "Opening vowel" || focus === "Alliteration";
    const beginning = focus === "Beginning" || detailedOpening;
    const allowHalf = minimum <= HALF;
    const adapt = Object.hasOwn(accents, o.accent)
      ? accents[o.accent]
      : (p) => p;
    const onsets = syllableOpening ? knownOnsets(W) : null;
    // A word boundary caps the opening of a phrase. In particular, the
    // second word cannot supply a vowel or the next syllable's onset.
    const opening = (raw, adjusted, firstEnd) => openingKey(
      firstEnd ? adapt(raw.slice(0, firstEnd)) : adjusted,
      focus, isV, strip, onsets,
    );
    const openingMissing = beginning && query.tokens.length > 1 && !query.firstEnd;
    const result = { ...query, performedLast: alt?.last || last, rows: [], phraseError: false, openingMissing };
    const perfWord = result.performedLast, perf = W.lex.performance[perfWord];
    if (perf && !query.missing.length && !query.estimated && variants.length) {
      const prefix=variants[0].slice(0,query.finalStart||0);
      result.performanceChoices=perf.choices.map(c=>({
        value:"performance:"+perfWord+":"+c.id, label:c.label,
        phones:prefix.concat(c.phones.split(" ")), source:perf.source, url:perf.url, note:perf.note,
      }));
      result.activePerformance=result.performanceChoices.find(c=>c.value===o.pron);
    }
    if (!alt && (query.missing.length || query.estimated)) {
      // Keep source offsets even when numbers or performed spellings expand.
      // Try each distinct miss once, starting at the end of the line.
      const missing = new Set(query.missing);
      const estimates = new Set(query.tokens.filter(t => W.info.get(t)?.conf === "g2p"));
      const spans = new Map(), writtenWords = new Set();
      for (const match of text.matchAll(/[a-zà-öø-ÿ]+(?:['’‘ʼ‐‑-][a-zà-öø-ÿ]+)*/gi)) {
        const key = match[0].toLowerCase().replace(/[’‘ʼ]/g, "'").replace(/[‐‑]/g, "-");
        writtenWords.add(key);
        if (key.length >= 2 && key.length <= W.maxWordLength + 1 &&
            (missing.has(key) || estimates.has(key))) {
          spans.delete(key);
          spans.set(key, { start: match.index, word: match[0] });
        }
      }
      const targets = [...spans.keys()].reverse();
      // Short fragments are often intentional. Offer them only after longer misses.
      const ordered = targets.filter(t => missing.has(t)).concat(targets.filter(t => !missing.has(t)));
      let sliceStart = performance.now();
      for (const target of ordered.filter(t => t.length > 2).concat(ordered.filter(t => t.length === 2))) {
        const choices = corrections(target, W, verifiedResultWord, o.clean, writtenWords);
        if (choices.length) {
          result.correction = spans.get(target);
          result.spelling = choices;
          break;
        }
        // Let the browser paint during long pastes containing many unknowns.
        if (performance.now() - sliceStart > 10) {
          await new Promise(resolve => setTimeout(resolve, 0));
          sliceStart = performance.now();
        }
      }
    }
    if (!last || !variants.length || (openingMissing && mode === "Rhymes only")) return result;
    const wantsPhrases =
      mode !== "Related words only" &&
      !openingMissing &&
      o.kind !== "Words" &&
      o.kind !== "My lyric lines";
    const phrases = wantsPhrases ? await phraseIndex(W, keys) : null;
    result.phraseError = wantsPhrases && !phrases;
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
    const mood = await emotionalWords(o.emotion);
    const active =
      result.activePerformance ? [result.activePerformance.phones] :
      variants[+o.pron] && o.pron !== "" ? [variants[+o.pron]] : variants;
    for (const original of active) {
      // Prefer a complete ending when both readings are active. An explicit
      // pronunciation selection never competes with a different reading.
      const omitted = focus === "End rhyme" && active.length > 1 &&
        active.find(p => p.length === original.length + 1 && !isV(p.at(-1)) &&
          original.every((phone, i) => phone === p[i]));
      const target = adapt(original),
        k = keys(target),
        end = tail(target),
        sig = segments(target),
        beat = pattern(target),
        backing = target.filter(isV).map(strip),
        targetPhones = target.map(strip).join(" "),
        adjusted = target !== original && target.join(" ") !== original.join(" "),
        finalSyllables = query.finalStart
          ? stress(original.slice(query.finalStart)).length
          : Infinity,
        suffix = end.map(strip).join(" ");
      // An empty vowel sequence cannot be assonance. Combined mode still
      // needs its independent association results.
      if (!beat && focus === "Assonance" && mode === "Rhymes only") continue;
      const echo = focus === "Vowel echoes";
      const echoTarget = echo && echoKey(target);
      if (echo && !echoTarget && mode === "Rhymes only") continue;
      const initial = beginning && !openingMissing ? strip(target[0]) : "";
      const targetOpening = detailedOpening && !openingMissing ? opening(original, target, query.firstEnd) : "";
      if (detailedOpening && !targetOpening && mode === "Rhymes only") continue;
      const secondary = end.findLastIndex((x) => x.endsWith("2"));
      const landing =
        secondary > 0 ? end.slice(secondary).map(strip).join(" ") : "";
      // Half rhymes and consonance can have unrelated vowels. A vowel
      // prefilter is safe only when neither can pass the strength cutoff.
      const eligibleVowels = o.accent && beat &&
        (focus === "Assonance" || (focus === "End rhyme" && !allowHalf))
        ? vowelCandidates(o.accent, strip(end[0]), landing && strip(end[secondary]),
            k.asson.slice(-2), sig.length)
        : null;
      const eligibleFinal = eligibleVowels && focus === "End rhyme" && wide < 27
        ? finalCandidates(o.accent, sig, closeCodaScore) : null;
      const pool = new Map();
      // Score repeated lines independently, then deduplicate by best match.
      const personal = [];
      function collect(ids) {
        if (ids)
          for (const id of ids) {
            const w = W.words[id];
            if (pool.has(w)) continue;
            const record = W.info.get(w);
            if (eligibleVowels && record.conf === "g2p") continue;
            if (eligibleFinal && !record.prons.some(eligibleFinal)) continue;
            pool.set(w, record);
          }
      }
      if (mode !== "Related words only" && !openingMissing) {
        if (o.kind === "My lyric lines") {
          for (const [index, line] of (o.lyrics || "").split(/\r?\n/).entries()) {
            const word = line.trim();
            if (
              !word ||
              /^\[.*\]$/.test(word) ||
              word.toLowerCase() === text.toLowerCase().trim()
            )
              continue;
            const chunk = resolveLine(word, W, o.lyricReadings?.[index], o.connected && connected);
            if (
              !chunk.variants.length ||
              chunk.estimated ||
              chunk.missing.length ||
              selfEnding(chunk.last)
            )
              continue;
            personal.push([word, {
              lineNumber: index + 1,
              prons: chunk.variants,
              pos: [],
              freq: 0,
              conf: "line",
              tokens: chunk.tokens,
              firstEnd: chunk.firstEnd,
              finalStart: chunk.finalStart,
            }]);
          }
        } else if (o.kind === "Phrases") {
          // Only the expression index can supply these results.
        } else if (focus === "Pararhyme") {
          // An unchanged stress contour and full frame necessarily share
          // the indexed post-stress consonance key. Adapted sounds require
          // the complete adjusted comparison because source codas may differ.
          if (paraFrame(target)) {
            if (!o.accent) collect(W.idx.conson.get(k.conson));
            else for (const w of W.words) {
              const record=W.info.get(w);
              if (record.conf!=="g2p" && record.prons.some(p=>paraMatch(target,adapt(p))))
                pool.set(w,record);
            }
          }
        } else if (focus === "Singing") {
          // The index key starts at the same stress anchor as sustainedVowel.
          const anchor = sustainedVowel(target);
          if (anchor) for (const [key, ids] of W.idx.asson)
            if (sustainedBucket(key, anchor, o.accent)) collect(ids);
        } else if (echo) {
          if (echoTarget) collectEchoes(W, pool, backing, o.accent);
        } else if (eligibleVowels) {
          for (const [vowels, ids] of W.idx.asson)
            if (eligibleVowels(vowels)) collect(ids);
        } else if (beginning) {
          for (const { prefix, ids } of initialBuckets(W).values())
            if (strip(adapt(prefix)[0]) === initial) collect(ids);
        } else if (focus === "Embedded") {
          collectEmbedded(W, end, o.accent, strip, isV, collect);
        } else if (o.accent) {
          for (const w of W.words) {
            const record = W.info.get(w);
            if (
              record.conf !== "g2p" &&
              record.prons.some((p) =>
                allowHalf || focus === "Consonance" ||
                adapt(p).some(x =>
                  strip(x) === strip(end[0]) ||
                  (landing && strip(x) === strip(end[secondary]))
                ),
              )
            )
              pool.set(w, record);
          }
        } else {
          collect(W.idx.perfect.get(k.perfect));
          if ((emphasize || minimum <= SECONDARY) && landing) {
            collect(W.idx.perfect.get(landing));
            for (const w of alternate.get(landing) || [])
              pool.set(w, W.info.get(w));
          }
          // An alternate reading can qualify for a stress shift even if
          // another reading supplied the matching consonant pattern.
          if (minimum <= UNSTRESSED || focus === "Consonance" ||
              (minimum <= WEAK_VOWEL && sig.length > 1))
            collect(W.idx.conson.get(k.conson));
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
            for (const w of alternate.get(suffix) || [])
              pool.set(w, W.info.get(w));
          }
        }
        if (phrases && focus === "Singing") {
          const anchor = sustainedVowel(target);
          if (anchor) for (const [key, items] of phrases)
            if (sustainedBucket(key, anchor, o.accent))
              for (const [w, inf] of items) pool.set(w, inf);
        } else if (phrases && echo) {
          if (echoTarget) collectEchoes(W, pool, backing, o.accent, phrases);
        } else if (phrases) {
          // Phrase endings can land on a later stressed syllable or have
          // a different unstressed vowel. Include those buckets before
          // the per-pronunciation checks, just as for single words.
          let possible = eligibleVowels;
          if (!o.accent && focus === "End rhyme" && !allowHalf) {
            possible = beat && (emphasize || minimum <= WEAK_VOWEL)
              ? vowelCandidates("", strip(end[0]),
                  landing && strip(end[secondary]), k.asson.slice(-2), sig.length)
              : (v) => v === k.asson;
          }
          const final = possible && beat && focus === "End rhyme" && wide < 27
            ? eligibleFinal || finalCandidates("", sig, closeCodaScore)
            : null;
          for (const [v, items] of phrases) {
            if (possible && !possible(v)) continue;
            for (const [w, inf] of items)
              if (!final || final(inf.prons[0])) pool.set(w, inf);
          }
        }
      }
      for (const w of related) pool.set(w, W.info.get(w));
      for (const [word, record] of o.kind === "My lyric lines" ? personal : pool) {
        const phrase = record.conf === "phrase" || record.conf === "line";
        if (o.kind === "My lyric lines" && record.conf !== "line") continue;
        const parts = record.tokens || word.split(" ");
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
          (!o.names &&
            !phrase &&
            word.length === 1 &&
            !["a", "i"].includes(word)) ||
          (word.startsWith("'") && !o.names) ||
          word === queryText ||
          selfEnding(parts.at(-1)) ||
          (o.clean && hasProfanity(word))
        )
          continue;
        if (
          (o.kind === "Phrases" && !phrase) ||
          (o.kind === "Words" && phrase) ||
          (o.count && parts.length !== +o.count)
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
        if (mood && !parts.some((t) => mood.has(t))) continue;
        const on = !!themed && parts.some((t) => themed.has(t));
        if (o.only && o.theme && !on) continue;
        for (const raw of record.prons) {
          const ph = adapt(raw);
          let initialMatch = beginning && strip(ph[0]) === initial;
          if (initialMatch && detailedOpening)
            initialMatch = !!targetOpening && opening(raw, ph, record.firstEnd) === targetOpening;
          if (beginning && !initialMatch && !related.has(word)) continue;
          const echoMatch = echoTarget && echoKey(ph) === echoTarget;
          if (echo && !echoMatch && !related.has(word)) continue;
          const meter = pattern(ph),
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
          const ck = focus === "Embedded" ? null : keys(ph),
            m = matched(target, ph),
            ct = tail(ph),
            same = (ck ? ck.perfect : ct.map(strip).join(" ")) === k.perfect,
            asson = !!beat && !!meter && k.asson === ck?.asson,
            cons = k.conson === ck?.conson && /[^* ]/.test(k.conson),
            exact = same && pattern(ct) === pattern(end);
          if (m < strictMinimum) continue;
          if (o.endingSize) {
            const count=ct.filter(isV).length;
            if (o.endingSize==="4+" ? count<4 : count!==Number(o.endingSize)) continue;
          }
          let type = "",
            strength = 0;
          if (mode !== "Related words only") {
            if (focus === "Pararhyme") {
              if (paraMatch(target,ph)) {
                type="Pararhyme";
                strength=68;
              }
            } else if (focus === "Singing") {
              strength = sustainedMatch(target, ph);
              if (strength) type = strength === 86 ? "Sustained vowel" : "Approximate vowel glide";
            } else if (echo) {
              if (echoMatch) {
                type = "Vowel echo";
                // Favor a longer uninterrupted ending and a similar cadence.
                let run = 0;
                while (run < Math.min(target.length, ph.length, 7) &&
                       strip(target.at(-1 - run)) === strip(ph.at(-1 - run))) run++;
                strength = 35 + 5 * run + (beat.slice(-2) === meter.slice(-2) ? 8 : 0);
              }
            } else if (detailedOpening) {
              if (initialMatch) {
                strength = 86;
                type = focus;
              }
            } else if (focus === "Beginning") {
              if (initialMatch) {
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
                strength = same && meter && beat ? 100 : 64;
              }
            } else if (focus === "Assonance") {
              if (asson) {
                type = "Assonance";
                strength = same ? 100 : 70;
              }
            } else if (!meter || !beat) {
              if (same) {
                type = "Identical consonant sound";
                strength = 86;
              }
            } else if (exact && !beat.includes("1")) {
              // Two reduced readings can agree without any stressed anchor.
              // Keep them discoverable at the weak-vowel threshold.
              type = "Unstressed ending";
              strength = WEAK_VOWEL;
            } else if (exact) {
              strength = 100;
              type =
                ph.length === target.length && ph.map(strip).join(" ") === targetPhones
                  ? "Identical"
                  : "Perfect";
            } else if (
              landing &&
              (ck.perfect === landing ||
                (ct.slice(-landing.split(" ").length).map(strip).join(" ") ===
                  landing &&
                  ct.at(-landing.split(" ").length).endsWith("2")))
            ) {
              // A secondary landing cannot supply stress to a reduced
              // counterpart. Treat that pair like the reverse search.
              const reduced = ct[0].endsWith("0");
              type = reduced ? "Stress shift" : "Secondary stress";
              strength = reduced ? UNSTRESSED : SECONDARY;
            } else if (
              cons &&
              sig.length > 1 &&
              strip(ct[0]) === strip(end[0]) &&
              pattern(ct) === pattern(end) &&
              ct.every((x, i) => strip(x) === strip(end[i]) || x.endsWith("0"))
            ) {
              type = "Weak vowel shift";
              strength = WEAK_VOWEL;
            } else if (asson) {
              const candidateSegments = segments(ph);
              const close = closeCodaScore(sig, candidateSegments);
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
                // The vowel sequence already agrees. Distinguish a similar coda from a vowel-only echo.
                const similarity = consSim(sig, candidateSegments);
                strength =
                  32 +
                  Math.round(24 * similarity + (10 * m) / Math.max(1, syl));
              }
            } else if (
              m &&
              ph.slice(-end.length).map(strip).join(" ") === suffix
            ) {
              type = "Stress shift";
              // A reduced final syllable (sun / person) needs a stronger
              // performance adjustment than secondary stress (forget / internet).
              const reduced = end[0].endsWith("0") || ph.at(-end.length).endsWith("0");
              strength = reduced ? UNSTRESSED : SECONDARY;
            } else if (cons) {
              type = "Half rhyme";
              strength = HALF;
            }
            if (emphasize && strength === SECONDARY && m > 0 &&
                beat.endsWith("1") && meter.endsWith("1") &&
                (stress(target).endsWith("2") || stress(ph).endsWith("2")))
              strength = EMPHASIZED;
            if (focus === "End rhyme" && strength < minimum) strength = 0;
          }
          if (!strength) {
            // Mandatory mode gate, regardless of every other search option.
            // A theme may mark/filter/rank a sound match, never create one.
            if (mode === "Rhymes only" || !related.has(word)) continue;
            type = "Related";
            strength = 0;
          }
          // A homophone may also span one or both word boundaries.
          // Keep its primary label, but let writers find every applicable span.
          const span = m >= 2 && (type === "Perfect" || type === "Identical");
          const mosaic = span && phrase &&
            m > finalWordSize(record, raw, parts.at(-1), W, strip);
          const crossWord = span && m > finalSyllables;
          if (strength && o.classification === "Compound") {
            if (!mosaic && !crossWord) continue;
            type = "Compound";
          } else if (o.classification === "Cross-word" && crossWord) {
            type = "Cross-word";
          } else if (o.classification === "Mosaic" && mosaic) {
            type = "Mosaic";
          } else if (type === "Perfect") {
            if (mosaic) type = "Mosaic";
            else if (crossWord) type = "Cross-word";
          }
          if (strength && o.classification && type !== o.classification)
            continue;
          const other = ph.filter(isV).map(strip);
          let shared = 0;
          while (
            shared < Math.min(backing.length, other.length) &&
            backing.at(-1 - shared) === other.at(-1 - shared)
          )
            shared++;
          if (shared < vowelMinimum) continue;
          const root = (w) => w.replace(/(?:'s|s'|es|s)$/, "");
          const variant = last.length >= 4 && root(last) === root(parts.at(-1));
          // Frequency alone overvalues short fragments and abbreviations
          // whose dictionary entries lack a part of speech.
          const shortForm =
            !phrase && word.length <= 2 && !record.pos.length &&
            !W.lex.stop.has(word) && !word.includes("'");
          const abbreviation = !phrase && W.lex.reviewedWords.get(word)?.register === "Written abbreviation";
          const vocalExpression = !phrase && W.lex.reviewedWords.get(word)?.register === "Vocal expression" && W.lex.reviewedWords.get(last)?.register !== "Vocal expression";
          const fragment = !abbreviation && (shortForm ||
            (!phrase && word.endsWith("'") && !word.endsWith("in'")));
          const genreWord = genreWords.match(o.genre, parts);
          const favored = !!genreWord;
          const dropped = strength && omitted ? omitted.at(-1) : "";
          const score = rankScore(strength, fragment, variant, shared, type,
            commonFunctionWord(word, W.lex), record, m, beat === meter, on, favored, phrase, dropped, abbreviation, vocalExpression);
          if (
            !rows.has(word) ||
            rows.get(word).strength < strength ||
            (rows.get(word).strength === strength &&
              rows.get(word).score < score)
          )
            rows.set(word, {
              word,
              record,
              raw,
              original,
              syl,
              m,
              shared,
              opening: initialMatch ? targetOpening : "",
              mosaic,
              crossWord,
              on,
              type,
              strength,
              score,
              fragment,
              abbreviation,
              vocalExpression,
              favored,
              genreWord,
              dropped,
              variant,
              emphasized: strength === EMPHASIZED,
              reducedShift: type === "Stress shift" && strength === UNSTRESSED,
              adjustedQuery: target,
              adjustedWord: ph,
              regional:
                adjusted || (ph !== raw && ph.join(" ") !== raw.join(" ")),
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
        (o.sort === "score" || !o.sort
          ? Number(b.strength === 100) - Number(a.strength === 100)
          : 0) ||
        b.score - a.score ||
        a.word.localeCompare(b.word),
    );
    if ((!o.sort || o.sort === "score") && focus === "End rhyme")
      spreadEndings(result.rows);
    return result;
  }
  // Probe the index for local spelling edits without scanning the vocabulary.
  function corrections(word, W, verified, clean, writtenWords) {
    // For two letters, restrict the suggestion to a swapped pair. Function
    // words such as "of" have dictionary readings but no WordNet entry.
    if (word.length === 2) {
      const swapped = word[1] + word[0];
      const record = W.info.get(swapped);
      return swapped !== word && record?.conf === "dict" &&
        (verified(swapped) || W.lex.func.has(swapped)) &&
        (!clean || !hasProfanity(swapped)) ? [swapped] : [];
    }
    // Edits after an impossible unchanged prefix cannot produce a dictionary
    // spelling. A binary prefix check avoids probing every later position
    // on long strings of distinct unknown sounds.
    function prefixExists(prefix) {
      let lo=0,hi=W.sorted.length;
      while(lo<hi){
        const mid=(lo+hi)>>>1;
        if(W.sorted[mid]<prefix)lo=mid+1;
        else hi=mid;
      }
      return W.sorted[lo]?.startsWith(prefix);
    }
    const hits = new Set();
    function add(candidate) {
      if (candidate !== word && W.info.has(candidate) && verified(candidate) &&
          (!clean || !hasProfanity(candidate))) hits.add(candidate);
    }
    for (let i = 0; i <= word.length; i++) {
      const left = word.slice(0, i), right = word.slice(i), rest = right.slice(1);
      if(left && !prefixExists(left))break;
      if (right) add(left + rest);
      if (right.length >= 2) add(left + right[1] + right[0] + right.slice(2));
      for (const letter of "abcdefghijklmnopqrstuvwxyz'-") {
        add(left + letter + right);
        if (right) add(left + letter + rest);
      }
    }
    // A misplaced double letter (tommorow, succesfull) takes two edits.
    // Keep these choices after all one-edit matches, even when more frequent.
    const closer = new Set(hits);
    if (word.length >= 5) {
      for (let i = 1; i < word.length; i++) {
        if (word[i] !== word[i - 1]) continue;
        const single = word.slice(0, i) + word.slice(i + 1);
        for (let j = 0; j < single.length; j++) {
          if(j && !prefixExists(single.slice(0,j)))break;
          const ch = single[j];
          if (j !== i - 1 && ch !== single[j - 1] && ch !== single[j + 1] && /[a-z]/.test(ch))
            add(single.slice(0, j) + ch + single.slice(j));
        }
      }
    }
    return [...hits].sort((a, b) =>
      Number(closer.has(b)) - Number(closer.has(a)) ||
      Number(writtenWords.has(b)) - Number(writtenWords.has(a)) ||
      W.info.get(b).freq - W.info.get(a).freq || (a < b ? -1 : a > b ? 1 : 0));
  }
  return { run, stress, resolve, hasProfanity, ranking, alternateSpelling: word => word === "'n" ? "n" : alternateFor(word,window.soundData().W) };
})();
