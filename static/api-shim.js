// In-browser port of engine.py: answers /api/* fetches locally so the app runs as a static site.
(()=>{
const VOWELS=new Set("AA AE AH AO AW AY EH ER EY IH IY OW OY UH UW".split(" ")),FAM={},MANNER={};
Object.entries({STOP_V:"B D G",STOP_U:"P T K",FRIC_V:"V DH Z ZH",FRIC_U:"F TH S SH HH",NAS:"M N NG",LIQ:"L R",AFF:"CH JH",GLD:"W Y"}).forEach(([g,ps])=>ps.split(" ").forEach(p=>FAM[p]=g));
Object.entries({stop:"B D G P T K",fric:"V DH Z ZH F TH S SH HH",aff:"CH JH",nas:"M N NG",liq:"L R",gld:"W Y"}).forEach(([g,ps])=>ps.split(" ").forEach(p=>MANNER[p]=g));
const strip=p=>p.replace(/\d/g,""),isV=p=>VOWELS.has(strip(p)),SLANT_MIN=0.6,WORD_RE=/^[a-zà-öø-ÿ][a-zà-öø-ÿ'.\-]{0,44}$/;
function tail(ph){for(const m of["1","2"]){for(let i=ph.length-1;i>=0;i--)if(ph[i].endsWith(m))return ph.slice(i)}
  for(let i=ph.length-1;i>=0;i--)if(isV(ph[i]))return ph.slice(i);return ph}
function keys(ph,raw){if(!Array.isArray(raw))raw=tail(ph);const t=raw.map(strip),stressed=raw.some(p=>/[12]$/.test(p));
  return{perfect:t.join(" "),family:t.map(p=>VOWELS.has(p)?p:(FAM[p]||p)).join(" "),
    asson:(stressed?"":"u:")+t.filter(p=>VOWELS.has(p)).join(" "),conson:t.map(p=>VOWELS.has(p)?"*":p).join(" ")}}
function segments(ph,raw){if(!Array.isArray(raw))raw=tail(ph);const s=[];for(const p of raw.map(strip)){if(VOWELS.has(p))s.push([]);else if(s.length)s[s.length-1].push(p)}return s}
// Called only for matching vowel sequences.
function oneInnerCodaChange(a,b){if(!a.length||a.length!==b.length||a.slice(0,-1).some((x,i)=>x.join(' ')!==b[i].join(' ')))return false;
  const [short,long]=[a.at(-1),b.at(-1)].sort((x,y)=>x.length-y.length);
  return short.length>=2&&long.length===short.length+1&&short.at(-1)===long.at(-1)&&
    long.slice(0,-1).some((_,i)=>[...long.slice(0,i),...long.slice(i+1)].every((p,j)=>p===short[j]))}
function verifiedInnerChange(a,b){
  if(!a.length||a.length!==b.length)return false;
  const changes=a.map((x,i)=>x.join(' ')===b[i].join(' ')?-1:i).filter(i=>i>=0);
  if(changes.length!==1)return false;
  const j=changes[0],[short,long]=[a[j],b[j]].sort((x,y)=>x.length-y.length),first=j===a.length-1?1:0;
  return short.length>=1+first&&long.length===short.length+1&&short.at(-1)===long.at(-1)&&
    long.slice(0,-1).some((_,i)=>i>=first&&[...long.slice(0,i),...long.slice(i+1)].every((p,k)=>p===short[k]))}
const VOICING_PAIRS=new Set(["B P","D T","G K","F V","DH TH","S Z","SH ZH","CH JH"]);
const PLACE_GROUPS=["M N NG","P T K","B D G","F TH","S SH","Z ZH","V DH"].map(g=>new Set(g.split(" ")));
const STOP_END=new Set(["B","D","G","P","T","K"]), NARROW_END=new Set(["F","V","TH","DH","SH","ZH","CH","JH"]);
const NASAL_CLUSTERS=new Set(["M B","N D","N JH","NG G"]);
function closeCodaScore(a,b){
  if(!a.length||a.length!==b.length)return 0;
  const changes=a.map((x,i)=>x.join(" ")===b[i].join(" ")?-1:i).filter(i=>i>=0);
  if(changes.length!==1)return 0;
  const i=changes[0],x=a[i],y=b[i];
  if(x.length===y.length){
    const edits=x.flatMap((p,j)=>p===y[j]?[]:[[p,y[j]]]);
    if(edits.length===1){
      const [p,q]=edits[0];
      if(VOICING_PAIRS.has([p,q].sort().join(" ")))return 1;
      const nasal=PLACE_GROUPS[0].has(p)&&PLACE_GROUPS[0].has(q);
      const pair=[p,q].sort().join(" ");
      if(nasal||(i<a.length-1&&(PLACE_GROUPS.some(g=>g.has(p)&&g.has(q))||pair==="DH Z"))||
        (x.length===2&&x[0]===y[0]&&PLACE_GROUPS[0].has(x[0])&&pair==="S TH"))return .82;
    }
    if(i<a.length-1&&NASAL_CLUSTERS.has(x.join(" "))&&NASAL_CLUSTERS.has(y.join(" ")))return .72;
    return 0;
  }
  if(verifiedInnerChange(a,b))return .9;
  const [short,long]=[x,y].sort((p,q)=>p.length-q.length);
  if(short.length!==1||long.length!==2||short[0]!==long[1])return 0;
  return a.length>1||(["L","R"].includes(long[0])&&STOP_END.has(short[0]))||
    (STOP_END.has(long[0])&&NARROW_END.has(short[0])) ? .76 : 0;
}

function consSim(a,b){if(a.length!==b.length||!a.length)return 0;let tot=0;
  for(let i=0;i<a.length;i++){const x=a[i],y=b[i];let sc;
    if(!x.length&&!y.length)sc=1;else if(!x.length||!y.length)sc=0;
    else{const p=x[x.length-1],q=y[y.length-1];sc=p===q?1:FAM[p]===FAM[q]?0.8:MANNER[p]===MANNER[q]?0.6:0.2;if(x.length!==y.length)sc*=0.8}
    tot+=sc}return tot/a.length}
// Compare from the end so a short candidate never scans a whole verse.
function matched(a,b){
  let n=0;
  for(let i=1;i<=Math.min(a.length,b.length);i++){
    const phone=strip(a[a.length-i]);
    if(phone!==strip(b[b.length-i]))break;
    if(VOWELS.has(phone))n++;
  }
  return n;
}
let W=null,ready,failed=false;
const manifest=__DICTIONARY_MANIFEST__;
const pendingFiles=new Map();
// Let the existing downloads start immediately, but allow
// the app shell to reach its first paint before parsing dictionary JSON.
const dictionaryShellReady=new Promise(resolve=>{
  let settled=false,timer,frame;
  const finish=()=>{
    if(settled)return;
    settled=true;
    clearTimeout(timer);
    if(frame!==undefined)cancelAnimationFrame(frame);
    performance.mark("dictionary-shell-ready");
    resolve();
  };
  function afterDOM(){
    if(document.hidden){finish();return}
    timer=setTimeout(finish,150);
    frame=requestAnimationFrame(()=>setTimeout(finish,0));
  }
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",afterDOM,{once:true});
  else afterDOM();
});

const coreBytes=Object.entries(manifest.bytes).reduce((total,[path,bytes])=>
  total+(/^data\/(words-\d+|lex|themes|expressions)\.json$/.test(path)?bytes:0),0);
const transferTimeout=(normal,bytes)=>window.deviceHealth?.transferTimeout?.(normal,bytes)??normal;

// Keep intact files across interrupted attempts. Concurrent retries share
// the same downloads until the complete dataset can be consumed.
// Read response bodies concurrently, but serialize JSON parsing in yielding
// tasks so ordinary interaction can run between completed word shards.
let wordParseQueue=Promise.resolve();
function parseWordShard(buffer,signal){
  const task=wordParseQueue.then(async()=>{
    await dictionaryShellReady;
    const parse=()=>{
      if(signal.aborted)throw new DOMException("Dictionary request aborted","AbortError");
      return JSON.parse(new TextDecoder().decode(buffer));
    };
    if(window.scheduler?.postTask)return scheduler.postTask(parse,{priority:"background",signal});
    return new Promise((resolve,reject)=>setTimeout(()=>{try{resolve(parse())}catch(error){reject(error)}},0));
  });
  wordParseQueue=task.then(()=>undefined,()=>undefined);
  return task;
}
function dictionaryFile(name,expected){
  if(pendingFiles.has(name))return pendingFiles.get(name);
  const url=new URL("data/"+name,document.baseURI);
  const integrity=manifest.integrity["data/"+name];
  const request=(async()=>{
    // Bound both the headers and body. A stalled connection should expose
    // the manual retry without waiting through a second identical timeout.
    const controller=new AbortController();
    const timer=setTimeout(()=>controller.abort(),transferTimeout(name==="themes.json"?4000:30000,coreBytes));
    try{
      for(const cache of ["default","reload"]){
        try{
          const response=await fetch(url,{cache,integrity,signal:controller.signal});
          if(!response.ok)throw new Error("HTTP "+response.status);
          const data=/^words-\d+\.json$/.test(name)
            ? await parseWordShard(await response.arrayBuffer(),controller.signal)
            : await response.json();
          if(expected!==undefined && (!Array.isArray(data)||data.length!==expected))
            throw new Error("Incomplete dictionary");
          return data;
        }catch(error){
          window.deviceHealth?.log("Dictionary "+name+" "+cache,error);
          if(controller.signal.aborted||cache==="reload")throw new Error("Cannot load "+name,{cause:error});
        }
      }
    }finally{
      clearTimeout(timer);
    }
  })().catch(error=>{
    pendingFiles.delete(name);
    throw error;
  });
  pendingFiles.set(name,request);
  return request;
}
async function buildDictionary(){
  const man=manifest,size=Math.ceil(man.words/man.shards);
  const shards=Array.from({length:man.shards},(_,i)=>
    dictionaryFile(`words-${i}.json`,Math.min(size,man.words-i*size)));
  // Download mood data alongside the required files without gating sound search on it.
  ensureThemes();
  const [parts,lx]=await Promise.all([Promise.all(shards),dictionaryFile("lex.json")]);
  for(const name of pendingFiles.keys())if(name!=="themes.json")pendingFiles.delete(name);
  let maxWordLength=0;
  const words=[],info=new Map(),alternate=new Map(),suffixBuckets=new Array(26*26),extendedSuffixBuckets=new Map();
  const spelling=/^[a-zà-öø-ÿ]{2,}$/;
  const idx={embedded:new Map(),echo:new Map(),perfect:new Map(),family:new Map(),asson:new Map(),conson:new Map()};
  const groups=new Map(),positions=new Map(),suffixIndexes=new Map();
  const confidence=["dict","derived","g2p"];
  function decode(reading){
    const ph=new Array(reading.length);
    for(let i=0;i<ph.length;i++)ph[i]=man.phones[reading[i]];
    return ph;
  }
  function bucket(map,key,id){
    let ids=map.get(key);
    if(!ids)map.set(key,ids=[id]);
    return ids;
  }
  function append(ids,id){
    if(ids[ids.length-1]!==id)ids.push(id);
  }
  function add(map,key,id){
    append(bucket(map,key,id),id);
  }
  function endingIndexes(encoded,ph,start,id){
    // The encoded ending includes stress. All occurrences reuse the same index arrays.
    const from=Math.max(0,start),key=encoded.slice(from);
    let targets=suffixIndexes.get(key);
    if(targets)return targets;
    let perfect="",family="",asson="",conson="",gap="";
    for(let i=from;i<ph.length;i++){
      const phone=ph[i],mark=phone[phone.length-1];
      const vowel=mark==="0"||mark==="1"||mark==="2";
      const sound=vowel?phone.slice(0,-1):phone;
      perfect+=gap+sound;
      family+=gap+(vowel?sound:FAM[sound]||sound);
      conson+=gap+(vowel?"*":sound);
      if(vowel)asson+=(asson?" ":"")+sound;
      gap=" ";
    }
    if(start<0||ph[start].endsWith("0"))asson="u:"+asson;
    let grouped=groups.get(asson);
    if(!grouped)groups.set(asson,grouped=new Map());
    // A vowel sequence and consonant mask fully determine the coda.
    targets=[bucket(idx.perfect,perfect,id),bucket(idx.family,family,id),
      bucket(idx.asson,asson,id),bucket(idx.conson,conson,id),bucket(grouped,conson,id)];
    suffixIndexes.set(key,targets);
    return targets;
  }
  // Build the four suffix keys and the coda groups in one pass over the phones.
  // Use the shared phone codebook and reuse the arrays of parts of speech.
  // The search box is already interactive. Let input and painting run while
  // building the dictionary, keeping the partial index private until ready.
  // Boosted scheduler continuations can starve ordinary timers such as
  // autocomplete. Periodically resume at timer priority even on Chromium.
  let slices=0;
  function pause(){
    if(++slices%3 && window.scheduler?.yield)return window.scheduler.yield();
    return new Promise(done=>setTimeout(done,0));
  }
  // Keep the hot loop synchronous. Release each batch of raw rows once
  // its records have been indexed, including before a cooperative pause.
  function indexBatch(part,first,end){
    for(let row=first;row<end;row++){
      const [w,syl,freq,pos,raw,cf]=part[row];
      part[row]=null;
      const id=words.length;
      words.push(w);
      if(w.length>maxWordLength)maxWordLength=w.length;
      // Group eligible dictionary words in source order for rare unknown spellings.
      if(!cf && spelling.test(w)){
        const key=w.slice(-2),first=key.charCodeAt(0)-97,last=key.charCodeAt(1)-97;
        if(first>=0&&first<26&&last>=0&&last<26){
          const ending=first*26+last,ids=suffixBuckets[ending];
          if(ids)ids.push(id);
          else suffixBuckets[ending]=[id];
        }else{
          const ids=extendedSuffixBuckets.get(key);
          if(ids)ids.push(id);
          else extendedSuffixBuckets.set(key,[id]);
        }
      }
      let tags=positions.get(pos);
      if(!tags)positions.set(pos,tags=pos?pos.split(","):[]);
      const encoded=raw.includes("|")?raw.split("|"):[raw];
      const pl=encoded.map(decode);
      info.set(w,{syl,freq,pos:tags,len:w.length,prons:pl,segs:null,conf:confidence[cf||0]});
      for(let reading=0;reading<pl.length;reading++){
        const ph=pl[reading];
        let primary=-1,secondary=-1,weak=-1,previous=-1,last=-1;
        for(let i=0;i<ph.length;i++){
          const phone=ph[i];
          switch(phone[phone.length-1]){
            case "1":primary=i;break;
            case "2":secondary=i;break;
            case "0":weak=i;break;
            default:continue;
          }
          // Embedded queries start at any vowel, even before primary stress.
          // Reuse interned phone strings and store only dictionary row IDs.
          if(cf!==2){
            let next=idx.embedded.get(phone);
            if(!next)idx.embedded.set(phone,next=new Map());
            add(next,ph[i+1],id);
          }
          previous=last;
          last=i;
        }
        // Echoes can cross the stressed boundary. Capture both vowels while
        // scanning for stress so the first echo search needs no dictionary walk.
        if(cf!==2&&previous>=0)add(idx.echo,ph[previous].slice(0,-1)+" "+ph[last].slice(0,-1),w);
        if(cf!==2&&secondary>primary&&primary>=0)add(alternate,ph.slice(secondary).map(strip).join(" "),w);
        const start=primary>=0?primary:secondary>=0?secondary:weak;
        for(const ids of endingIndexes(encoded[reading],ph,start,id))append(ids,id);
      }
    }
  }
  let deadline=performance.now()+12;
  for(const part of parts){
    for(let first=0;first<part.length;first+=512){
      indexBatch(part,first,Math.min(first+512,part.length));
      if(performance.now()>=deadline){
        await pause();
        deadline=performance.now()+12;
      }
    }
  }
  suffixIndexes.clear();
  if(info.size!==man.words)throw new Error("Dictionary word count mismatch");
  const assonsig=new Map();
  function getSegments(key){
    if(assonsig.has(key))return assonsig.get(key);
    const bucket=groups.get(key);
    if(!bucket)return;
    const result=new Map();
    for(const [mask,ids] of bucket){
      const sig=[];
      for(const c of mask.split(" "))if(c==="*")sig.push([]);else if(sig.length)sig.at(-1).push(c);
      result.set(mask,{sig,ids})
    }
    assonsig.set(key,result);
    return result;
  }
  // A first miss used to build every 2–6 letter suffix on the UI thread.
  // Each lookup needs just one bucket. Release its IDs once the winners exist.
  const winners=new Map();
  const suffix={get(key){
    if(key.length<2||key.length>6||!spelling.test(key))return;
    const tail=key.slice(-2),first=tail.charCodeAt(0)-97,last=tail.charCodeAt(1)-97;
    const ascii=first>=0&&first<26&&last>=0&&last<26,ending=first*26+last;
    const ids=ascii?suffixBuckets[ending]:extendedSuffixBuckets.get(tail);
    if(ids){
      for(const id of ids){
        const word=words[id], freq=info.get(word).freq;
        for(let n=2;n<=Math.min(word.length,6);n++){
          const part=word.slice(-n), best=winners.get(part);
          if(!best || info.get(best).freq<freq)winners.set(part,word);
        }
      }
      if(ascii)suffixBuckets[ending]=undefined;
      else extendedSuffixBuckets.delete(tail);
    }
    return winners.get(key);
  }};
  const sorted=words.slice().sort();
  const lex={contractions:lx.contractions||{forms:{},readings:{},form_sources:{}},rare:new Map(Object.entries(lx.rare||{})),informalWords:new Map(Object.entries(lx.informal_words||{})),reviewedWords:new Map(Object.entries(lx.reviewed_words||{})),additionalSenses:new Set(lx.additional_senses||[]),withheldExpressions:new Set(lx.withheld_expressions||[]),examples:lx.reading_examples||{},supplements:lx.supplements||{},contextual:Object.assign(Object.create(null),lx.contextual_readings||{}),performance:Object.assign(Object.create(null),lx.performance_readings||{}),informalChoices:Object.assign(Object.create(null),lx.informal_spelling_choices||{}),lyricSpellings:new Set(lx.lyric_spellings),aliases:new Map(Object.entries(lx.lyric_aliases||{})),querySpellingAliases:new Map(Object.entries(lx.query_spelling_aliases||{})),stop:new Set(lx.stop),relStop:new Set(lx.rel_stop),func:new Set(lx.func),particles:new Set(lx.particles),filler:new Set(lx.filler),cliches:lx.cliches,params:lx.params,caseOnly:new Set(lx.case_only||[])};
  W={words,maxWordLength,info,idx,suffix,sorted,assonsig:{get:getSegments},alternate,...moodData,lex};
}
function startDictionary(){
  failed=false;
  ready=buildDictionary();
  window.RHYME_READY=ready;
  ready.catch(error=>{
    failed=true;
    window.deviceHealth?.log("Dictionary startup",error);
  });
}

const segsOf=c=>{const i=W.info.get(c);return i.segs||(i.segs=i.prons.map(segments))};
function prons(w){if(W.info.has(w))return[W.info.get(w).prons,false,w];
  for(let n=Math.min(w.length,6);n>1;n--){const s=W.suffix.get(w.slice(-n));if(s)return[W.info.get(s).prons,true,s]}return[[],true,null]}
const cache=new Map();
function candidates(w){if(cache.has(w))return cache.get(w);const[pl,guessed,src]=prons(w);
  const out={prons:pl,guessed,src,perfect:[],near:[],slant:[]},seen=new Set([w]),ks=pl.map(keys),sg=pl.map(segments);
  for(const[tier,name]of[["perfect","perfect"],["near","family"]])pl.forEach((ph,j)=>{for(const i of W.idx[name].get(ks[j][name])||[]){const c=W.words[i];
    if(seen.has(c))continue;seen.add(c);const m=tier==="perfect"?Math.max(...W.info.get(c).prons.map(q=>matched(ph,q))):0;out[tier].push([c,m,1])}});
  const slant=new Map();pl.forEach((ph,j)=>{const k=ks[j];if(k.asson.startsWith("u:"))return;
    for(const{sig,ids}of(W.assonsig.get(k.asson)||new Map()).values()){
      if(oneInnerCodaChange(sg[j],sig)){
        for(const i of ids){const c=W.words[i];if(seen.has(c))continue;seen.add(c);slant.delete(c);out.near.push([c,0,0.9])}
        continue
      }
      const sc=consSim(sg[j],sig);if(sc<SLANT_MIN)continue;
      for(const i of ids){const c=W.words[i];if(!seen.has(c)&&sc>(slant.get(c)||0))slant.set(c,sc)}}
    if(sg[j].reduce((a,x)=>a+x.length,0)>=2)for(const i of W.idx.conson.get(k.conson)||[]){const c=W.words[i];if(!seen.has(c)&&!slant.has(c))slant.set(c,SLANT_MIN)}});
  out.slant=[...slant].map(([c,sc])=>[c,0,Math.round(sc*1000)/1000]);if(cache.size>64)cache.clear();cache.set(w,out);return out}
const cmp=(a,b)=>a<b?-1:a>b?1:0;
const SORTS={score:(a,b)=>(a.conf!=="dict")-(b.conf!=="dict")||b.matched_syllables-a.matched_syllables||b.score-a.score||b.freq-a.freq||cmp(a.word,b.word),
  freq:(a,b)=>b.freq-a.freq||cmp(a.word,b.word),alpha:(a,b)=>cmp(a.word,b.word),length:(a,b)=>a.len-b.len||cmp(a.word,b.word),
  syllables:(a,b)=>a.syllables-b.syllables||b.freq-a.freq};
// A search candidate already carries its exact dictionary record. Avoid
// looking it up again and allocate no two-string confidence array per row.
function verifiedResultRecord(w,inf){
  const dictionary=inf.conf==="dict";
  if(!dictionary&&inf.conf!=="derived")return false;
  const lex=W.lex;
  if(lex.caseOnly.has(w))return false;
  return inf.pos.length>0||(dictionary&&(lex.lyricSpellings.has(w)||Object.hasOwn(lex.contractions.forms,w)||lex.reviewedWords.get(w)?.register==="Pronoun"))||
    lex.informalWords.has(w)||lex.reviewedWords.has(w);
}
const verifiedResultWord=w=>verifiedResultRecord(w,W.info.get(w));
function verifiedCloseCandidates(cd,w){
  const seen=new Set([w,...cd.perfect.map(c=>c[0])]),scores=new Map();
  for(const phones of cd.prons){
    const {asson}=keys(phones);
    if(asson.startsWith("u:"))continue;
    const coda=segments(phones);
    for(const {sig,ids} of (W.assonsig.get(asson)||new Map()).values()){
      const score=closeCodaScore(coda,sig);
      if(!score)continue;
      for(const i of ids){const c=W.words[i];if(!seen.has(c)&&score>(scores.get(c)||0))scores.set(c,score)}
    }
  }
  return [...scores].map(([c,score])=>[c,0,score]);
}
function rhymes(q,lineNames=null,lineClassified=false){const raw=(q.get("word")||"").trim();if(!raw)return[400,{error:"missing 'word' parameter"}];
  const sort=q.get("sort")||"score";if(!SORTS[sort])return[400,{error:"invalid sort"}];
  const pos=q.get("pos")?q.get("pos").split(","):null;if(pos&&!pos.every(p=>["n","v","adj","adv","interj","prep","conj"].includes(p)))return[400,{error:"invalid pos"}];
  const num=k=>{const v=q.get(k);if(!v)return null;const n=Number(v);if(isNaN(n))throw 0;return n};
  let syl,minl,maxl,minf;try{syl=q.get("syllables")?q.get("syllables").split(",").filter(x=>x.trim()).map(x=>{const n=parseInt(x,10);if(isNaN(n)||!/^\s*-?\d+\s*$/.test(x))throw 0;return n}):null;
    minl=num("min_len");maxl=num("max_len");minf=num("min_freq")}catch(e){return[400,{error:"invalid number"}]}
  const original=abbreviationKey(caseKey(lookupText(raw))),w=W.lex.aliases.get(original)||original;if(!WORD_RE.test(w))return[400,{error:"invalid word"}];
  const mm=q.get("min_match");let minM=0;if(mm){if(!/^\d+$/.test(mm))return[400,{error:"invalid min_match"}];minM=parseInt(mm,10);if(minM<1||minM>8)return[400,{error:"invalid min_match"}]}
  const theme=q.get("theme")||null,themeOnly=["1","true"].includes(q.get("theme_only"));if(theme&&theme!=="related"&&!W.tsets[theme])return[400,{error:"unknown theme"}];
  const tset=theme?(theme==="related"?relatedSet(w):W.tsets[theme]):null;
  const t0=performance.now(),cd=candidates(w),limit=Math.min(parseInt(q.get("limit")||"300",10),5000);
  const res={word:w,known:!cd.guessed,confidence:W.info.has(w)?W.info.get(w).conf:"guess",guessed_from:cd.guessed?cd.src:null,pronunciations:cd.prons.map(p=>p.join(" ")),perfect:[],near:[],slant:[]};
  if(original!==w){res.word=original;res.reading=w}
  const verified=["1","true"].includes(q.get("verified_words"));
  for(const tier of["perfect","near","slant"]){const items=[];
    if(verified&&(tier==="slant"||!["dict","derived"].includes(res.confidence))){res[tier+"_total"]=0;continue}
    const pool=verified&&tier==="near"?verifiedCloseCandidates(cd,w):cd[tier];
    for(const[c,m,sc]of pool){const inf=W.info.get(c);
      if(verified&&!verifiedResultRecord(c,inf))continue;
      if(lineNames!==null&&(!["dict","derived"].includes(inf.conf)||!/[aeiouy]/.test(c)||(!lineNames&&W.lex.caseOnly.has(c))))continue;
      if(lineClassified&&!(verifiedResultWord(c)||(lineNames&&W.lex.caseOnly.has(c))))continue;
      if(syl&&syl.length&&!syl.includes(inf.syl))continue;if(pos&&!inf.pos.some(p=>pos.includes(p)))continue;
      if(minl&&inf.len<minl)continue;if(maxl&&inf.len>maxl)continue;if(minf!=null&&inf.freq<minf)continue;if(minM&&m<minM)continue;
      items.push({word:c,syllables:inf.syl,freq:inf.freq,pos:inf.pos,len:inf.len,matched_syllables:m,score:sc,conf:inf.conf,themed:!!tset&&tset.has(c)})}
    let its=tset&&themeOnly?items.filter(x=>x.themed):items;its.sort(SORTS[sort]);if(lineNames!==null)its.sort((a,b)=>Number(!a.pos.length&&!verifiedResultWord(a.word))-Number(!b.pos.length&&!verifiedResultWord(b.word)));if(tset)its.sort((a,b)=>(!a.themed)-(!b.themed));
    res[tier+"_total"]=its.length;res[tier]=its.slice(0,limit)}
  res.theme=theme;res.themed_total=tset?["perfect","near","slant"].reduce((a,t)=>a+res[t].filter(x=>x.themed).length,0):0;
  res.elapsed_ms=Math.round((performance.now()-t0)*100)/100;return[200,res]}
// Match Engine.common_contraction without admitting names or trailing possessives.
function commonContraction(w){
  if(!/^(?:[a-z]+(?:n't|'(?:ll|re|ve|m|d)|'all)|(?:he|she|it|that|here|there|what|who|let)'s)$/.test(w))return false;
  const info=W.info.get(w);
  return info.conf==="dict"&&info.freq>=4.5&&!W.lex.caseOnly.has(w);
}
function suggest(q){const v=caseKey(lookupText(q.get("q")||"").trim()),lim=parseInt(q.get("limit")||"8",10);if(!v)return[200,{suggestions:[]}];
  let lo=0,hi=W.sorted.length;while(lo<hi){const m=(lo+hi)>>1;if(W.sorted[m]<v)lo=m+1;else hi=m}
  const out=[],verified=["1","true"].includes(q.get("verified_words"));for(let i=lo;i<W.sorted.length&&W.sorted[i].startsWith(v)&&out.length<400;i++)if(!verified||verifiedResultWord(W.sorted[i])||(v.includes("'")&&commonContraction(W.sorted[i])))out.push(W.sorted[i]);
  out.sort((a,b)=>W.info.get(b).freq-W.info.get(a).freq||a.length-b.length);return[200,{suggestions:out.slice(0,lim)}]}
// ---- songwriting: lyrics analysis & line helper (port of Engine.analyze / Engine.line_help) ----
// Retain original words for the meter. Only dictionary keys use ASCII punctuation.
const small =
  "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(
    " ",
  );
function number(n) {
  if (n < 20) return small[n];
  if (n < 100)
    return (
      "x x twenty thirty forty fifty sixty seventy eighty ninety".split(" ")[
        Math.floor(n / 10)
      ] + (n % 10 ? " " + small[n % 10] : "")
    );
  for (const [unit, name] of [
    [1e9, "billion"],
    [1e6, "million"],
    [1000, "thousand"],
    [100, "hundred"],
  ])
    if (n >= unit)
      return (
        number(Math.floor(n / unit)) +
        " " +
        name +
        (n % unit ? " " + number(n % unit) : "")
      );
}
// Match engine.expand_numbers. Read codes digit by digit without rounding.
const digits = s => Array.from(s, d => small[d]).join(" ");
function expandNumbers(text) {
  return text.replace(/\b(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\b/g,
    (_, whole, fraction) => {
      const n = whole.replaceAll(",", "");
      const spoken = n.length > 12 || n.startsWith("0") ? digits(n) : number(+n);
      return fraction ? spoken + " point " + digits(fraction) : spoken;
    });
}
// Only runs of three or more letters signal a held sound. Keep ordinary
// doubles intact and prune impossible spellings before extending a prefix.
function hasPrefix(sorted, prefix) {
  let lo = 0, hi = sorted.length;
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if (sorted[mid] < prefix) lo = mid + 1;
    else hi = mid;
  }
  return sorted[lo]?.startsWith(prefix);
}

function heldWord(raw, W, choices) {
  const word = raw.toLowerCase();
  if (W.info.get(word)?.conf === "dict") return raw;
  let prefixes = [""], start = 0;
  for (const run of word.matchAll(/([a-z])\1{2,}/g)) {
    const fixed = word.slice(start, run.index);
    start = run.index + run[0].length;
    const next = [];
    for (const prefix of prefixes) {
      const single = prefix + fixed + run[1];
      if (!hasPrefix(W.sorted, single)) continue;
      next.push(single);
      if (hasPrefix(W.sorted, single + run[1])) next.push(single + run[1]);
    }
    if (!next.length) return raw;
    prefixes = next;
  }
  let best = raw, frequency = -1;
  for (const prefix of prefixes) {
    const candidate = prefix + word.slice(start);
    const info = W.info.get(candidate);
    if (!info || info.conf === "g2p") continue;
    if (choices && !W.lex.caseOnly.has(candidate) && (info.pos.length || info.freq >= 4.5))
      choices.push(candidate);
    if (info.freq > frequency) {
      best = candidate;
      frequency = info.freq;
    }
  }
  return best;
}

function heldReading(text, W, choices) {
  const held = /([a-z])\1{2,}/i;
  if (!held.test(text)) return text;
  if (/^[a-z]+$/i.test(text)) return heldWord(text, W, choices);
  return text.replace(/[a-z]+/gi, word => held.test(word) ? heldWord(word, W) : word);
}

const TOKEN=/(?:(?:[Uu]\.[Ss]|[Aa]\.[Ii]|[Ii]\.[DdTt])\.?(?![A-Za-zÀ-ÖØ-öø-ÿ])|(?:['’ʼ]|‘(?=[nN]['’ʼ](?![A-Za-zÀ-ÖØ-öø-ÿ])))?[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'’‘ʼ]*(?:[-‐‑][A-Za-zÀ-ÖØ-öø-ÿ'’‘ʼ]+)*)/g;
const lookupText=text=>text.replace(/[’‘ʼ]/g,"'").replace(/[‐‑]/g,"-");
// Preserve capital N, unrelated initials, punctuation and hyphen boundaries.
function quoteTitles(text){
  // An entirely paired, title-case multiword quotation that begins with an
  // ambiguous elision is treated like curly quotes. Lowercase elisions stay
  // as written; the writer can choose Read as for genuine ambiguity.
  return text.replace(/(^|[^A-Za-z'])'([A-Z][A-Za-z]+(?:[ \t]+[A-Za-z]+)+)'(?![A-Za-z'])/g,
    (whole,lead,words)=>lead+"‘"+words+"’");
}
function performedText(text){
  const title=quoteTitles(text);
  if(!title.includes("n"))return title;
  return title.replace(/(?<![-‐‑])\b(rock[ \t]+)n(?=[ \t]+roll\b(?![-‐‑]))|(?<![-‐‑])\b(rhythm[ \t]+)n(?=[ \t]+blues\b(?![-‐‑]))|(?<![-‐‑])\b(drum[ \t]+)n(?=[ \t]+bass\b(?![-‐‑]))/gi,
    (match,rock,rhythm,drum)=>match.endsWith("n")?(rock||rhythm||drum)+"'n'":match);
}
function lookupTokens(text){
  const spoken=performedText(text);
  if(!spoken.includes("‘"))return expandNumbers(heldReading(lookupText(spoken), W)).match(TOKEN)||[];
  return (expandNumbers(spoken).match(TOKEN)||[]).map(token=>heldReading(lookupText(token), W));
}
function caseKey(raw){const bare=raw.replace(/\./g,""),entry=bare.length===2?W.lex.reviewedWords.get([...bare.toLowerCase()].join(".")+"."):null;return entry?.case_forms?.includes(raw)?[...bare.toLowerCase()].join(".")+".":raw.toLowerCase()}
function abbreviationKey(raw){const bare=raw.endsWith(".")?raw.slice(0,-1):raw;return W.lex.reviewedWords.get(bare)?.register==="Written abbreviation"?bare:raw}
function lyricKey(raw){
  const token=abbreviationKey(caseKey(raw));
  if(token==="'n'")return "'n";
  if(token.startsWith("'")&&W.info.get(token)?.conf==="dict")return token;
  if(token.endsWith("in'")&&["dict","derived"].includes(W.info.get(token)?.conf))return token;
  const word=token.replace(/^'+|'+$/g,"");
  return W.lex.aliases.get(word)||word;
}
function selectableReadings(word) {
  const ordinary=W.info.get(word)?.prons||[];
  const extra=W.lex.performance[word]?.choices||[];
  return extra.length ? ordinary.concat(extra.map(c=>c.phones.split(" "))) : ordinary;
}
function wordInfo(raw, choice){
  let w=lyricKey(heldReading(lookupText(raw), W));
  let [pl,guessed]=w?prons(w):[[],true];
  let selected, base;
  if(choice && (choice.norm===w || choice.norm===window.SoundSearch?.alternateSpelling(w))){
    const entry=W.info.get(choice.norm);
    const available=selectableReadings(choice.norm);
    const index=available.findIndex(p=>p.join(" ")===choice.phones);
    if(index>=0 && entry.conf!=="g2p"){
      base=w;
      w=choice.norm;
      pl=[available[index]];
      guessed=false;
      selected=index;
    }
  }
  const ph=pl[0]||[];
  let stress=ph.filter(p=>VOWELS.has(strip(p))).map(p=>/[12]$/.test(p)?"/":"u").join("");
  if(!ph.length)stress="u".repeat(Math.max(1,(w.match(/[aeiouy]+/g)||[]).length));
  // Preserve the estimated length without claiming stress or rhyme evidence.
  if(guessed || W.info.get(w).conf==="g2p"){
    stress="?".repeat(Math.max(1,stress.length));
    return {word:raw,norm:w,syllables:stress.length,stress,known:false,keys:[],fkeys:[]};
  }
  return{word:raw,norm:w,syllables:stress.length,stress,known:true,selected,base,keys:[...new Set(pl.map(p=>keys(p).perfect))].sort(),fkeys:[...new Set(pl.map(p=>keys(p).family))].sort()}}
const SECTION=/^\s*\[([^\[\]]{1,40})\]\s*$/,PLAN=/^[A-H]{2,8}$/;
function planMarks(lines,plan){const notes=[],marks=new Map(),stanzas=[];let cur=[];
  lines.forEach((l,i)=>{if(l.section)return;if(!l.words.length){if(cur.length)stanzas.push(cur);cur=[]}else cur.push(i)});
  if(cur.length)stanzas.push(cur);
  const excerpt=i=>lines[i].end.length<=80?lines[i].end:"…"+lines[i].end.slice(-79);
  for(const st of stanzas){
    const slots=new Map(),firstBySound=new Map();
    st.forEach((i,n)=>{
      const slot=plan[n%plan.length],letter=lines[i].letter;
      if(!slots.has(slot))slots.set(slot,[]);
      const group=slots.get(slot);
      group.push(i);
      const anchor=group[0];
      if(i===anchor)marks.set(i,"anchor");
      else if(letter===lines[anchor].letter)marks.set(i,"hit");
      else{
        marks.set(i,"miss");
        notes.push('Line '+(i+1)+' "'+excerpt(i)+'" should rhyme with line '+(anchor+1)+' "'+excerpt(anchor)+'".');
      }
      // Insertion order preserves the earliest conflicting line across slots.
      if(!firstBySound.has(letter))firstBySound.set(letter,new Map());
      const first=firstBySound.get(letter);
      for(const [other,j] of first){
        if(other===slot)continue;
        marks.set(i,"miss");
        notes.push('Line '+(i+1)+' "'+excerpt(i)+'" rhymes with line '+(j+1)+' "'+excerpt(j)+'", but '+plan+' wants a different sound.');
        break;
      }
      if(!first.has(slot))first.set(slot,i);
    });
    for(const [slot,idxs] of slots)if(plan.split("").filter(c=>c===slot).length>=2&&idxs.length===1&&marks.get(idxs[0])==="anchor"){
      marks.set(idxs[0],"need");notes.push('"'+excerpt(idxs[0])+'" still needs a rhyme.');
    }
  }
  return[notes,marks]}
function internalPairs(words){
  const picks=words.map((w,i)=>({w,i})).filter(({w})=>w.known&&w.stress.includes("/")&&w.norm.length>1&&!LX().stop.has(w.norm)&&W.info.get(w.norm).conf!=="g2p");
  const pairs=[],seen=new Set(),out=[];
  for(let a=0;a<picks.length;a++) for(let b=a+1;b<picks.length;b++){
    const {w:l,i}=picks[a],{w:r,i:j}=picks[b];if(j-i>14)break;if(l.norm===r.norm)continue;
    const tier=l.keys.some(k=>r.keys.includes(k))?"perfect":l.fkeys.some(k=>r.fkeys.includes(k))?"near":null;
    if(tier)pairs.push({left:l.norm,right:r.norm,tier,start:i,end:j});
  }
  pairs.sort((a,b)=>(a.tier!=="perfect")-(b.tier!=="perfect")||(a.end-a.start)-(b.end-b.start)||a.start-b.start||a.end-b.end);
  for(const p of pairs){const key=[p.left,p.right].sort().join(":");if(seen.has(key))continue;seen.add(key);out.push(p)}
  return out.concat(internalPhrasePairs(words));
}
function internalPhrasePairs(words){
  if(words.length<3)return [];
  // Use the same reading shown in the pad. An unknown word breaks the span.
  const readings=words.map(w=>w.known ? selectableReadings(w.norm)[w.selected??0] : []);
  const recent=new Map(), matches=new Map();
  for(let end=0;end<words.length;end++){
    const phones=[];
    let count=0,stressed=false;
    for(let start=end;start>=Math.max(0,end-2)&&count<3;start--){
      const reading=readings[start];
      if(!reading.length)break;
      for(let k=reading.length-1;k>=0;k--){
        const phone=reading[k],sound=strip(phone);
        phones.push(sound);
        if(!VOWELS.has(sound))continue;
        count++;
        stressed ||= /[12]$/.test(phone);
        if(count>=2&&stressed){
          const key=phones.slice().reverse().join(" "),label=words.slice(start,end+1).map(w=>w.norm).join(" ");
          const nearby=(recent.get(key)||[]).filter(span=>end-span.start<=14);
          for(const left of nearby){
            if(left.end>=start||left.label===label||(left.start===left.end&&start===end))continue;
            const pair=left.end+":"+end,old=matches.get(pair);
            if(!old||old.matched_syllables<count)
              matches.set(pair,{left:left.label,right:label,tier:"perfect",start:left.start,end,
                               left_end:left.end,right_start:start,matched_syllables:count});
          }
          nearby.push({start,end,label});
          recent.set(key,nearby);
        }
        if(count===3)break;
      }
    }
  }
  const ordered=[...matches.values()].sort((a,b)=>b.matched_syllables-a.matched_syllables||
    (a.end-a.start)-(b.end-b.start)||a.start-b.start||a.end-b.end);
  const seen=new Set();
  return ordered.filter(pair=>{
    const key=[pair.left,pair.right].sort().join(":");
    if(seen.has(key))return false;
    seen.add(key);
    return true;
  });
}
function rhymeCombinations(stanzas) {
  const output=[];
  for(const stanza of stanzas)for(const [tier,field] of [["perfect","pk"],["family","fk"]]){
    const byKey=new Map(),groups=[];
    for(const member of stanza)for(const key of [...member[field]].sort()){
      if(!byKey.has(key))byKey.set(key,[]);
      byKey.get(key).push(member);
    }
    for(const [sound,members] of byKey){
      if(new Set(members.map(m=>m.word)).size<2)continue;
      if(tier==="family"&&[...members[0].pk].some(k=>members.every(m=>m.pk.has(k))))continue;
      groups.push({tier,sound,lines:members.map(({line,word})=>({line,word}))});
    }
    groups.sort((a,b)=>a.lines[0].line-b.lines[0].line||cmp(a.sound,b.sound));
    output.push(...groups);
  }
  return output;
}
function analyzeText(text,plan,readings,combinations=false){if(text==null)throw new RangeError("missing text");if(readings!=null&&(typeof readings!=="object"||Array.isArray(readings)))throw new RangeError("invalid pronunciation choices");
  // Bound DOM work separately from text size, including blank lines.
  if(text.length>60000 || text.split("\n").length>2000)
    throw new RangeError("For analysis, use up to 60,000 characters and 2,000 lines. Your pad text is unchanged.");
  if(plan===""||plan==="free"||plan==null)plan=null;if(plan!=null){plan=String(plan).toUpperCase();if(!PLAN.test(plan))throw new RangeError("invalid plan")}
  const lines=[],parts=[],endingStanzas=[];let stanza=[],groups=[],endings=[];const letter=i=>{
    let label="";
    do {label=String.fromCharCode(65+i%26)+label;i=Math.floor(i/26)-1} while(i>=0);
    return label;
  };
  const familyOf=key=>key.split(" ").map(p=>VOWELS.has(p)?p:(FAM[p]||p)).join(" ");
  const formatScheme=labels=>labels.join(labels.some(l=>l.length>1)?"·":"");
  for(const raw of text.split("\n")){const sec=SECTION.exec(raw);
    if(sec){lines.push({text:raw,words:[],syllables:0,end:null,letter:null,match:null,section:sec[1].trim()});continue}
    const expanded=expandNumbers(raw), toks=expanded.match(TOKEN)||[];
    const performed=performedText(expanded);
    const spoken=performed===expanded?toks:performed.match(TOKEN);
    if(!toks.length){lines.push({text:raw,words:[],syllables:0,end:null,letter:null,match:null});if(stanza.length){parts.push(formatScheme(stanza));stanza=[];groups=[]}if(endings.length){endingStanzas.push(endings);endings=[]}continue}
    const candidateChoices=readings?.[lines.length], choices=candidateChoices&&typeof candidateChoices==="object"&&!Array.isArray(candidateChoices)?candidateChoices:undefined;
    const ws=spoken.map((word,i)=>{
      const item=wordInfo(word,choices?.[i]);
      item.word=toks[i];
      return item;
    }),end=ws[ws.length-1],pk=new Set(end.keys),fk=new Set(end.fkeys);let let_=null,match=null;
    if(combinations&&end.known){
      const all=W.info.get(end.norm).prons;
      const choices=end.selected==null?all:[selectableReadings(end.norm)[end.selected]];
      const anchored=choices.filter(p=>p?.some(phone=>/[12]$/.test(phone))).map(keys);
      if(anchored.length)endings.push({line:lines.length+1,word:end.norm,
        pk:new Set(anchored.map(k=>k.perfect)),fk:new Set(anchored.map(k=>k.family))});
    }
    const inter=(a,b)=>[...a].some(x=>b.has(x));
    for(const g of groups){if(end.norm===g.end&&((!g.chosen&&end.selected==null)||!pk.size||inter(pk,g.pk))){let_=g.l;match="repeat";break}if(inter(pk,g.pk)){let_=g.l;match="perfect";break}}
    if(let_===null)for(const g of groups){if(inter(fk,g.fk)){let_=g.l;match="near";break}}
    if(let_===null){let_=letter(groups.length);groups.push({l:let_,pk,fk,end:end.norm,chosen:end.selected!=null})}
    else if(match!=="repeat"||end.selected!=null){
      // Do not let two readings of one line bridge incompatible endings.
      const group=groups.find(g=>g.l===let_);
      group.chosen ||= end.selected!=null;
      const shared=match!=="near"
        ? new Set([...pk].filter(k=>group.pk.has(k)).map(familyOf))
        : new Set([...fk].filter(k=>group.fk.has(k)));
      group.pk=new Set([...group.pk,...pk].filter(k=>shared.has(familyOf(k))));
      group.fk=shared;
    }
    stanza.push(let_);
    lines.push({text:raw,words:ws.map(({keys,fkeys,...x})=>x),syllables:ws.reduce((a,x)=>a+x.syllables,0),stress:ws.map(x=>x.stress).join(" "),end:end.norm,letter:let_,match,internal:internalPairs(ws)})}
  if(stanza.length)parts.push(formatScheme(stanza));
  const lyric=text.split("\n").map(raw=>SECTION.test(raw)?"":raw).join("\n");
  const out={lines,scheme:parts.join(" "),...rhymeMetrics(lyric,readings ? lines : null),total_lines:lines.filter(l=>l.words.length).length,total_syllables:lines.reduce((a,l)=>a+l.syllables,0)};
  if(combinations){if(endings.length)endingStanzas.push(endings);out.rhyme_combinations=rhymeCombinations(endingStanzas)}
  if(plan){const[notes,marks]=planMarks(lines,plan);out.plan=plan;out.plan_notes=notes;marks.forEach((mark,i)=>{lines[i].plan=mark})}
  return out}
function analyze(q){if(!q.has("text"))return[400,{error:"missing 'text' parameter"}];try{return[200,analyzeText(q.get("text"),q.get("plan"),undefined,q.get("combinations")==="1")]}catch(e){if(e instanceof RangeError)return[400,{error:e.message}];throw e}}
function lineHelp(q){const prev=q.get("prev")||"";if(!prev.trim())return[400,{error:"missing 'prev' parameter"}];
  const theme=q.get("theme")||null,themeOnly=["1","true"].includes(q.get("theme_only")),limit=Math.min(parseInt(q.get("limit")||"40",10),500);
  const a=analyzeText(prev.trim()+"\n"+(q.get("line")||"").trim()),p=a.lines[0],l=a.lines[1];
  if(!p.words.length)return[400,{error:"previous line has no words"}];
  if(theme&&theme!=="related"&&!W.tsets[theme])return[400,{error:"unknown theme"}];
  const needed=p.syllables-l.syllables,known=p.words.at(-1).known,tiers=["perfect","near","slant"];
  const call=syl=>{const u=new URLSearchParams({word:p.end,min_freq:"2",limit:String(limit),sort:"score"});if(theme)u.set("theme",theme);if(themeOnly)u.set("theme_only","1");if(syl)u.set("syllables",String(syl));return rhymes(u,["1","true"].includes(q.get("names")),["1","true"].includes(q.get("classified_only")))};
  const verified=r=>Object.fromEntries(tiers.map(t=>[t,r[t].filter(x=>["dict","derived"].includes(x.conf)&&/[aeiouy]/.test(x.word))]));
  let fit=needed>=1&&known,sug=Object.fromEntries(tiers.map(t=>[t,[]]));
  if(known){let[st,r]=call(fit?needed:null);if(st!==200)return[st,r];sug=verified(r);
    if(fit&&!(sug.perfect.length||sug.near.length)){[st,r]=call(null);if(st!==200)return[st,r];sug=verified(r);fit=false}}
  return[200,{prev:p,line:l,target_syllables:p.syllables,needed:needed>=1?needed:null,fits_count:fit,end_word:p.end,theme,echo:echo(p),suggestions:sug}]}
function echo(pl,limit=12){const ws=pl?pl.words:[];if(ws.length<2)return null;const w=ws[ws.length-2].norm;if(LX().stop.has(w)||!ws[ws.length-2].known)return null;
  const best=new Map();for(const ph of W.info.get(w).prons.slice(0,1)){const k=keys(ph).asson,sg=segments(ph);if(k.startsWith("u:"))continue;
    const ks=[...new Set([k,k.split(" ").map(x=>x==="AA"?"AO":x).join(" "),k.split(" ").map(x=>x==="AO"?"AA":x).join(" ")])].sort();
    for(const kk of ks)for(const{sig,ids}of(W.assonsig.get(kk)||new Map()).values()){const sc=consSim(sg,sig);if(sc<0.5)continue;
      for(const i of ids){const c=W.words[i],inf=W.info.get(c);if(c===w||LX().stop.has(c)||inf.conf==="g2p"||inf.freq<3.5||!inf.pos.length||c.includes("'")||stemClash(w,c))continue;
        if(sc>(best.get(c)||0))best.set(c,sc)}}}
  const out=[...best].map(([c,sc])=>[-Math.round(sc*1000)/1000,-W.info.get(c).freq,c]).sort((a,b)=>a[0]-b[0]||a[1]-b[1]||cmp(a[2],b[2]));
  return out.length?{word:w,words:out.slice(0,limit).map(x=>x[2])}:null}
function themeSets(themes){
  const sets={};
  for(const key in themes)sets[key]=new Set(themes[key].words);
  return sets;
}
let moodData = {themes:{}, tsets:{}};
let moodRequest;
let moodFailed = false;
function ensureThemes(retry = false) {
  if (!moodRequest || (retry && moodFailed)) {
    moodFailed = false;
    moodRequest = dictionaryFile("themes.json").then(themes => {
      moodData = {themes, tsets:themeSets(themes)};
      if (W) Object.assign(W, moodData);
    }).catch(error => {
      moodFailed = true;
      window.deviceHealth?.log("Mood themes",error);
    }).finally(() => pendingFiles.delete("themes.json"));
  }
  return moodRequest;
}
function themesList(){return[200,{themes:Object.entries(moodData.themes).map(([id,t])=>({id,label:t.label,size:moodData.tsets[id].size}))}]}
// ---- shared phonetic helpers (port of engine.py: phrase_phones, vowel_match, tail_tier, coda_sim) ----
const REDUCED=new Set(["AH","IH","UH"]),eqA=(a,b)=>a.length===b.length&&a.every((x,i)=>x===b[i]);
const nv=p=>{const s=strip(p);return REDUCED.has(s)&&p.endsWith("0")?"@":s==="AO"?"AA":s};
const LX=()=>W.lex;
function phrasePhones(toks,guess,key){const out=[];for(let k=0;k<toks.length;k++){const t=key?key(toks[k]):toks[k].toLowerCase().replace(/^'+|'+$/g,"");if(!t)continue;
  let ph=W.info.has(t)?W.info.get(t).prons[0]:guess?guess(t):null;if(!ph||!ph.length)return null;
  if(LX().func.has(t)&&!(k===toks.length-1&&LX().particles.has(t)))ph=ph.map(p=>/[12]$/.test(p)?p.slice(0,-1)+"0":p);out.push(...ph)}return out}
function vowelMatch(a,b){const va=a.filter(isV).map(nv),vb=b.filter(isV).map(nv);let n=0;while(n<va.length&&n<vb.length&&va[va.length-1-n]===vb[vb.length-1-n])n++;return n}
function tailTier(qph,cph){const qt=tail(qph),ct=tail(cph);if(!qt.length||!ct.length||!isV(qt[0])||strip(qt[0])!==strip(ct[0]))return null;
  const qv=qt.filter(isV),cv=ct.filter(isV);if(qv.length!==cv.length)return"assonant";
  const qn=qt.map(nv),cn=ct.map(nv);if(eqA(qn,cn))return"perfect";
  const fam=xs=>xs.map(x=>VOWELS.has(x)||x==="@"?x:(FAM[x]||x));if(eqA(fam(qn),fam(cn)))return"near";
  if(!eqA(qv.map(nv),cv.map(nv)))return"assonant";return consSim(segments(qt),segments(ct))>=SLANT_MIN?"slant":"assonant"}
function codaSim(a,b){if(!a.length&&!b.length)return 1;if(!a.length||!b.length)return 0.3;const[sh,lg]=a.length<=b.length?[a,b]:[b,a];const pool=[...lg];let tot=0;
  for(const x of sh){let best=0,bi=-1;pool.forEach((y,k)=>{const s=x===y?1:FAM[x]===FAM[y]?0.6:MANNER[x]===MANNER[y]?0.4:0;if(s>best){best=s;bi=k}});if(bi>=0)pool.splice(bi,1);tot+=best}
  return tot/lg.length}
function coda(ph){const t=tail(ph).map(strip);return t.length>0&&VOWELS.has(t[0])&&!t.slice(1).some(x=>VOWELS.has(x))?t.slice(1):null}
const tailVowels=ph=>tail(ph).filter(isV).length;
function svowelsPh(pl){const out=[];for(const p of pl){const v=tail(p).map(strip).filter(x=>VOWELS.has(x));if(v.length&&!out.includes(v[0]))out.push(v[0])}return out}
// ---- related rhymes (port of Engine.related; association data lazy-loaded per vowel group) ----
const pyRound=x=>{const f=Math.floor(x),d=x-f;return d>0.5?f+1:d<0.5?f:(f%2===0?f:f+1)};const DETS=new Set(["the","a","an","my","your","his","her","our","their","this","every","each"]);
const WEAK_END=new Set("go show slow low woe so though tho".split(" ")),PREP=new Set("in on through from by at to of with for over under into across around upon within without along".split(" "));
const BAD_END=[/\b(?:through|in|on|over|under|about|as)\s+the\s+(?:woe|tow|slow|show|grow|flow)\b/,/\ball\s+about\s+the\s+[a-z]+\b/,/\blet\s+it\s+(?!go\b)[a-z]+\b/,/\bto\s+bestow\b/,/\b(?:forest|street|streets|footstep|footsteps)\s+(?:flow|tow|woe|grow)\b/,/\bthe\s+(?:tow|woe)\b/];
// Same rule as engine.bad_ending. Zipf < 3.8 after an adjective is a rare landing; glow (3.91) stays.
const RARE_END=3.8;
function isAdjWord(w){const inf=W.info.get(w);return !!(inf&&inf.pos.includes("adj"))}
function endingSlot(toks){if(toks.length<2)return null;if(DETS.has(toks[toks.length-2]))return"det";if(!isAdjWord(toks[toks.length-2]))return null;
  let i=toks.length-2;while(i>=0&&isAdjWord(toks[i])&&!DETS.has(toks[i]))i--;if(i>=0&&DETS.has(toks[i]))return"det-adj";return"adj"}
const ADLIB=new Set(["oh","ooh","yeah","yea","uh","huh"]),DANGLING=new Set(["and","but","or","the","a","an","to","of"]);
function meaninglessPadding(text,source=""){
  const tokenize=value=>String(value||"").toLowerCase().match(/[a-z]+(?:'[a-z]+)?/g)||[];
  const tokens=tokenize(text),original=tokenize(source),filler=LX().filler;
  if(!tokens.length)return false;
  const fillerOnly=items=>items.length>0&&items.every(t=>filler.has(t));
  const paddedTail=items=>items.length>=2&&((items.at(-1)===items.at(-2)&&filler.has(items.at(-1)))||items.slice(-2).every(t=>ADLIB.has(t)));
  if(fillerOnly(tokens)&&!fillerOnly(original))return true;
  if(DANGLING.has(tokens.at(-1))&&original.at(-1)!==tokens.at(-1))return true;
  return paddedTail(tokens)&&!(fillerOnly(original)||paddedTail(original))
}
function badEnding(text,allow){const toks=(String(text||"").toLowerCase().match(/[a-z]+(?:'[a-z]+)?/g)||[]);if(BAD_END.some(r=>r.test(toks.join(" "))))return true;
  const slot=endingSlot(toks);if(!slot)return false;const end=toks[toks.length-1];
  if(WEAK_END.has(end)&&(slot==="adj"||slot==="det-adj"))return true;
  const inf=W.info.get(end);if(!inf||!inf.pos.length)return false;const noun=inf.pos.includes("n"),rare=inf.freq<RARE_END;
  if(!noun&&(slot==="det"||(rare&&(slot==="adj"||slot==="det-adj"))))return true;
  if(noun&&rare&&(slot==="adj"||slot==="det-adj")&&!(allow&&allow.has(end)))return true;return false}
const TIER_Q={perfect:1,near:0.85,slant:0.7},ASSONANT_Q=0.5,SRC_W={ai:1,wikt:0.9,cn:0.5,combo:0.8};
let AV=null,AVp=null;const AQ={},AG={},AP={};
const stemClash=(w,c)=>(w.length>=4&&c.startsWith(w.slice(0,4)))||w.startsWith(c)||(c.length>=4&&w.startsWith(c.slice(0,4)));
const failedAssets=new Set();
// Keep the deadline active until the body has been read. A shared
// association request belongs to every waiting search, not just the first.
async function optionalData(path,format,label,batchBytes=0){
  const controller=new AbortController();
  // Give slow transfers more time after the first failure, while keeping
  // the initial wait bounded for writers without a working connection.
  const retry=failedAssets.has(path);
  const timer=setTimeout(()=>controller.abort(),transferTimeout(retry?30000:5000,Math.max(batchBytes,(manifest.bytes[path]||0)*3)+(window.SW_REG?.installing?coreBytes:0)));
  try{
    const integrity=manifest.integrity[path];
    if(!integrity)throw Error("No verified asset digest for "+path);
    const response=await realFetch(new URL(path,document.baseURI),{
      signal:controller.signal, integrity,
      cache:retry?"reload":"default"
    });
    if(!response.ok)throw Error("HTTP "+response.status);
    const data=await response[format]();
    failedAssets.delete(path);
    return data;
  }catch(error){
    failedAssets.add(path);
    window.deviceHealth?.log(label,error);
    throw Error(label+" unavailable",{cause:error});
  }finally{
    clearTimeout(timer);
  }
}
const getBin=(f,budget)=>optionalData("data/assoc/"+f,"arrayBuffer","Association data",budget);
const getJson=(f,budget)=>optionalData("data/assoc/"+f,"json","Association data",budget);
const norm8=v=>{let s=0;for(let i=0;i<v.length;i++)s+=v[i]*v[i];return Math.sqrt(s)};
function load(cache,key,fn){if(!cache[key])cache[key]=fn().then(x=>cache[key]=x,e=>{delete cache[key];throw e});return cache[key]}
async function assocEnsure(w){
  if(!AV){AVp=AVp||getJson('vocab.json').then(v=>{v.index=new Map(v.words.map((x,i)=>[x,i]));v.lyricSet=new Set((v.lyric||[]).map(i=>v.words[i]));AV=v},e=>{AVp=null;throw e});await AVp}
  const i=AV.index.get(w);if(i===undefined)return false;const sh=Math.floor(i/AV.q_per_shard),jobs=[];
  const queryFile=`q-${String(sh).padStart(2,'0')}.bin`,anchors=svowelsPh(prons(w)[0]),files=[queryFile];
  for(const v of anchors){
    if(AV.groups[v])files.push(`g-${v}.bin`);
    if(AV.phrase_groups[v])files.push(`p-${v}.json`,`p-${v}.bin`);
  }
  // Even a tiny response may wait behind the other files in its batch.
  const batchBytes=files.reduce((total,f)=>total+(manifest.bytes["data/assoc/"+f]||0),0);
  jobs.push(load(AQ,sh,()=>getBin(queryFile,batchBytes).then(b=>new DataView(b))));
  for(const v of anchors){
    if(AV.groups[v])jobs.push(load(AG,v,()=>getBin(`g-${v}.bin`,batchBytes).then(b=>packedAssociationGroup(b,AV.groups[v]))));
    if(AV.phrase_groups[v])jobs.push(load(AP,v,()=>Promise.all([getJson(`p-${v}.json`,batchBytes),getBin(`p-${v}.bin`,batchBytes)]).then(([meta,b])=>packedAssociationPhrases(meta,b))))}
  await Promise.all(jobs);return true}
function aquery(w){if(!AV)return null;const i=AV.index.get(w);if(i===undefined)return null;const sh=Math.floor(i/AV.q_per_shard),dv=AQ[sh];
  if(!(dv instanceof DataView))return null;const o=(i%AV.q_per_shard)*(AV.dim+2*AV.k_gen),vec=new Int8Array(dv.buffer,o,AV.dim),gen=[];
  for(let k=0;k<AV.k_gen;k++){const g=dv.getUint16(o+AV.dim+2*k,true);if(g!==65535)gen.push(AV.words[g])}return[vec,norm8(vec),gen]}
// Keep verified association shards in their compact binary form. Views
// and row arrays are short-lived, while exact Float64 norms avoid rounding.
function packedAssociationGroup(buffer,count){
  const ids=new DataView(buffer),norms=new Float64Array(count);
  for(let k=0;k<count;k++)norms[k]=norm8(new Int8Array(buffer,2*count+k*AV.dim,AV.dim));
  return {buffer,count,ids,norms};
}
function packedAssociationPhrases(meta,buffer){
  const norms=new Float64Array(meta.length);
  for(let k=0;k<meta.length;k++)norms[k]=norm8(new Int8Array(buffer,k*AV.dim,AV.dim));
  return {meta,buffer,norms};
}
function groupVector(group,k){return new Int8Array(group.buffer,2*group.count+k*AV.dim,AV.dim)}
function* agroup(v){
  const g=AG[v];if(!g?.norms)return;
  for(let k=0;k<g.count;k++)yield [AV.words[g.ids.getUint16(2*k,true)],groupVector(g,k),g.norms[k]];
}
function* aphr(v){
  const g=AP[v];if(!g?.norms)return;
  for(let k=0;k<g.meta.length;k++){
    const [t,ph,src]=g.meta[k];
    yield [t,ph.split(" "),src,new Int8Array(g.buffer,k*AV.dim,AV.dim),g.norms[k]];
  }
}
const AGM={};
function alookup(v,w){
  const g=AG[v];if(!g?.norms)return null;
  if(!AGM[v]){
    const rows=new Map();
    for(let k=0;k<g.count;k++)rows.set(AV.words[g.ids.getUint16(2*k,true)],k);
    AGM[v]=rows;
  }
  const k=AGM[v].get(w);
  return k===undefined?null:[groupVector(g,k),g.norms[k]];
}
function cos(a,na,b,nb){if(!na||!nb)return 0;let s=0;for(let i=0;i<a.length;i++)s+=a[i]*b[i];return s/(na*nb)}
const r4=x=>Math.round(x*1e4)/1e4,r3=x=>Math.round(x*1e3)/1e3;
function associationPhraseReading(text,phones){
  if(W.lex.withheldExpressions.has(text))return false;
  const known=t=>["dict","derived"].includes(W.info.get(t)?.conf);
  const tokens=[];
  for(const written of text.split(/\s+/)){
    const token=W.lex.aliases.get(written)||written;
    if(known(token))tokens.push(token);
    else if(token.includes("-")&&token.split("-").every(known))tokens.push(...token.split("-"));
    else return false;
  }
  if(tokens.length<2&&!/[ -]/.test(text))return false;
  const plain=phones.map(strip);let offsets=new Set([0]);
  for(const token of tokens){
    const next=new Set();
    for(const offset of offsets)for(const reading of W.info.get(token).prons)
      if(reading.every((p,i)=>strip(p)===plain[offset+i]))next.add(offset+reading.length);
    offsets=next;if(!offsets.size)return false;
  }
  return offsets.has(plain.length);
}
function relatedCore(w,limit,minFreq,nPhr){const q=aquery(w),res={word:w,in_vocab:!!q,associations:[],related:[],phrases:[],related_total:0,phrase_total:0,groups:{perfect:0,multi:0,slant:0}};
  if(!q)return res;const[qv,qn,gen]=q,P=LX().params,cd=candidates(w),tierOf=new Map();
  res.associations=[...new Set(gen)].filter(c=>c!==w&&!stemClash(w,c)&&!LX().relStop.has(c)&&W.info.has(c)&&(minFreq==null||W.info.get(c).freq>=minFreq));
  if(!["dict","derived"].includes(W.info.get(w)?.conf))return res;
  for(const t of["slant","near","perfect"])for(const[c,m]of cd[t])tierOf.set(c,[t,m]);
  const qph=cd.prons.length?cd.prons[0]:[],qtail=qph.length?tailVowels(qph):1,qcoda=qph.length?coda(qph):null,items=[],seen=new Set([w]);
  const queryAnchors=new Set(svowelsPh(cd.prons));
  for(const v of svowelsPh(cd.prons))for(const[c,vec,n]of agroup(v)){
    if(seen.has(c)||stemClash(w,c)||LX().relStop.has(c)||!W.info.has(c))continue;seen.add(c);const inf=W.info.get(c);
    if(!["dict","derived"].includes(inf.conf))continue;
    if(!inf.pos.length&&!AV.lyricSet.has(c))continue;if(minFreq!=null&&inf.freq<minFreq)continue;
    const a=cos(qv,qn,vec,n),[t,m]=tierOf.get(c)||["assonant",0];
    // A stale association vowel bucket cannot prove current assonance.
    if(t==="assonant"&&!svowelsPh(inf.prons).some(v=>queryAnchors.has(v)))continue;
    if(a<((t==="perfect"||t==="near")?P.A_MIN_RHYME:P.A_MIN))continue;
    const vm=qph.length?Math.max(...inf.prons.slice(0,2).map(p=>vowelMatch(qph,p))):0,ml=Math.max(m,vm);
    let qual=TIER_Q[t]||ASSONANT_Q;
    if(t==="assonant"){if(qtail>=2&&vm>=qtail)qual=0.65;const ct=Math.min(...inf.prons.slice(0,2).map(tailVowels));for(let k=0;k<Math.max(0,ct-qtail);k++)qual*=0.7;
      if(qcoda!==null){const cc=inf.prons.slice(0,2).map(coda).filter(x=>x!==null);if(cc.length)qual*=0.2+0.8*Math.max(...cc.map(x=>codaSim(qcoda,x)))}}
    if(ml>=2)qual*=1+0.15*(ml-1);
    if(AV.lyricSet.has(c))qual*=P.LYRIC_BOOST;else if(inf.freq<3.5)qual*=0.8;
    const sc=a*qual;if(sc<0.07)continue;
    const g=(qtail>=2&&ml>=2)||(qtail===1&&(t==="perfect"||t==="near")&&inf.syl>=2)?"multi":(t==="perfect"||t==="near")?"perfect":"slant";
    items.push({word:c,assoc:r3(a),tier:t,group:g,matched:ml,score:r4(sc),_s:sc,syllables:inf.syl,freq:inf.freq,pos:inf.pos,conf:inf.conf})}
  items.sort((a,b)=>b._s-a._s||cmp(a.word,b.word));
  let out=[];const pseen=new Set();
  for(const v of svowelsPh(cd.prons))for(const[text,ph,src,vec,n]of aphr(v)){if(pseen.has(text)||src==="cn"||!associationPhraseReading(text,ph)||(src==="ai"&&meaninglessPadding(text,w)))continue;const toks=text.split(" ");const last=toks[toks.length-1];
    const parts=text.replace(/-/g," ").split(/\s+/).filter(Boolean);if(parts.some(x=>x===w||stemClash(w,x)))continue;
    if(parts.some(x=>x.length===1&&x!=="a"&&x!=="i"))continue;const t=qph.length?tailTier(qph,ph):null;if(t===null)continue;
    const vm=vowelMatch(qph,ph);if(t==="assonant"&&vm<2)continue;const a=cos(qv,qn,vec,n);if(a<P.P_MIN)continue;
    let sc=a*(TIER_Q[t]||ASSONANT_Q)*(SRC_W[src]||0.7)*(1+0.15*Math.max(0,vm-qtail));if(src==="wikt"&&parts.length===2)sc*=0.6;pseen.add(text);
    out.push({text,end:last,tier:t,source:src,score:r4(sc),_s:sc})}
  out.sort((a,b)=>b._s-a._s||cmp(a.text,b.text));const perEnd=new Map();
  out=out.filter(x=>{const k=perEnd.get(x.end)||0;if(k<4){perEnd.set(x.end,k+1);return true}return false});
  for(const x of[...items,...out])delete x._s;
  res.related_total=items.length;res.related=items.slice(0,limit);res.phrase_total=out.length;res.phrases=out.slice(0,nPhr);
  for(const x of items)res.groups[x.group]++;return res}
function relatedSet(w){const r=relatedCore(w,1e9,null,0);return new Set([...r.related.map(x=>x.word),...r.associations])}
function related(q){const raw=(q.get("word")||"").trim();if(!raw)return[400,{error:"missing 'word' parameter"}];const w=abbreviationKey(caseKey(lookupText(raw)));
  if(!WORD_RE.test(w))return[400,{error:"invalid word"}];const mf=q.get("min_freq");
  return[200,relatedCore(w,Math.min(parseInt(q.get("limit")||"300",10),1000),mf?Number(mf):null,Math.min(parseInt(q.get("phrases")||"80",10),300))]}
// ---- verify AI brainstorm items (port of Engine.verify) ----
function verify(word,items){const w=abbreviationKey(caseKey(lookupText(String(word||"")).trim()));if(!WORD_RE.test(w))throw new RangeError("invalid word");
  if(!Array.isArray(items)||items.length>200||!items.every(x=>typeof x==="string"&&x.length>0&&x.length<=60))throw new RangeError("invalid items");
  const reading=wordInfo(w);if(!reading.known)return{word:w,items:[]};
  const cd=candidates(reading.norm),qph=cd.prons.length?cd.prons[0]:[],tierOf=new Map();for(const t of["slant","near","perfect"])for(const[c]of cd[t])tierOf.set(c,t);
  const qtail=qph.length?tailVowels(qph):1,out=[],seen=new Set(),pre=new Map(),ends=new Map();
  for(const raw of items){
    const written=lookupText(raw),units=written.match(TOKEN)||[];
    const special=units.some(t=>W.lex.reviewedWords.get(caseKey(t))?.case_forms?.includes(t));
    let text,toks;
    if(special){const keys=units.map(caseKey);toks=keys.join(" ").replace(/-/g," ").split(" ").filter(Boolean);
      text=keys.map(t=>W.lex.reviewedWords.get(t)?.display||t).join(" ")}
    else{text=written.toLowerCase().replace(/[^a-z' \-]/g," ").replace(/\s+/g," ").trim();toks=text.replace(/-/g," ").split(" ").filter(Boolean)}
    if(!toks.length||seen.has(text)||[w,reading.norm].includes(toks[toks.length-1])||badEnding(text,new Set([w]))||meaninglessPadding(text,w))continue;seen.add(text);let t;
    const lw=toks[toks.length-1],last=W.info.get(lw);
    if(!last||!last.pos.length||(last.freq<2.8&&!W.lex.reviewedWords.get(lw)?.display)||lw.length<2||(toks.length===1&&LX().relStop.has(lw))||LX().filler.has(lw))continue;
    if(toks.some(x=>!W.info.has(x)||W.info.get(x).conf==="g2p"||(W.info.get(x).freq<2.5&&!W.lex.reviewedWords.get(x)?.display)))continue;
    if(toks.length>1&&toks.slice(0,-1).every(x=>LX().func.has(x)||PREP.has(x)||DETS.has(x)||LX().relStop.has(x))){
      if(!last.pos.includes("n")||WEAK_END.has(lw)||last.freq<3.6)continue}
    if(toks.length>1){const k2=toks.slice(0,2).join(" ");pre.set(k2,(pre.get(k2)||0)+1);ends.set(lw,(ends.get(lw)||0)+1);if(pre.get(k2)>2||ends.get(lw)>2)continue}
    if(toks.length===1&&tierOf.has(toks[0]))t=tierOf.get(toks[0]);else{const ph=phrasePhones(toks,null);t=ph&&qph.length?tailTier(qph,ph):null}
    if(t===null)continue;const ph=phrasePhones(toks,null)||[],vm=qph.length?vowelMatch(qph,ph):0;
    if(t==="assonant"&&vm<2&&toks.length>1)continue;const syl=ph.filter(isV).length;
    const g=toks.length>1?"phrase":(qtail>=2&&vm>=2)||(qtail===1&&(t==="perfect"||t==="near")&&syl>=2)?"multi":(t==="perfect"||t==="near")?"perfect":"slant";
    out.push({text,tier:t,group:g,matched:vm,syllables:syl})}
  return{word:w,items:out}}
// ---- AI line post-check (port of Engine.rank_lines v2) ----
const RANK_ORDER={perfect:0,near:1,slant:2,assonant:3,none:4,repeat:5},TIER_BASE={perfect:55,near:47,slant:38,assonant:26,none:0,repeat:4};
function stressedVowels(w){if(!wordInfo(w).known)return new Set();const[pl]=prons(w),out=new Set();for(const p of pl){const v=tail(p).map(strip).filter(x=>VOWELS.has(x));if(v.length)out.add(v[0])}return out}
const linePhones=toks=>{const suffix=[];for(const token of toks.slice(-4).reverse()){if(!wordInfo(token).known)break;suffix.unshift(token)}return phrasePhones(suffix,null,lyricKey)||[]};
function internal(toks){const ks=new Map();for(let t of toks){t=t.toLowerCase().replace(/^'+|'+$/g,"");if(LX().stop.has(t)||t.length<2)continue;
  for(const k of wordInfo(t).keys.slice(0,1)){const kk=k.split("AO").join("AA");if(!ks.has(kk))ks.set(kk,new Set());ks.get(kk).add(t)}}
  let n=0;for(const v of ks.values())if(v.size>1)n+=v.size-1;return n}
function rankLines(line,lines,keep=8,sense=null){if(typeof line!=="string"||!line.trim())throw new RangeError("missing line");
  if(sense!=null&&!(Array.isArray(sense)&&Array.isArray(lines)&&sense.length===lines.length&&sense.every(x=>typeof x==="number"&&x>=0&&x<=10)))throw new RangeError("invalid sense");
  if(!Array.isArray(lines)||lines.length>40||!lines.every(x=>typeof x==="string"&&x.length<=200))throw new RangeError("invalid lines");
  if(line.length>200)throw new RangeError("line too long");
  const src=analyzeText(line.trim()).lines[0];if(!src.words.length)throw new RangeError("line has no words");
  const end=src.end,ew=wordInfo(end),tiers=new Map();
  if(ew.known&&WORD_RE.test(end)){const cd=candidates(end);for(const t of["slant","near","perfect"])for(const[c]of cd[t])tiers.set(c,t)}
  const sv=stressedVowels(end),stoks=lookupTokens(line),sph=linePhones(stoks),ep=ew.known?prons(end)[0]:[],tailV=ep.length?tailVowels(ep[0]):1;
  const qa=ew.known&&WORD_RE.test(end)?aquery(end):null,evs=qa?svowelsPh(ep):[],allow=new Set((line.toLowerCase().match(/[a-z]+(?:'[a-z]+)?/g)||[]));
  const out=lines.map((text,i)=>{const a=text.trim()?analyzeText(text.trim()).lines[0]:{words:[]};
    if(!a.words.length)return{text,end:null,tier:"none",syllables:0,syllable_diff:src.syllables,multi:0,internal:0,filler:false,cliche:false,forced:false,assoc:null,sense:null,score:0,_i:i};
    const e=a.end;let t;if(e===end)t="repeat";else if(!ew.known||!wordInfo(e).known)t="none";else if(tiers.has(e))t=tiers.get(e);else if(wordInfo(e).keys.some(k=>ew.keys.includes(k)))t="perfect";
    else if([...stressedVowels(e)].some(v=>sv.has(v)))t="assonant";else t="none";
    const toks=lookupTokens(text),filler=LX().filler.has(e)&&!LX().filler.has(end);
    const vm=["perfect","near","slant","assonant"].includes(t)?vowelMatch(sph,linePhones(toks)):0;
    const parrot=toks.length>=2&&stoks.length>=2&&toks[toks.length-2].toLowerCase()===stoks[stoks.length-2].toLowerCase()&&t!=="repeat",multi=parrot?0:Math.max(0,vm-tailV);
    const inl=internal([...toks.slice(0,-1),e]);
    const prev=toks.length>=2?toks[toks.length-2].toLowerCase().replace(/^'+|'+$/g,""):"";
    let forced=t!=="none"&&t!=="repeat"&&WEAK_END.has(e)&&!!prev&&W.info.has(prev)&&W.info.get(prev).pos.includes("adj");
    const sd=Math.abs(a.syllables-src.syllables),low=" "+toks.map(x=>x.toLowerCase()).join(" ")+" ";
    const cliche=LX().cliches.some(c=>low.includes(" "+c+" "));
    let sc=TIER_BASE[t]*(filler?0.35:1);if(t!=="none"&&t!=="repeat"&&!filler)sc+=Math.min(20,10*multi);
    sc+=Math.min(12,4*inl);sc+=sd===0?13:sd===1?10:sd===2?4:-8*(sd-2);if(cliche)sc-=15;if(parrot)sc-=10;if(toks.length>=2&&DETS.has(toks[toks.length-2].toLowerCase())&&W.info.has(e)&&W.info.get(e).pos.length&&!W.info.get(e).pos.includes("n"))sc-=20;if(!filler&&LX().stop.has(e)&&!LX().particles.has(e)&&!LX().stop.has(end))sc-=15;if(forced)sc-=60;if(toks.length<3)sc-=10;
    const ef=W.info.has(e)?W.info.get(e).freq:0;if(t!=="none"&&t!=="repeat")sc-=ef<3?12:ef<3.5?6:0;
    let coh=null;if(qa&&["perfect","near","slant","assonant"].includes(t)){for(const v of evs){const hit=alookup(v,e);if(hit){coh=cos(qa[0],qa[1],hit[0],hit[1]);break}}
      if(coh!==null)sc+=coh>=0.3?6:coh>=0.18?3:coh<0.06?-6:0}
    sc+=Math.max(0,6-Math.floor(i/4));let sn=null;if(sense!=null&&t!=="none"&&t!=="repeat"){sn=pyRound(sense[i]);if(sn<=3)sc-=24;else if(sn<=5)sc-=10}
    if(badEnding(text,allow)||meaninglessPadding(text,line)){forced=true;sc=0}
    return{text:text.trim(),end:e,tier:t,syllables:a.syllables,syllable_diff:sd,multi,internal:inl,filler,cliche,forced,assoc:coh===null?null:r3(coh),sense:sn,score:Math.max(0,Math.min(100,pyRound(sc))),_i:i}});
  out.sort((a,b)=>b.score-a.score||a._i-b._i);const ends=new Map(),bags=[];
  for(const x of out){if(x.end===null)continue;const bag=new Set(lookupTokens(x.text).map(t=>t.toLowerCase()).filter(t=>!LX().stop.has(t)));let pen=0;
    if(ends.get(x.end))pen+=15*ends.get(x.end);
    if(bags.some(b=>{if(!bag.size)return false;let i=0;for(const t of bag)if(b.has(t))i++;const u=new Set([...bag,...b]).size;return i/u>=0.6}))pen+=25;
    x.score=Math.max(0,x.score-pen);ends.set(x.end,(ends.get(x.end)||0)+1);bags.push(bag)}
  out.sort((a,b)=>b.score-a.score||RANK_ORDER[a.tier]-RANK_ORDER[b.tier]||a.syllable_diff-b.syllable_diff||a._i-b._i);
  out.forEach((x,k)=>{x.keep=k<keep&&x.score>=40&&x.tier!=="none"&&!x.forced;delete x._i});
  return{line:line.trim(),end,syllables:src.syllables,lines:out}}
// ---- vowel match density, length distribution, and unique verified syllable coverage ----
function rhymeMetrics(text,lines){
  const seq=[],ends=[];
  let unverified=0,noVowel=0;
  const words=lines ? lines.flatMap(line=>line.words) : lookupTokens(text||"");
  for(const raw of words){
    const w=lines ? raw.norm : lyricKey(raw);
    const entry=W.info.get(w);
    if(!entry||entry.conf==="g2p"){seq.push(null);ends.push([seq.length-1,w]);unverified++;continue}
    const pl=entry.prons;
    const chosen=pl[raw.selected??0]||selectableReadings(w)[raw.selected??0];
    const vs=chosen?.length?chosen.filter(isV).map(p=>strip(p).replace("AO","AA")):[];
    if(!vs.length){noVowel++;continue}
    seq.push(...vs);ends.push([seq.length-1,w]);
  }
  // All spans ending at an endpoint are nested; retain only the longest
  // covering span for each endpoint before taking their union.
  const endpointCover=new Uint32Array(ends.length),distribution=new Map();
  let tot=0;
  for(let k=1;k<ends.length;k++){
    const[pi,wi]=ends[k];let best=0;
    for(let j=Math.max(0,k-15);j<k;j++){
      const[pj,wj]=ends[j];if(wj===wi)continue;let n=0;
      while(pj-n>=0&&pi-n>pj&&seq[pi-n]!==null&&seq[pi-n]===seq[pj-n])n++;
      if(n>endpointCover[j])endpointCover[j]=n;
      if(n>best)best=n;
    }
    if(best>endpointCover[k])endpointCover[k]=best;
    tot+=best;distribution.set(best,(distribution.get(best)||0)+1);
  }
  const covered=new Int32Array(seq.length+1);
  for(let k=0;k<ends.length;k++){const length=endpointCover[k];if(length){const end=ends[k][0];covered[end-length+1]++;covered[end+1]--}}
  let active=0,matched=0,verified=0;
  for(let i=0;i<seq.length;i++){active+=covered[i];if(seq[i]!==null){verified++;if(active>0)matched++}}
  return {rhyme_density:ends.length>1?Math.round(tot/(ends.length-1)*1000)/1000:0,
    rhyme_length_distribution:[...distribution].sort((a,b)=>a[0]-b[0]),
    rhyme_coverage:{matched_syllables:matched,verified_syllables:verified,unverified_words:unverified,no_vowel_words:noVowel}};
}
const realFetch=window.fetch.bind(window);
window.fetch=async(input,init)=>{const url=new URL(typeof input==="string"?input:input.url,location.href);
  const p=url.pathname.replace(/.*\/api\//,"/api/");if(url.origin!==location.origin||!url.pathname.includes("/api/"))return realFetch(input,init);
  if(p==="/api/themes")await ensureThemes(url.searchParams.get("retry")==="1");
  else await ready;
  const theme=url.searchParams.get("theme");
  let relatedUnavailable=false;
  if((p==="/api/rhymes"||p==="/api/line")&&theme&&theme!=="related"){
    await ensureThemes();
    if(moodFailed)return new Response(JSON.stringify({error:"Mood themes unavailable. Reconnect and retry."}),{status:503,headers:{"Content-Type":"application/json"}});
  }
  if(p==="/api/related"||((p==="/api/rhymes"||p==="/api/line")&&url.searchParams.get("theme")==="related")){
    const tk=p==="/api/line"?lookupTokens(url.searchParams.get("prev")||""):[];
    const ww=p==="/api/line"?(tk.length?tk[tk.length-1].toLowerCase().replace(/^'+|'+$/g,""):""):lookupText(url.searchParams.get("word")||"").trim().toLowerCase();
    try{if(WORD_RE.test(ww))await assocEnsure(ww)}catch(e){
      if(p==="/api/related"||["1","true"].includes(url.searchParams.get("theme_only")))
        return new Response(JSON.stringify({error:"Related data unavailable. Reconnect and retry."}),{status:503,headers:{"Content-Type":"application/json"}});
      relatedUnavailable=true;
      url.searchParams.delete("theme");url.searchParams.delete("theme_only")}}  // optional ranking only; never relax a required filter
  if(init&&init.signal&&init.signal.aborted)throw new DOMException("aborted","AbortError");
  let r;try{
    if(init&&init.method==="POST"){let b;try{b=JSON.parse(init.body||"{}")}catch(e){b=null}
      if(p==="/api/rank_lines"&&b&&typeof b.line==="string"){const tk=lookupTokens(b.line);const ew=tk.length?tk[tk.length-1].toLowerCase().replace(/^'+|'+$/g,""):"";
        if(WORD_RE.test(ew))try{await assocEnsure(ew)}catch(e){}}
      if(p.startsWith("/api/ai/"))return realFetch(input,init);
      const guard=f=>{try{return[200,f()]}catch(e){if(e instanceof RangeError)return[400,{error:e.message}];throw e}};
      if(p==="/api/verify")r=b&&typeof b==="object"?guard(()=>verify(b.word,b.items)):[400,{error:"body must be an object"}];else
      if(p==="/api/rank_lines")r=b&&typeof b==="object"?(()=>{try{return[200,rankLines(b.line,b.lines,8,b.sense==null?null:b.sense)]}catch(e){if(e instanceof RangeError)return[400,{error:e.message}];throw e}})():[400,{error:"body must be an object"}];
      else if(p!=="/api/analyze")r=[404,{error:"not found"}];
      else r=b&&typeof b.text==="string"?(()=>{try{return[200,analyzeText(b.text,typeof b.plan==="string"?b.plan:null,b.readings,b.combinations===true)]}catch(e){if(e instanceof RangeError)return[400,{error:e.message}];return[400,{error:e.message}]}})():[400,{error:"missing 'text'"}]}
    else r=p==="/api/related"?related(url.searchParams):p==="/api/themes"?themesList():p==="/api/analyze"?analyze(url.searchParams):p==="/api/line"?lineHelp(url.searchParams):p==="/api/rhymes"?rhymes(url.searchParams):p==="/api/suggest"?suggest(url.searchParams):p==="/api/health"?[200,{ok:true,words:W.words.length}]:[404,{error:"not found"}]}
  catch(e){window.deviceHealth?.log("Static " + p,e);r=[500,{error:"internal error"}]}
  if(relatedUnavailable && r[0]===200)r[1].related_unavailable=true;
  return new Response(JSON.stringify(r[1]),{status:r[0],headers:{"Content-Type":"application/json"}})};
startDictionary();
window.ensureDictionary=()=>{
  if(failed)startDictionary();
  return ready;
};
window.ensureThemes=ensureThemes;
// Use the pad's own token positions and validation before search applies
// connected speech or splits hyphens, either of which can shift indices.
function chosenSpans(text, readings) {
  const spans=[];
  const performed=performedText(text);
  const spoken=performed===text?null:performed.match(TOKEN);
  let i=0;
  for(const match of text.matchAll(TOKEN)){
    const token=spoken?.[i]??match[0];
    const choice=readings[i++];
    // A title changes quotation punctuation without fixing a pronunciation.
    // Only the reviewed bare connector creates an implicit fixed span.
    const connector=match[0]==="n"&&token==="'n'";
    if(!choice && !connector)continue;
    const word=wordInfo(token,choice);
    const entry=W.info.get(word.norm);
    if((word.selected!=null || connector) && entry?.prons.length)spans.push({
      start:match.index,end:match.index+match[0].length,norm:word.norm,
      phones:selectableReadings(word.norm)[word.selected??0]
    });
  }
  return spans;
}
window.soundData=()=>({W,phraseTimeout:normal=>transferTimeout(normal,W?manifest.bytes["data/expressions.json"]*3:coreBytes),selectableReadings,caseKey,optionalData,phraseIntegrity:manifest.integrity["data/expressions.json"],chosenSpans,performedText,quoteTitles,expandNumbers,heldReading,keys,strip,isV,segments,closeCodaScore,consSim,matched,verifiedResultWord,verifiedResultRecord,relatedSet,assocEnsure,relatedCore,tail});
})();
