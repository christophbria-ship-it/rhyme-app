// Strict compound classifications require an actual matched span across
// recorded word boundaries. A partial/stress-shifted overlap is advisory,
// never a route into the strict Compound/Cross-word/Mosaic filters.
window.CompoundBoundaryReview = (() => {
  const vowels = phones => phones.filter(p => /[012]$/.test(p)).length;
  function recordedFinal(raw, start) {
    return Number.isInteger(start) && start > 0 && start < raw.length
      ? vowels(raw.slice(start)) : Infinity;
  }
  function expressionFinal(raw, readings, strip) {
    // Expression entries are phone sequences, not explicit word offsets.
    // Compare every known last-word pronunciation with the actual suffix.
    // If several spans are possible, count across a boundary only if the
    // overlap exceeds the longest span. If none agree, do not guess a split.
    const matches = (readings || []).filter(p => p.length > 0 && p.length < raw.length &&
      p.every((phone,i) => strip(phone) === strip(raw[raw.length-p.length+i])));
    const sizes = [...new Set(matches.map(vowels))];
    return {size:sizes.length ? Math.max(...sizes) : Infinity, uncertain:sizes.length!==1};
  }
  const NONE=Object.freeze({mosaic:false,crossWord:false,partialMosaic:false,partialCrossWord:false,uncertainBoundary:false});
  function compare({record, raw, queryFinal, lastWord, W, strip, m, strength, type, phrase, focus}) {
    if(m<2 || strength<=0 || focus!=="End rhyme" || (!phrase&&!Number.isFinite(queryFinal)))return NONE;
    const candidate=record.conf==="line"
      ? {size:recordedFinal(raw,record.finalStart),uncertain:false}
      : phrase ? expressionFinal(raw,W.info.get(lastWord)?.prons,strip)
        : {size:Infinity,uncertain:false};
    const acrossQuery=m>=2 && m>queryFinal;
    const acrossResult=phrase && m>=2 && m>candidate.size;
    const strict=strength===100 && (type==="Perfect" || type==="Identical");
    const partial=strength>0 && strength<100;
    return {mosaic:strict&&acrossResult, crossWord:strict&&acrossQuery,
      partialMosaic:partial&&acrossResult, partialCrossWord:partial&&acrossQuery,
      uncertainBoundary:!!(phrase && m>=2 && candidate.uncertain)};
  }
  // Source-reviewed alternate orthography of these exact expressions.
  // The dictionary has hyphenated records while English reference
  // headwords use spaces. Never collapse hyphens generically: different
  // lexical forms and real homophones must remain independent matches.
  const spellingEquivalents=new Map([
    ["question mark","question-mark"],["question-mark","question mark"],
    ["gift horse","gift-horse"],["gift-horse","gift horse"],
  ]);
  function equivalentQueryForms(...tokenLists) {
    const forms=new Set();
    for(const tokens of tokenLists){
      const equivalent=tokens && spellingEquivalents.get(tokens.join(" "));
      if(equivalent)forms.add(equivalent);
    }
    return forms;
  }
  // Only coalesce two actual qualifying dictionary/expression rows
  // when every relevant phonetic/classification signal agrees. Keep the
  // canonical spaced headword in mixed results; a Words-only lookup
  // retains its source spelling, a Phrases-only lookup the expression.
  const samePhones=(a,b)=>Array.isArray(a)&&Array.isArray(b)&&a.length===b.length&&a.every((p,i)=>p===b[i]);
  const evidenceKeys=[
    "strength","type","syl","m","shared","opening","regional","variant",
    "fragment","abbreviation","vocalExpression","genreWord","dropped",
    "emphasized","reducedShift","on","mosaic","crossWord",
    "partialMosaic","partialCrossWord","uncertainBoundary"
  ];
  function preferCanonicalExpressions(rows) {
    for(const [canonical,alternate] of spellingEquivalents){
      if(!canonical.includes(" "))continue;
      const a=rows.get(canonical),b=rows.get(alternate);
      if(a?.record?.conf!=="phrase" || b?.record?.conf!=="dict" || !a.strength)continue;
      if(!evidenceKeys.every(k=>a[k]===b[k]))continue;
      if(!["raw","original","adjustedWord","adjustedQuery"].every(k=>samePhones(a[k],b[k])))continue;
      rows.delete(alternate);
    }
  }
  return {compare,expressionFinal,recordedFinal,equivalentQueryForms,preferCanonicalExpressions};
})();
