// Advisory only. Compare recorded end readings against all distinct ending
// words in the stanza, including later lines. Never select a meaning,
// spelling, or performed pronunciation on behalf of the writer.
window.StanzaReadingReview = (() => {
  const compareScore = (a, b) => {
    for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] - b[i];
    return 0;
  };
  function compare(lines, lineIndex, wordIndex, rawPlan = "", data = window.soundData(),
                   alternate = word => window.SoundSearch.alternateSpelling(word)) {
    const line = lines[lineIndex], word = line?.words[wordIndex];
    if (!word?.known || wordIndex !== line.words.length - 1)
      return { status: "not-ending", candidates: [], preferred: null };
    const { W, keys, tail, isV, selectableReadings } = data;
    const base = word.base || word.norm;
    const signature = ph => {
      if (!ph?.some(p => /[12]$/.test(p))) return null;
      const stress = tail(ph).filter(isV).map(p => p.at(-1).replace("2", "1")).join("");
      const k = keys(ph);
      return { exact: k.perfect+" / "+stress, family: k.family+" / "+stress };
    };
    // Keep foreign/estimated forms and explicit performance-only variants
    // out of the automatic candidate set. Explicit peer choices are honored.
    const known = norm => ["dict","derived"].includes(W.info.get(norm)?.conf);
    const standard = norm => known(norm) ? W.info.get(norm).prons : [];
    const candidates = [];
    for (const norm of [base, alternate(base)].filter(Boolean)) {
      for (const phones of standard(norm)) {
        candidates.push({ norm, phones:phones.join(" "), spelling:norm!==base,
          selected:word.selected!=null && word.norm===norm &&
            selectableReadings(norm)[word.selected]?.join(" ")===phones.join(" "),
          certainExact:0, possibleExact:0, certainFamily:0, possibleFamily:0, conflicts:0,
          exactLines:[], possibleLines:[], familyLines:[], conflictLines:[], signature:signature(phones),
          evidence:new Map(), crossSlot:new Map() });
      }
    }
    if (candidates.length < 2) return { status: "not-ambiguous", candidates: [], preferred: null };
    const blank = l => !l.section && !l.words.length;
    let start = lineIndex, end = lineIndex;
    while (start > 0 && !blank(lines[start-1])) start--;
    while (end+1 < lines.length && !blank(lines[end+1])) end++;
    const plan = /^[A-H]{2,8}$/.test(rawPlan.trim().toUpperCase()) ? rawPlan.trim().toUpperCase() : "";
    const stanza = [];
    for (let i=start;i<=end;i++) if (lines[i].words.length) stanza.push(i);
    const slot = plan ? plan[stanza.indexOf(lineIndex)%plan.length] : null;

    // Per-line comparisons, not a Cartesian product across an entire stanza.
    // Cap human-readable sample references; exact counts still include every
    // eligible line. Repeated ending spellings cannot vote for themselves.
    const sample = (list, n) => { if(list.length<5)list.push(n); };
    const eligible=new Set();
    let skipped=0;
    for (const [index,i] of stanza.entries()) {
      if (i===lineIndex) continue;
      const peer=lines[i].words.at(-1);
      if (!peer.known || !known(peer.norm) || [base,word.norm].includes(peer.norm) ||
          (peer.base && [base,word.norm].includes(peer.base))) { skipped++; continue; }
      const readings=peer.selected==null ? standard(peer.norm) : [selectableReadings(peer.norm)[peer.selected]];
      const signatures=readings.map(signature);
      if (!signatures.some(Boolean)) { skipped++; continue; }
      eligible.add(peer.norm);
      const conflict=plan && plan[index%plan.length]!==slot;
      for (const c of candidates) {
        if(!c.signature || c.norm===peer.norm || c.norm===peer.base)continue;
        const exact=signatures.filter(s=>s?.exact===c.signature.exact).length;
        const family=signatures.filter(s=>s?.family===c.signature.family).length;
        if(conflict) {
          if(exact&&!c.crossSlot.has(peer.norm))c.crossSlot.set(peer.norm,i+1);
          continue;
        }
        // A repeated word can supply one independent observation, not a
        // dozen votes. If a later explicit choice is clearer take that one.
        const rank=exact===signatures.length?4:exact?3:family===signatures.length?2:family?1:0;
        const old=c.evidence.get(peer.norm);
        if(rank && (!old || rank>old.rank))c.evidence.set(peer.norm,{rank,line:i+1});
      }
    }
    for(const c of candidates){
      for(const {rank,line} of [...c.evidence.values()].sort((a,b)=>a.line-b.line)){
        if(rank===4){c.certainExact++;sample(c.exactLines,line);}
        else if(rank===3){c.possibleExact++;sample(c.possibleLines,line);}
        else if(rank===2){c.certainFamily++;sample(c.familyLines,line);}
        else {c.possibleFamily++;sample(c.familyLines,line);}
      }
      c.conflicts=c.crossSlot.size;
      for(const line of [...c.crossSlot.values()].sort((a,b)=>a-b))sample(c.conflictLines,line);
    }
    // A unique lead on definite exact matches (then possible exact and family)
    // is advisory evidence, not a semantic guess. A spelling alternative or
    // an incompatible plan slot can never become an automatic recommendation.
    const score = c => [c.certainExact,c.possibleExact,c.certainFamily,c.possibleFamily,-c.conflicts];
    const ranked=candidates.filter(c=>c.signature && !c.spelling)
      .sort((a,b)=>compareScore(score(b),score(a)));
    const first=ranked[0], second=ranked[1];
    const preferred=first && second && first.certainExact>0 &&
      compareScore(score(first).slice(0,2),score(second).slice(0,2))>0 && !first.conflicts &&
      !candidates.some(c=>c.spelling && compareScore(score(c),score(first))>=0)
      ? first.phones : null;
    return { status: preferred ? "evidence-lead" : "undecided", preferred,
      line:lineIndex+1, slot, plan, peers:eligible.size, skipped,
      candidates:candidates.map(({signature,evidence,crossSlot,...candidate})=>({
        ...candidate, anchored:!!signature,
      })) };
  }
  return {compare};
})();
