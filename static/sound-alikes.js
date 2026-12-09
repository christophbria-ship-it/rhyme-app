/* A creative layer over existing results. It never changes rhyme ranks or
   claims that a stylized spelling has a dictionary pronunciation. */
(function (root) {
  'use strict';
  const spellings = {
    again:['agen'], all:['awl'], alright:['awright'], are:['ar'], baby:['baybee'],
    be:['bee'], because:["'cause",'cuz'], before:['bifore'], better:['bettah'],
    blue:['bloo'], break:['brayk'], breathe:['breeth'], bright:['bryte'],
    cold:['kold'], come:['kum'], could:['cud'], day:['dey'], deep:['deap'],
    do:['doo'], done:['dun'], dove:['duv'], dream:['dreem'], enough:['enuff'],
    everything:['evrything'], ever:['evah'], feelings:['feelins'], fire:['fyre'],
    flame:['flaym'], flower:['flowr'], flow:['flo','floh'], fly:['flai'],
    for:['fer'], free:['freee'], friend:['frend'], fields:['fieldz'], from:['frum'], frown:['froun'],
    give:['giv'], glow:['glo','gloh'], glove:['gluv'], going:["goin'"], gold:['gohld'],
    good:['gud'], gone:['gon'], got:['gaht'], great:['grayt'], hear:['heer'],
    heart:['hart'], heaven:['hevvin'], heavy:['hevy'], hey:['hai'], high:['hye'],
    hold:['hohld'], home:['hohm'], hope:['hoap'], hour:["ow'r"], how:['hau'],
    keep:['keap'], know:['knoh'], late:['layt'], leave:['leev'], light:['lite','lyte'],
    little:['lil'], live:['liv'], look:['luk'], lose:['looz'], love:['luv'],
    maybe:['maybee'], mind:['mynd'], miss:['mis'], moon:['muun'], more:['moar'],
    move:['moov'], music:['muzik'], never:['nevah'], night:['nite','nyte'],
    no:['noh'], now:['naow'], of:['uhv'], old:['ohld'], one:['wun'], orange:['or-inj'],
    out:['owt'], place:['playss'], pretty:['preddy'], quiet:['kwyet'], rain:['rayn'],
    red:['redd'], remember:['rememba'], rhyme:['ryme'], ride:['ryde'],
    right:['rite','ryte'], river:['rivuh'], rock:['rok'], room:['ruum'], rough:['ruff'],
    run:['runn'], said:['sed'], say:['sey'], shadow:['shadoh'],
    shake:['shayk'], shields:['shieldz'], show:['shoh'], sky:['skai'], slow:['slo','sloh'],
    snow:['snoh'], some:['sum'], sound:['sownd'], space:['spays'], stay:['stey'],
    stop:['stahp'], street:['streat'], sun:['sunn'], take:['tayk'], talk:['tawk'],
    tell:['tel'], that:['thatt'], the:['thuh'], thing:['thang'], through:['thru'],
    tight:['tyte'], time:['tyme'], to:['tuh'], tonight:['tonite'], together:['tagetha'],
    tough:['tuff'], true:['troo'], under:['undah'], up:['upp'],
    wait:['wayt'], walk:['wawk'], want:['wahnt'], was:['wuz'], water:['watah'],
    way:['wey'], were:['wur'], what:['whut'], white:['whyte'], whole:['hohl'],
    will:['wil'], wind:['wynnd'], words:['wurdz'], world:['wurld'], write:['ryte'],
    yeah:['yeh'], year:['yeer'], yields:['yieldz'], you:['ya'], your:['yer']
  };
  const suffixes = [
    [/ight$/, ['yte','iyt']],
    [/ee$/, ['eey']],
    [/ain$/, ['ayn']],
    [/aze$/, ['ayze']],
    [/ace$/, ['ayce']]
  ];
  function spellingOptions(word, syllables) {
    const choices = Object.hasOwn(spellings, word) ? [...spellings[word]] : [];
    if (syllables === 1 && /^[a-z]{3,10}$/.test(word) && !/(?:eight|aight)$/.test(word)) {
      for (const [tail, endings] of suffixes) if (tail.test(word)) {
        for (const ending of endings) choices.push(word.replace(tail,ending));
        break;
      }
    }
    return [...new Set(choices)];
  }
  function suggest(reply, tier='all', limit=12) {
    if (!reply || typeof reply.word !== 'string') return [];
    const w = reply.word.toLowerCase();
    const buckets = ['perfect','near','slant'];
    const seen = new Set([w, ...buckets.flatMap(t=>(reply[t]||[]).map(r=>r.word))]);
    const querySyllables = (reply.pronunciations?.[0]||'').split(' ').filter(x=>/\d$/.test(x)).length;
    const anchors = reply.known ? [{word:w,syllables:querySyllables,tier:'query'}] : [];
    for (const t of buckets) {
      if (tier !== 'all' && t !== tier && !(tier === 'close' && t !== 'slant')) continue;
      anchors.push(...(reply[t]||[]).filter(x=>x.conf==='dict' && x.freq>=2).slice(0,36).map(x=>({...x,tier:t})));
    }
    const output=[];
    function add(a,picked) {
      if (!picked || seen.has(picked) || output.length >= limit) return;
      seen.add(picked);
      const conventional=Object.hasOwn(spellings,a.word)&&spellings[a.word].includes(picked);
      output.push({text:picked,source:a.word,tier:a.tier,kind:conventional?'alternate':'coined'});
    }
    const query=anchors[0]?.tier==='query'?anchors.shift():null;
    if (query) for(const value of spellingOptions(query.word,query.syllables).filter(x=>!seen.has(x)).slice(0,2)) add(query,value);
    // One form per source first. Avoid flooding the card with variations of one word.
    for (let pass=0;pass<2;pass++) for(const a of anchors) {
      const options=spellingOptions(a.word,a.syllables), value=options.find(x=>!seen.has(x));
      add(a,value);
    }
    return output;
  }
  if (typeof module === 'object' && module.exports) module.exports = {suggest};
  else root.SoundAlikes = {suggest};
})(typeof globalThis === 'object' ? globalThis : this);
