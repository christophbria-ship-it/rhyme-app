// Run in DevTools on a static build. Does not alter searches, history or lyrics.
(async function benchmarkSounds() {
  await window.RHYME_READY;
  const { W, verifiedResultWord } = window.soundData();
  const vocab = W.words.filter(verifiedResultWord);
  const n = 2500,
    elapsed = [],
    queries = new Set();
  let covered = 0,
    strict = 0,
    exact = 0,
    duplicates = 0,
    disagreements = 0;
  function ending(ph) {
    let start = ph.findLastIndex((x) => x.endsWith("1"));
    if (start < 0) start = ph.findLastIndex((x) => x.endsWith("2"));
    if (start < 0) start = ph.findLastIndex((x) => x.endsWith("0"));
    return ph
      .slice(start)
      .map((x) => x.replace(/[012]/g, ""))
      .join(".");
  }
  await SoundSearch.run("forget");
  for (let i = 0; i < n; i++) {
    const word = vocab[(i * 5279) % vocab.length];
    queries.add(word);
    const t = performance.now();
    const { rows } = await SoundSearch.run(word);
    elapsed.push(performance.now() - t);
    if (rows.length) covered++;
    if (i % 25 === 0) await new Promise((resolve) => setTimeout(resolve, 0));
  }
  for (const word of queries) {
    const { rows } = await SoundSearch.run(word, { range: 0 });
    if (rows.length) strict++;
    const unique = new Set();
    for (const x of rows) {
      if (unique.has(x.word)) duplicates++;
      unique.add(x.word);
      if (ending(x.original) === ending(x.raw)) exact++;
      else disagreements++;
    }
  }
  elapsed.sort((a, b) => a - b);
  console.table({
    queries: queries.size,
    covered,
    strict,
    exact,
    disagreements,
    duplicates,
    median: elapsed[1250],
    p95: elapsed[2375],
    max: elapsed.at(-1),
  });
})();
