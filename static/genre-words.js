// Optional writing cues. A match earns one ranking bonus per row, regardless
// of how often a cue occurs. No cue supplies a pronunciation or a result.
const genreWords = (() => {
  const cues = {
    Rap: "street flow beat mic crew bars block track freestyle money grind hustle bass verse hip hop rap stage cypher rhyme rhymes battle booth crown hook truth city dreams game",
    Country: "truck road river dirt home town whiskey guitar bar train country farm boots beer horse gravel porch fence county wheel highway dust miles heartache headlights",
    Rock: "fire scream rage guitar night heart break loud blood wild rock stage electric amp thunder lightning spark smoke wire crash rebel scars burn roar",
    Folk: "mountain water valley trees wood road earth moon wind river sea rain stone sky trail forest fields pine hills wander willow story tide old lantern",
    Bluegrass: "banjo fiddle mandolin strings picking whistle train coal hills hollow creek cabin ridge rail mine pines mountain mill valley roots lonesome home",
    Blues: "blues trouble pain rain lonely crossroads midnight train whiskey cry tears soul weary heartache broke lost empty low downtown burden cold floor",
    Metal: "steel iron blade storm shadow ash fire chains fury flame thunder scream darkness death war blood grave power fear beast silence rise fall",
    Pop: "love dance night kiss light heart party dream lights stars touch forever tonight summer glow shine spark falling sweet radio young wild",
    Reggae: "roots rhythm bass island sun freedom peace unity love ocean tide waves breeze rise justice sound light hope people truth fire morning",
    Soul: "soul love touch heart groove feel feeling tender hold arms baby voice sweet kiss pain tears desire mercy grace healing faith joy",
  };
  const sets = new Map(Object.entries(cues).map(([name, words]) => [name, new Set(words.split(" "))]));
  return {
    choices: ["Any", ...sets.keys()],
    match: (name, parts) => {
      const words = sets.get(name);
      return words && parts.find(word => words.has(word.toLowerCase()));
    },
  };
})();
