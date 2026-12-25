// Optional local presentation preference, not a semantic moderation system.
window.SuggestionLanguage = (() => {
  // Complete ordinary words; exact mushroom variants are not obscenity.
  const coarse = /\b(?:(?:mother|mind|cluster)?fuck\w*|(?:bull|horse|bat|dog|chicken|dip|jack|ape)?shit(?!akes?\b)\w*|bloody[ -]+hell|gobshites?|nigg(?:a|er)s?|shat|(?:blow|hand|rim)[ -]?jobs?|titt(?:y|ies)|hard[-‐‑]?ons?|cumming|douche(?:[ -]?bag)s?|pricks?|cunts?|(?:bad|dead|dumb|jack|smart|hard|wise)?ass(?:es|holes?)?|arse(?:s|holes?)?|bitch\w*|dick(?:head)?s?|piss\w*|cock(?:sucker)?s?|puss(?:y|ies|ys)|bastard\w*|twats?|wank(?:s|ed|ing|ers?)?|turds?|crap(?:s|py|ped|ping)?|(?:god)?damn(?:s|ed|ing)?|bollock(?:s|ed|ing)?)\b/i;
  // Deliberately finite, reviewed obfuscations. Do not strip all punctuation
  // or map all digits: that would corrupt innocent abbreviations and words.
  const masked = /(?:^|[^\p{L}\p{N}_])(?:f[\*#@]ck(?:ing|ed|er|ers|s)?|f\*\*k(?:ing|ed|er|ers|s)?|f\*{3,5}(?:ing|ed|er|ers|s)?|fuk(?:ing|in|ed|er|s)?|fkn|phuck(?:ing|ed|er|ers|s)?|f[ .-]+u[ .-]+c[ .-]+k|sh[*!1]t(?:s|ty|ting)?|s[ .-]+h[ .-]+i[ .-]+t|b[*!1]tch(?:es|ing)?|c\*nt(?:s)?|cu\*t(?:s)?|c[ .-]+u[ .-]+n[ .-]+t|a[*$]{2}hole(?:s)?|p[*!]ss(?:ed|ing)?|d[*!]ck(?:s|head)?|c\*ck(?:s)?|d@mn(?:ed|ing)?|w\*nker(?:s)?|b\*llocks|gobsh\*te(?:s)?|ar\$ehole(?:s)?)(?=$|[^\p{L}\p{N}_*])/iu;
  function hasProfanity(text) {
    if(typeof text!=="string")return false;
    // Evaluate a temporary normalized string. NEVER replace the user's text.
    const candidate=text.normalize("NFKC").replace(/[\u00ad\u200b-\u200d\u2060\ufeff]/g,"");
    return coarse.test(candidate)||masked.test(candidate);
  }
  // Documented leading elisions are ordinary lyric/grammar forms, not names.
  // Keep the review finite: fragments and case-only records retain their
  // existing explicit Names gate even when a pronunciation is available.
  const leadingElisions = new Map([
    ["'cause", "Informal reduction"],
    ["'cos", "Informal / British spelling"],
    ["'tis", "Poetic contraction"],
    ["'course", "Informal ellipsis"]
  ]);
  function reviewedLeadingElision(word, lex) {
    const register = leadingElisions.get(word);
    if (!register || !lex || lex.caseOnly.has(word)) return false;
    const entry = lex.informalWords.get(word) || lex.reviewedWords.get(word);
    return !!(entry && entry.register === register && entry.source &&
      entry.url && !entry.names_only);
  }
  return {hasProfanity, reviewedLeadingElision};
})();
