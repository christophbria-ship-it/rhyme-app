// Shared by the primary and phone sound engines. Best-match ranking first
// orders exact matches ahead of near sounds, then uses relevance points.
// Diversification may trade positions only within equal-strength slots and
// never sacrifice more than two meter bonuses (six points) versus the
// original score-ranked entry at that position.
window.RhymeRankDiversity = (() => {
  const margin = 6;
  const ending = row => row.word.slice(row.word.lastIndexOf(" ") + 1);

  function apply(rows, pattern) {
    const baseline = rows.map(row => row.score);
    const windowSize = 20;
    for (let start = 0; start < rows.length; start += windowSize) {
      const stop = Math.min(start + windowSize, rows.length);
      let firstPhrase = start;
      while (firstPhrase < stop && rows[firstPhrase].record.conf !== "phrase") firstPhrase++;
      if (firstPhrase === stop) continue;

      const tiers = new Map();
      for (let pos = start; pos < stop; pos++) {
        const x = rows[pos];
        if (!x.strength) continue;
        let tier = tiers.get(x.strength);
        if (!tier) {
          tier = {slots: [], groups: new Map()};
          tiers.set(x.strength, tier);
        }
        tier.slots.push(pos);
        const key = ending(x);
        let group = tier.groups.get(key);
        if (!group) {
          group = [];
          tier.groups.set(key, group);
        }
        if (group.length && x.word === key && x.m >= group[0].m &&
            (pattern(group[0].raw) !== pattern(group[0].original) ||
             pattern(x.raw) === pattern(x.original))) group.unshift(x);
        else group.push(x);
      }
      for (const {slots, groups} of tiers.values()) {
        if (slots.length === groups.size) continue;
        const rounds = [];
        for (const group of groups.values())
          group.forEach((item, i) => (rounds[i] ??= []).push(item));
        const proposed = rounds.flat(), selected = [];
        // Prefer a different ending, but defer any candidate that falls
        // outside the explicitly bounded relevance budget at this slot.
        for (const slot of slots) {
          const i = proposed.findIndex(item => item.score >= baseline[slot] - margin);
          if (i < 0) break;
          selected.push(proposed.splice(i, 1)[0]);
        }
        // An unexpected score distribution must not drop any result.
        if (selected.length === slots.length)
          slots.forEach((slot, i) => rows[slot] = selected[i]);
      }
    }
    varyOpening(rows, baseline);
  }

  function varyOpening(rows, baseline) {
    const size = 10;
    if (rows.length <= size) return;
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
            y.score < Math.max(x.score, baseline[i]) - margin || shown.has(ending(y))) continue;
        shown.add(ending(y));
        rows[i] = y;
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
  return Object.freeze({apply, maxTradeoff: margin});
})();
