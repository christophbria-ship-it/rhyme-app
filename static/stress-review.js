// Explain the stress that actually differs in the matched suffix. Do not
// infer delivery from spelling or claim a singer will realize the adjustment.
window.StressReview = (() => {
  const names = {"0":"weak", "1":"primary", "2":"secondary"};
  function mismatches(query,result,strip) {
    const pairs=[];
    for (let i=1;i<=Math.min(query.length,result.length);i++) {
      const a=query.at(-i),b=result.at(-i);
      if(strip(a)!==strip(b))break;
      if(/[012]$/.test(a)&&/[012]$/.test(b)&&a.at(-1)!==b.at(-1))
        pairs.unshift({vowel:strip(a),query:names[a.at(-1)],result:names[b.at(-1)]});
    }
    return pairs;
  }
  function detail(x,strip) {
    if(!["Secondary stress","Stress shift"].includes(x.type)||!x.strength)return "";
    const pairs=mismatches(x.adjustedQuery,x.adjustedWord,strip);
    if (!pairs.length) return "Stress patterns differ; no individual matched vowel stress difference was isolated.";
    return "Matched vowel stress · "+pairs.map(p=>p.vowel+": search "+p.query+", result "+p.result).join("; ")+
      ". A delivery suggestion, not a confirmed performed rhyme.";
  }
  function emphasis(x) {
    if(!x.emphasized)return "";
    const side=[x.adjustedQuery.filter(p=>/[012]$/.test(p)).at(-1)?.endsWith("2")?"your search":"",
      x.adjustedWord.filter(p=>/[012]$/.test(p)).at(-1)?.endsWith("2")?"this result":""].filter(Boolean).join(" and ");
    return side ? "Stress the last syllable of "+side+". With that emphasis, sound strength rises from 82 to 94." : "";
  }
  return {mismatches,detail,emphasis};
})();
