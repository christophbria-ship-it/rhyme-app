// Exercise the static search without changing the writer's saved state.
(async function auditSounds() {
  await RHYME_READY;
  const { W, verifiedResultWord } = soundData();
  const words = W.words.filter(verifiedResultWord);
  const stats = {
    entries: W.words.length,
    eligible: words.length,
    queries: 0,
    nonempty: 0,
    tenOrMore: 0,
    distinctLastWordsInTopTen: 0,
    allTenDifferent: 0,
    exact: 0,
    duplicates: 0,
    mismatch: 0,
    missing: 0,
    vowelFreeReadings: 0,
  };
  function key(p) {
    let i = p.findLastIndex((x) => x.endsWith("1"));
    if (i < 0) i = p.findLastIndex((x) => x.endsWith("2"));
    if (i < 0) i = p.findLastIndex((x) => x.endsWith("0"));
    return p
      .slice(Math.max(0, i))
      .map((x) => x.replace(/[012]/g, ""))
      .join(" ");
  }
  for (const [i, w] of W.words.entries()) {
    for (const ph of W.info.get(w).prons) {
      if (!ph.some((x) => /[012]$/.test(x))) stats.vowelFreeReadings++;
      if (!W.idx.perfect.get(key(ph))?.includes(i)) stats.missing++;
    }
  }
  for (let i = 0; i < 5000; i++) {
    const q = words[(i * 5279) % words.length];
    const { rows } = await SoundSearch.run(q);
    stats.queries++;
    if (rows.length) stats.nonempty++;
    // Count final words, not sounds. This measures repetition, not quality.
    if (rows.length >= 10) {
      const endings = new Set(
        rows.slice(0, 10).map(({ word }) => word.split(" ").at(-1)),
      );
      stats.tenOrMore++;
      stats.distinctLastWordsInTopTen += endings.size;
      if (endings.size === 10) stats.allTenDifferent++;
    }
    stats.duplicates += rows.length - new Set(rows.map((x) => x.word)).size;
    for (const x of rows)
      if (x.strength === 100) {
        stats.exact++;
        if (key(x.raw) !== key(x.original)) stats.mismatch++;
      }
    if (i % 100 === 0) await new Promise((resolve) => setTimeout(resolve, 0));
  }
  console.table(stats);
  return stats;
})();
