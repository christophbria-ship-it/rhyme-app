const $=s=>document.querySelector(s),q=$('#q'),sug=$('#sug'),status=$('#status'),results=$('#results');
// Keep edits usable in this tab even when browser storage is denied or full.
// Never replace a previously unreadable draft with a new, apparently blank one.
const deviceStore = (() => {
  const pending = new Map(), unreadable = new Set(), failed = new Set();
  const warning = document.createElement('p');
  warning.id = 'saveWarning';
  warning.hidden = true;
  warning.setAttribute('role', 'alert');
  warning.textContent = 'Device storage unavailable. Some changes are only in this tab. Download your lyrics before leaving.';
  $('#main').prepend(warning);
  function report(key, error) {
    if (!failed.has(key)) window.deviceHealth?.log('Device storage', error);
    failed.add(key);
    warning.hidden = false;
  }
  function write(key, value, expected) {
    try {
      if (expected !== undefined) {
        const current = localStorage.getItem(key);
        if (current !== expected && current !== value) return 'conflict';
        unreadable.delete(key);
      }
      if (!unreadable.has(key)) {
        if (value === null) localStorage.removeItem(key);
        else localStorage.setItem(key, value);
        pending.delete(key);
        failed.delete(key);
        warning.hidden = failed.size === 0;
        return true;
      }
    } catch (error) { report(key, error); }
    pending.set(key, value);
    return false;
  }
  return {
    getItem(key) {
      if (pending.has(key)) return pending.get(key);
      try { return localStorage.getItem(key); }
      catch (error) {
        unreadable.add(key);
        report(key, error);
        return null;
      }
    },
    // Called only after the current editor text has been backed up.
    // Adopt the current durable value without writing it or stale pending text.
    adoptLatest(key) {
      try {
        const value=localStorage.getItem(key);
        pending.delete(key);
        unreadable.delete(key);
        failed.delete(key);
        warning.hidden=failed.size===0;
        return {ok:true,value};
      } catch(error) {
        unreadable.add(key);
        report(key,error);
        return {ok:false};
      }
    },
    setItem: write,
    removeItem: (key, expected) => write(key, null, expected)
  };
})();
let sugIdx=-1,sugTimer,sugSeq=0,ctrl,lastRhymes;
const VIEW_KEY='rhymer-result-view';
let rhymeView='all';
const viewButtons=[...document.querySelectorAll('[data-rhyme-view]')];
function setRhymeView(view){
  rhymeView=view;
  viewButtons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.rhymeView===view)));
}
viewButtons.forEach(b=>b.addEventListener('click',()=>{
  if(b.dataset.rhymeView===rhymeView)return;
  setRhymeView(b.dataset.rhymeView);
  try{deviceStore.setItem(VIEW_KEY,rhymeView)}catch(e){}
  if(lastRhymes&&lastRhymes.word.toLowerCase()===q.value.trim().toLowerCase())render(lastRhymes);
  else if(q.value.trim()&&status.dataset.state!=='loading')search();
}));
try{if(deviceStore.getItem(VIEW_KEY)==='common')setRhymeView('common')}catch(e){}
const esc=s=>s.replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function reviewedNameDisplay(word){const entry=window.soundData?.().W?.lex?.reviewedWords?.get(word);return ['Proper name','Geographical name'].includes(entry?.register)?entry.display:word}
function allowSuggestion(text){return !($('#clean')?.checked && window.SoundSearch?.hasProfanity(text))}
function closeSug(){sugSeq++;clearTimeout(sugTimer);sug.hidden=true;sug.replaceChildren();sugIdx=-1;q.setAttribute('aria-expanded','false');q.removeAttribute('aria-activedescendant')}
q.addEventListener('input',()=>{closeSug();const v=q.value.trim();if(v)sugTimer=setTimeout(()=>loadSug(v,sugSeq),120)});
async function loadSug(v,seq){
  if(document.activeElement!==q)return;
  try{const r=await fetch('api/suggest?verified_words=1&q='+encodeURIComponent(v));const d=await r.json();
    if(seq!==sugSeq||document.activeElement!==q||v!==q.value.trim())return;
    if(Array.isArray(d.suggestions))d.suggestions=d.suggestions.filter(allowSuggestion);
    if(!r.ok||!Array.isArray(d.suggestions)||!d.suggestions.length){closeSug();return}
    sugIdx=-1;sug.innerHTML=d.suggestions.map((w,i)=>`<li id="word-suggestion-${i}" role="option" aria-selected="false" data-w="${esc(w)}">${esc(reviewedNameDisplay(w))}</li>`).join('');
    sug.hidden=false;q.setAttribute('aria-expanded','true');
  }catch(e){if(seq===sugSeq)closeSug()}}
function chooseSug(li){q.value=reviewedNameDisplay(li.dataset.w);closeSug();search()}
sug.addEventListener('mousedown',e=>{const li=e.target.closest('[role=option]');if(li){e.preventDefault();chooseSug(li)}});
sug.addEventListener('click',e=>{const li=e.target.closest('[role=option]');if(li&&!sug.hidden)chooseSug(li)});
q.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();closeSug();return}const items=[...sug.querySelectorAll('[role=option]')];if(sug.hidden||!items.length)return;
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();
    sugIdx=sugIdx<0?(e.key==='ArrowDown'?0:items.length-1):(sugIdx+(e.key==='ArrowDown'?1:-1)+items.length)%items.length;
    items.forEach((li,i)=>li.setAttribute('aria-selected',i===sugIdx));q.setAttribute('aria-activedescendant',items[sugIdx].id);items[sugIdx].scrollIntoView({block:'nearest'})}
  else if(e.key==='Enter'&&sugIdx>=0){e.preventDefault();chooseSug(items[sugIdx])}});
q.addEventListener('blur',()=>{sugSeq++;clearTimeout(sugTimer);const marker=sugSeq;setTimeout(()=>{if(marker===sugSeq)closeSug()},150)});
$('#f').addEventListener('submit',e=>{e.preventDefault();search()});
['#syl','#pos','#freq','#minl','#maxl','#sort','#match'].forEach(s=>$(s).addEventListener('change',()=>q.value.trim()&&search()));
results.addEventListener('click',e=>{
  if(window.songSheet)return;const w=e.target.closest('.w');if(w){q.value=w.dataset.w;search();scrollTo(0,0)}
});
const HISTORY_KEY='rhymer-recent-searches';
function recentSearches(){
  try{const saved=JSON.parse(deviceStore.getItem(HISTORY_KEY)||'[]');return Array.isArray(saved)?saved.filter(x=>typeof x==='string'&&x.length>0&&x.length<=80).slice(0,12):[]}
  catch(e){return[]}
}
function displayRecent(){
  const prior=recentSearches(), box=$('#historyList');
  const focused=box.contains(document.activeElement) && document.activeElement.dataset.history;
  box.innerHTML=prior.length?prior.map(w=>`<button type="button" class="ghost recent-word" data-history="${esc(w)}">${esc(w)}</button>`).join(''):'<p class="hint">Search for a word to start a list.</p>';
  $('#historyCount').textContent=String(prior.length);$('#historyClear').hidden=!prior.length;
  if(focused){
    const restored=[...box.querySelectorAll('[data-history]')].find(button=>button.dataset.history===focused);
    (restored||$('#historyBox summary')).focus({preventScroll:true});
  }
}
function rememberSearch(w){
  if(!w||w.length>80)return;
  try{deviceStore.setItem(HISTORY_KEY,JSON.stringify([w,...recentSearches().filter(x=>x.toLowerCase()!==w.toLowerCase())].slice(0,12)));displayRecent()}catch(e){}
}
$('#historyList').addEventListener('click',e=>{const b=e.target.closest('button[data-history]');if(b){q.value=b.dataset.history;search({targetTab:"rhymes"});$('#historyBox').open=false}});
$('#historyClear').addEventListener('click',()=>{try{deviceStore.removeItem(HISTORY_KEY);displayRecent();$('#historyBox summary').focus()}catch(e){}});
addEventListener('storage', event => {
  if((event.key===HISTORY_KEY || event.key===null) && event.storageArea===localStorage) displayRecent();
});
displayRecent();
async function search({lookupMeaning=true,initial=false,targetTab=null}={}){closeSug();
  const w=q.value.trim();
  if(!w){
    // An empty submission is a validation error, not a destructive search.
    if(window.songSheet && status.dataset.state==='done'){
      status.querySelector('.empty-search-warning')?.remove();
      status.insertAdjacentHTML('beforeend','<div class="err empty-search-warning" role="alert">Please enter a word.</div>');
    }else if(status.dataset.state!=='loading')showErr('Please enter a word.');
    return;
  }
  ctrl?.abort();lastRhymes=undefined;
  const request=new AbortController();ctrl=request;
  const dictionary=window.RhymerMeanings;
  if(lookupMeaning)dictionary?.lookup(w);
  if(window.songSheet)return window.songSheet.find(w,request.signal,initial,targetTab);
  if(targetTab==="rhymes"){if(document.body.dataset.tab!=="rhymes"){location.hash="#rhymes";showTab("rhymes")}focusActiveTab("rhymes")}
  else if(document.activeElement===q)focusActiveTab("rhymes");
  const key=w.replace(/[’‘ʼ]/g,"'").replace(/[‐‑]/g,"-");
  const p=themeParams(new URLSearchParams({word:key,sort:$('#sort').value,limit:'1000',verified_words:'1'}));
  [['syllables','#syl'],['pos','#pos'],['min_freq','#freq'],['min_len','#minl'],['max_len','#maxl'],['min_match','#match']].forEach(([k,s])=>{if($(s).value)p.set(k,$(s).value)});
  history.replaceState(null,'','?'+new URLSearchParams({w})+location.hash);
  if(dictionary?.headword(w)&&!/^[a-zà-öø-ÿ][a-zà-öø-ÿ'.-]{0,44}$/i.test(key)){
    status.dataset.state='empty';
    status.textContent='Rhymes for this spelling aren’t supported yet. Show meanings can look it up separately.';
    results.replaceChildren();
    return
  }
  status.innerHTML='<span class="spinner"></span>Finding rhymes…';status.dataset.state='loading';
  results.innerHTML='<div class="skel"></div><div class="skel" style="width:70%"></div><div class="skel" style="width:85%"></div>';
  try{const r=await fetch('api/rhymes?'+p,{signal:request.signal});const d=await r.json();
    if(request!==ctrl)return;
    if(!r.ok)throw new Error(d.error||('HTTP '+r.status));rememberSearch(d.word);render(d)}
  catch(e){if(request===ctrl&&e.name!=='AbortError')showErr('Something went wrong: '+e.message)}}
function showErr(m){status.dataset.state='error';status.innerHTML=`<div class="err" role="alert">${esc(m)}</div>`;results.innerHTML=''}
// The engine has already limited this list to verified words and close sounds.
function commonRhymes(items,limit,close){
  return items.filter(it=>it.freq>=2).sort((a,b)=>(close?b.score-a.score:0)||b.freq-a.freq||a.word.localeCompare(b.word,'en')).slice(0,limit);
}
function render(d){
  lastRhymes=d;
  const brief=rhymeView==='common';
  let left=30;
  const tiers=[['perfect','Perfect','Same ending sound. ×2 or more is a multi-syllable rhyme.'],['near','Close','Matching vowels with a similar consonant pattern.']].map(([k,title,desc])=>{
    const items=brief?commonRhymes(d[k],left,k==='near'):d[k];
    if(brief)left-=items.length;
    return {k,title,desc,items,count:brief?items.length:d[k+'_total']||0};
  });
  const total=tiers.reduce((a,t)=>a+t.count,0),mm=$('#match').value;
  const noPronunciation=!['dict','derived'].includes(d.confidence);
  const shown=tiers.reduce((a,t)=>a+t.items.length,0);
  const meta=`<span class="meta">${esc(d.word)}${d.reading?" · Read as "+esc(d.reading):""}${!noPronunciation&&d.pronunciations.length?' · /'+esc(d.pronunciations[0])+'/':''} · ${brief?`${total} common ${total===1?'rhyme':'rhymes'} shown`:shown<total?`Showing ${shown} of ${total} rhymes`:`${total} ${total===1?'rhyme':'rhymes'}`}${mm?` · multi-syllable ×${esc(mm)}+`:''}</span>`;
  const empty=total?'':`<div class="empty" id="empty">${noPronunciation?`No verified pronunciation for “${esc(d.word)}”. Check the spelling or try another word.`:`No ${brief?'common ':''}perfect or close rhymes found for “${esc(d.word)}”. ${brief?'Try Full results for less common matches.':'Try loosening the filters or searching for another word.'}`}</div>`;
  status.dataset.state=total?'done':'empty';status.innerHTML=meta;
  let rank=0;
  results.innerHTML=empty+tiers.map(({k,title,desc,items,count})=>{
    if(!items.length)return '';
    const groups={};items.forEach(it=>(groups[it.syllables]=groups[it.syllables]||[]).push(it));
    return `<section class="tier" data-tier="${k}"><h2>${title}<span class="badge b-${k}">${count}</span> <small>${desc}</small></h2>`+
      Object.keys(groups).sort((a,b)=>a-b).map(s=>`<div class="group"><h3 id="rhymes-${k}-${s}">${s} syllable${s==1?'':'s'}</h3><ol class="rhyme-list" role="list" start="${rank+1}" aria-labelledby="rhymes-${k}-${s}">`+
        groups[s].map(it=>`<li class="rhyme-row" value="${++rank}"><span class="rhyme-rank" aria-hidden="true">${rank}</span><button type="button" class="w ${it.freq>=4?'common':it.freq>0&&it.freq<1?'rare':''}${it.conf&&it.conf!=='dict'?' gen':''}${it.themed?' on':''}${it.matched_syllables>1?' multi':''}" data-w="${esc(it.word)}" title="${esc((it.pos.join(', ')||'—')+ (it.freq===0?' · popularity not measured':' · Zipf '+it.freq)+(it.conf&&it.conf!=='dict'?' · generated pronunciation ('+it.conf+')':'')+(it.themed?' · on theme':'')+(it.matched_syllables>1?' · multi-syllable ×'+it.matched_syllables:''))}">${esc(it.word)}${it.matched_syllables>1?`<sup>×${it.matched_syllables}</sup>`:''}</button>${starBtn(it.word,'word')}</li>`).join('')+'</ol></div>').join('')+'</section>'
  }).join('');
}
const init=new URLSearchParams(location.search).get('w');

// ---------------- tabs ----------------
const TABS=['rhymes','line','pad'];
// A contextual route must not strand focus in the now-hidden panel or
// focus the text input (which would raise a mobile keyboard).
function focusActiveTab(t){if(document.body.dataset.tab===t)$('#t-'+t).focus({preventScroll:true})}

function showTab(t){if(!TABS.includes(t))t='rhymes';
  window.songSheet?.beforeTabChange?.(document.body.dataset.tab,t);
  TABS.forEach(x=>{const tab=$('#t-'+x),selected=x===t;$('#tab-'+x).hidden=!selected;tab.setAttribute('aria-selected',selected);tab.tabIndex=selected?0:-1});
  document.body.dataset.tab=t;if(t==='pad')padAnalyze()}
addEventListener('hashchange',()=>showTab(location.hash.slice(1)));
$('.tabs').addEventListener('keydown',e=>{
  const at=TABS.indexOf(e.target.id.slice(2));if(at<0)return;
  const next={ArrowLeft:(at+2)%3,ArrowRight:(at+1)%3,Home:0,End:2}[e.key];
  if(next===undefined)return;e.preventDefault();const id=TABS[next];showTab(id);location.hash=id;$('#t-'+id).focus();
});
$('.skip-link').addEventListener('click',e=>{e.preventDefault();$('#main').focus();$('#main').scrollIntoView({block:'start'})});
// ---------------- themed rhymes toggle ----------------
const tToggle=$('#themeToggle'),tSel=$('#theme'),tOnly=$('#themeOnly');let themesLoaded=false;
let THEMES=[];
const retryThemesButton=document.createElement("button");
retryThemesButton.type="button";
retryThemesButton.className="ghost";
retryThemesButton.textContent="Retry mood themes";
retryThemesButton.hidden=true;
$("#themebar").append(retryThemesButton);
let themeRequest;
async function loadThemes(retry=false){
  if(themesLoaded)return;
  if(themeRequest)return themeRequest;
  themeRequest=fetchThemes(retry);
  try{await themeRequest}finally{themeRequest=null}
}
async function fetchThemes(retry){
  retryThemesButton.disabled=true;
  if(!retry)tSel.replaceChildren(new Option("Related to my word","related"));
  try{
    const response=await fetch(retry?"api/themes?retry=1":"api/themes");
    if(!response.ok)throw new Error("Themes HTTP "+response.status);
    const data=await response.json();
    if(!data.themes?.length)throw new Error("Mood themes unavailable");
    THEMES=data.themes;
    const group=document.createElement("optgroup");
    group.label="Mood themes";
    for(const theme of THEMES)group.append(new Option(theme.label,theme.id));
    tSel.append(group);
    const saved=deviceStore.getItem("rhymer-theme");
    if(!retry && saved && THEMES.some(t=>t.id===saved))tSel.value=saved;
    themesLoaded=true;
    fillMoods();
  }catch(error){
    window.deviceHealth?.log("Mood themes",error);
  }finally{
    retryThemesButton.disabled=false;
    retryThemesButton.hidden=themesLoaded||!tToggle.checked;
  }
}
retryThemesButton.onclick=async()=>{
  await loadThemes(true);
  // Loading more options must not submit a draft or change the active filter.
  if(themesLoaded && tToggle.checked)tSel.focus();
};
function themeParams(p){if(tToggle.checked&&tSel.value){p.set('theme',tSel.value);if(tOnly.checked)p.set('theme_only','1')}return p}
function themeChanged(){retryThemesButton.hidden=themesLoaded||!tToggle.checked;tToggle.setAttribute('aria-checked',tToggle.checked);tSel.disabled=tOnly.disabled=!tToggle.checked;
  document.body.classList.toggle('themed',tToggle.checked&&!!tSel.value);deviceStore.setItem('rhymer-theme-on',tToggle.checked?'1':'');
  if(themesLoaded&&tSel.value)deviceStore.setItem('rhymer-theme',tSel.value);rerun()}
function rerun(){const t=document.body.dataset.tab;if(t==='line'){if($('#prevLine').value.trim())lineHelp()}else if(q.value.trim())search()}
tToggle.addEventListener('change',async()=>{if(tToggle.checked){await loadThemes(true);if(!tSel.value)tSel.value='related'}themeChanged()});
tSel.addEventListener('change',themeChanged);tOnly.addEventListener('change',themeChanged);
// ---------------- line helper ----------------
const lineStatus=$('#lineStatus'),lineOut=$('#lineOut');
const meter=l=>!l||!l.words.length?'<span class="meta">—</span>':l.words.map(w=>`<span class="mw${w.known?'':' unk'}" title="${esc(w.stress.replace(/\//g,'DUM ').replace(/u/g,'da ').trim())}"><b>${esc(w.word)}</b><i>${esc(w.stress.replace(/\//g,'●').replace(/u/g,'○'))}</i></span>`).join('');
let lastLineResult=null,lineSeq=0,lastLineQuery=null;
function offerLineRetry(query,message){
  if(!query)return;
  const warning=document.createElement("div");
  warning.className="err";warning.setAttribute("role","status");warning.textContent=message;
  const button=document.createElement("button");
  button.type="button";button.className="ghost";button.textContent="Retry line helper";
  button.style.minHeight="48px";button.style.maxWidth="100%";
  button.onclick=()=>runLine(new URLSearchParams(query),true);
  lineStatus.append(warning,button);
}
function lineHelp(){
  const prev=$('#prevLine').value.trim();
  if(!prev){lineSeq++;lastLineResult=null;lastLineQuery=null;lineStatus.dataset.state='error';lineStatus.innerHTML='<div class="err" role="alert">Write the line you want to rhyme with first.</div>';lineOut.innerHTML='';return}
  const params=new URLSearchParams({prev,line:$('#curLine').value,limit:'60',names:$('#lineNames').checked?'1':'0'});
  if($('#lineClassified').checked)params.set('classified_only','1');
  return runLine(themeParams(params));
}
async function runLine(p,retry=false){
  const seq=++lineSeq;
  lastLineResult=null;lastLineQuery=new URLSearchParams(p);
  lineStatus.dataset.state='loading';lineStatus.innerHTML='<span class="spinner"></span>Counting syllables…';
  try{
    if(retry)await window.ensureDictionary?.();
    if(retry&&p.get("theme")&&p.get("theme")!=="related")await window.ensureThemes?.(true);
    const r=await fetch('api/line?'+p),d=await r.json();
    if(seq!==lineSeq)return;
    if(!r.ok)throw new Error(d.error||('HTTP '+r.status));
    renderLine(d);
  }catch(e){
    if(seq!==lineSeq)return;
    window.deviceHealth?.log("Line helper",e);
    lineStatus.dataset.state='error';lineStatus.replaceChildren();
    lineOut.replaceChildren();offerLineRetry(p,e.message);
  }
}
function renderLine(result){lastLineResult=result;
  const d={...result,suggestions:Object.fromEntries(Object.entries(result.suggestions)
    .map(([tier,rows])=>[tier,rows.filter(row=>allowSuggestion(row.word))]))};
  const all=['perfect','near','slant'].flatMap(t=>d.suggestions[t].map(x=>({...x,tier:t})));
  const need=d.needed?`needs <strong>${d.needed}</strong> more syllable${d.needed==1?'':'s'}`:'is already as long as the first line';
  lineStatus.dataset.state=all.length?'done':'empty';
  const endingKnown=d.prev.words.at(-1)?.known,estimatedCount=[...d.prev.words,...d.line.words].some(w=>!w.known);
  lineStatus.innerHTML=!endingKnown?`<span class="meta">No verified pronunciation for “${esc(d.end_word)}”. Check spelling or use the rhyme search to explore estimated sounds.</span>`:`<span class="meta">Rhyming with “${esc(d.end_word)}” · ${d.target_syllables} syllables${estimatedCount?" (estimated count)":""} · your line ${need}${d.needed&&!d.fits_count?' — no rhymes fit exactly, showing any length':''}</span>`;
  if(d.related_unavailable)offerLineRetry(lastLineQuery,"Related data unavailable. Showing sound matches without the optional related ranking.");
  lineOut.innerHTML=`<div class="card meters"><div class="mrow"><span class="ml">${d.prev.syllables}</span><div class="mws">${meter(d.prev)}</div></div>
    <div class="mrow"><span class="ml">${d.line.syllables}</span><div class="mws">${meter(d.line)}</div></div></div>`+
    (all.length?['perfect','near','slant'].filter(t=>d.suggestions[t].length).map(t=>`<section class="tier" data-tier="${t}"><h2>${{perfect:'Perfect endings',near:'Near endings',slant:'Slant endings'}[t]}<span class="badge b-${t}">${d.suggestions[t].length}</span></h2><div class="words">`+
      d.suggestions[t].map(x=>`<span class="chip"><button type="button" class="w sugw${x.themed?' on':''}${x.conf!=='dict'?' gen':''}" data-w="${esc(x.word)}" title="${x.syllables} syllable${x.syllables==1?'':'s'}${x.themed?' · on theme':''}">${esc(x.word)}<sup>${x.syllables}</sup></button>${starBtn(x.word,'word')}</span>`).join('')+'</div></section>').join('')
    :`<div class="empty" id="lineEmpty">No endings found for “${esc(d.end_word)}”. Try a different word at the end of the first line.${lastLineQuery?.get('classified_only')==='1'?' Or turn off Verified words only to explore unclassified spellings.':''}</div>`)}
lineOut.addEventListener('click',e=>{const b=e.target.closest('.sugw');if(!b)return;const c=$('#curLine');c.value=(c.value.trim()+' '+b.dataset.w).trim();c.focus();lineHelp()});
$('#lineGo').addEventListener('click',lineHelp);
$('#lineNames').addEventListener('change',()=>{if(lastLineQuery&&$('#prevLine').value.trim())lineHelp()});
const LINE_CLASSIFIED_KEY='rhymer-line-classified';
$('#lineClassified').checked=deviceStore.getItem(LINE_CLASSIFIED_KEY)==='1';
$('#lineClassified').addEventListener('change',()=>{
  deviceStore.setItem(LINE_CLASSIFIED_KEY,$('#lineClassified').checked?'1':'0');
  if(lastLineQuery&&$('#prevLine').value.trim())lineHelp();
});
['#prevLine','#curLine'].forEach(s=>$(s).addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();lineHelp()}}));
$('#lineSample').addEventListener('click',()=>{$('#prevLine').value='The waves were crashing at my feet';$('#curLine').value='My heart was skipping';lineHelp()});
// ---------------- lyrics pad ----------------
const pad=$('#pad'),padLines=$('#padLines'),padKey='rhymer-pad';let padTimer,padSeq=0;
let persistedPad=deviceStore.getItem(padKey);
pad.value=persistedPad||'';
// Clipboard feedback must never replace an unresolved draft-save warning.
const padTransferStatus=document.createElement('span');
padTransferStatus.id='padTransferStatus';
padTransferStatus.className='saved';
padTransferStatus.setAttribute('role','status');
padTransferStatus.hidden=true;
$('#padSaved').after(padTransferStatus);
const padRecover=document.createElement('button');
padRecover.id='padRecoverDraft';
padRecover.type='button';
padRecover.className='ghost';
padRecover.textContent='Save version & load newer draft';
padRecover.hidden=true;
padTransferStatus.after(padRecover);
let padSaveUnresolved=false,padCopyRequest=0;
padRecover.onclick=()=>{
  // The explicit choice saves the local edit as a manual version before
  // loading the latest durable text. If either step fails, keep the editor.
  const hadText=!!pad.value.trim(),guard={saved:false};
  if(!pad.dispatchEvent(new CustomEvent('beforedraftadopt',{cancelable:true,detail:guard}))||!guard.saved){
    $('#padSaved').textContent='Not saved. Could not save a draft-history version. Both lyrics kept; download this edit.';
    return;
  }
  const result=deviceStore.adoptLatest(padKey);
  if(!result.ok){
    $('#padSaved').textContent=hadText?'Not saved. Could not load the newer draft. This edit is in draft history.':'Could not load the newer draft. Current pad kept.';
    return;
  }
  persistedPad=result.value;
  padSaveUnresolved=false;
  padRecover.hidden=true;
  clearPadTransferFeedback();
  pad.value=result.value||'';
  pad.focus();
  // Notify analysis/undo/history, but never write the adopted external draft.
  pad.dispatchEvent(new CustomEvent('input',{bubbles:true,detail:{adoptedSavedDraft:true}}));
  $('#padSaved').textContent=hadText?'Loaded saved draft. Your other edit is in draft history.':'Loaded saved draft.';
};
function clearPadTransferFeedback(){
  padTransferStatus.textContent='';
  padTransferStatus.hidden=true;
}
function padCopyFeedback(message){
  if(padSaveUnresolved){
    padTransferStatus.hidden=false;
    padTransferStatus.textContent=message;
  }else{
    clearPadTransferFeedback();
    $('#padSaved').textContent=message;
  }
}
function persistPadDraft(value) {
  const status = $('#padSaved');
  const clearing = value === null;
  const saved = clearing
    ? deviceStore.removeItem(padKey, persistedPad)
    : deviceStore.setItem(padKey, value, persistedPad);
  clearPadTransferFeedback();
  padSaveUnresolved=saved!==true;
  padRecover.hidden=saved!=='conflict';
  if (saved === 'conflict') {
    status.textContent = 'Not saved. A different draft is saved on this device. Download these lyrics before reopening.';
    return false;
  }
  if (saved) persistedPad = value;
  if (clearing) status.textContent = saved ? '' : 'Earlier draft may still be saved.';
  else status.textContent = saved ? 'Saved' : 'Not saved. Download your lyrics.';
  return true;
}
pad.addEventListener('input',event=>{if(!event.detail?.adoptedSavedDraft)persistPadDraft(pad.value);scheduleAnalysis()});
const LCOL=['#7A3E1D','#2F6B5E','#6B4C9A','#9A3B52','#3E6A9A','#8A6A1F','#4F7A2E','#A0522D'];
function padPlanValue(){const raw=($('#padPlan').value||'').trim();if(!raw||raw.toLowerCase()==='free')return{plan:'',note:''};
  const plan=raw.toUpperCase();if(!/^[A-H]{2,8}$/.test(plan))return{plan:'',note:'Target scheme should be 2–8 letters, A through H.'};return{plan,note:''}}
function scheduleAnalysis(){
  // Invalidate requests immediately, even during the debounce interval.
  padSeq++;
  clearTimeout(padTimer);
  padTimer=setTimeout(padAnalyze,180);
}
let combinationRows=[], combinationVisible=12;
function renderCombinations(rows, reset=true){
  if(reset){combinationRows=rows;combinationVisible=12}
  $('#combinationStatus').textContent=combinationRows.length
    ? combinationRows.length+' possible sound group'+(combinationRows.length===1?'':'s')
    : 'No verified combinations yet.';
  $('#combinationList').innerHTML=combinationRows.slice(0,combinationVisible).map(group=>
    '<li><strong>'+ (group.tier==='perfect'?'Perfect':'Rhyme family') +'</strong> <span>'+
    group.lines.map(item=>'Line '+item.line+': '+esc(item.word)).join(' · ')+'</span></li>').join('');
  $('#combinationMore').hidden=combinationRows.length<=combinationVisible;
}
$('#combinationMore').addEventListener('click',()=>{combinationVisible+=12;renderCombinations([],false)});
$('#combinationBox').addEventListener('toggle',()=>{if($('#combinationBox').open)padAnalyze()});
async function padAnalyze(retry=false){clearTimeout(padTimer);const seq=++padSeq,text=pad.value;const{plan,note}=padPlanValue();
  try{
    if(retry===true)await window.ensureDictionary?.();
    if(seq!==padSeq)return;
    const body={text,readings:window.songSheet?.padReadings(text),combinations:$("#combinationBox").open};if(plan)body.plan=plan;
    const r=await fetch('api/analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const d=await r.json();
    if(seq!==padSeq)return;if(!r.ok)throw new Error(d.error);
    if(body.combinations)renderCombinations(d.rhyme_combinations||[]);
    padLines.innerHTML=d.lines.map((l,i)=>{
      if(l.section)return `<li class="sec" data-n="${i+1}"><span class="stag">[${esc(l.section)}]</span></li>`;
      if(!l.words.length)return '<li class="blank"></li>';
      const tip=l.plan==='hit'?'matches the target scheme':l.plan==='miss'?'does not match the target scheme':l.plan==='need'?'still needs a rhyme':(l.match==='repeat'?'Repeated ending spelling':!l.words.at(-1).known?'Unverified ending; not grouped by sound':l.match?l.match+' rhyme':'new rhyme sound');
      return `<li data-n="${i+1}"><span class="syl" title="syllables">${l.syllables}</span><span class="let${l.match?' m-'+l.match:''}${l.plan?' plan-'+l.plan:''}" style="--c:${LCOL[(l.letter.charCodeAt(0)-65)%LCOL.length]}" title="${esc(tip)}">${l.letter}</span><button type="button" class="endw" data-w="${esc(l.end)}">${esc(l.end)}</button>${starBtn(l.end,'word')}</li>`}).join('');
    const estimates=window.songSheet?.scan(d.lines) || 0;
    const estimateNote=estimates ? "Estimated readings for "+estimates+" word"+(estimates===1?"":"s")+". Check syllable counts. Unknown sounds do not count toward rhyme matches." : "";
    const internal=d.lines.flatMap((l,i)=>(l.internal||[]).map(x=>({...x,line:i+1})));
    $('#internalCount').textContent=String(internal.length);
    $('#internalList').innerHTML=internal.length?internal.map(x=>{
      const match=x.matched_syllables?`${x.matched_syllables} matching syllables`:x.tier==='perfect'?'Perfect':'Near';
      return `<li><span class="internal-line">Line ${x.line}</span> <strong>${esc(x.left)} / ${esc(x.right)}</strong> <span>${match}</span></li>`;
    }).join(''):'<li>No internal rhymes found yet.</li>';
    const words=d.lines.reduce((a,l)=>a+l.words.length,0);
    const restored=new Set();
    for(const line of d.lines)for(const {word,norm} of line.words){
      if(!norm.includes("'"))continue;
      const typed=word.toLowerCase().replace(/[’‘ʼ]/g,"'");
      if(typed==="'n'" && norm==="'n")continue;
      if(typed!==norm && typed.replace(/['‐‑-]/g,"")===norm.replaceAll("'",""))restored.add(norm);
    }
    const readingNote=restored.size?"Read with apostrophes: "+[...restored].join(", ")+".":"";
    const ambiguous=d.lines.some(line=>line.words.some(w=>w.known&&w.selected==null&&
      window.soundData?.()?.W?.info.get(w.norm)?.prons.length>1));
    const readingBasis=ambiguous?"Scheme may use alternative dictionary readings; cadence and vowel metrics use the first reading unless a reading is chosen.":"";
    const notes=[readingNote,estimateNote,readingBasis,note,...(d.plan_notes||[])].filter(Boolean).map(n=>`<span class="pnote">${esc(n)}</span>`).join('');
    const coverage=d.rhyme_coverage;
    const metrics=coverage?(()=>{
      const {matched_syllables:m,verified_syllables:v,unverified_words:u,no_vowel_words:empty}=coverage;
      const coverageText=v?`${m}/${v} (${Math.round(100*m/v)}%)`:"Unavailable";
      const exclusions=[u?`${u} unverified word${u===1?"":"s"} excluded`:"",empty?`${empty} word${empty===1?"":"s"} without a verified vowel`:""].filter(Boolean).join("; ");
      const buckets=new Map();
      for(const [length,count] of d.rhyme_length_distribution||[]){const key=Math.min(length,4);buckets.set(key,(buckets.get(key)||0)+count)}
      const distribution=[...buckets].sort((a,b)=>a[0]-b[0]).map(([length,count])=>`${length===4?"4+":length}: ${count}`).join(" · ");
      return `<span id="rhymeCoverage" class="rhyme-metric">Vowel coverage (verified readings) <b>${esc(coverageText)}</b>${exclusions?` · ${esc(exclusions)}`:""}</span><span id="rhymeLengths" class="rhyme-metric">Match lengths (vowels: words) <b>${esc(distribution||"No comparisons yet")}</b></span>`;
    })():"";

    $('#padStats').innerHTML=d.total_lines?`<span id="scheme">Scheme <b>${esc(d.scheme)}</b></span>${d.plan?` · Plan <b>${esc(d.plan)}</b>`:''} · ${d.total_lines} line${d.total_lines==1?'':'s'} · ${words} words · ${d.total_syllables} syllables · <span id="density" title="Rhyme density: average length (in vowels) of the longest rhyme each word makes with the 15 words before it. Unknown readings count as zero and break vowel runs.">Rhyme density <b>${d.rhyme_density.toFixed(2)}</b></span>${metrics}${notes}`:(note?`<span class="pnote">${esc(note)}</span>`:'Your verse analysis will appear here.');
  }catch(e){
    if(seq!==padSeq)return;
    renderCombinations([]);
    padLines.replaceChildren();
    $('#internalCount').textContent='0';
    $('#internalList').replaceChildren();
    window.songSheet?.scan(null);
    $('#padStats').innerHTML=`<div class="err" role="alert">Couldn't analyse lyrics: ${esc(e.message)}</div>`;
    if(window.ensureDictionary && !window.soundData().W){
      const retryButton=document.createElement("button");
      retryButton.type="button";
      retryButton.className="ghost";
      retryButton.textContent="Retry analysis";
      retryButton.onclick=()=>{
        retryButton.disabled=true;
        retryButton.textContent="Retrying…";
        padAnalyze(true);
      };
      $("#padStats").append(retryButton);
    }
  }
}
padLines.addEventListener('click',e=>{const b=e.target.closest('.endw');if(!b)return;q.value=b.dataset.w;search({targetTab:"rhymes"});scrollTo(0,0)});
$('#padClear').addEventListener('click', () => {
  if (pad.value) {
    if (!confirm('Clear the lyrics pad?')) return;
    if (!pad.dispatchEvent(new Event('beforelyricsclear', {cancelable: true}))) {
      $('#padSaved').textContent = 'Lyrics kept. Draft history could not save a version.';
      return;
    }
  }
  if (!persistPadDraft(null)) return;
  pad.value = '';
  padAnalyze();
});
async function copyPad(label){
  const text=pad.value,request=++padCopyRequest;
  clearPadTransferFeedback();
  try {
    await navigator.clipboard.writeText(text);
  } catch (error) {
    if (request!==padCopyRequest||pad.value!==text) return;
    pad.select();
    try {
      if (!document.execCommand('copy')) throw error;
    } catch (failure) {
      window.deviceHealth?.log('Copy lyrics',failure);
      padCopyFeedback('Copy failed. Use Copy on the selected lyrics.');
      return;
    }
  }
  if (request===padCopyRequest&&pad.value===text) padCopyFeedback(label);
}
function downloadText(name,text){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/plain'}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
$('#padCopy').addEventListener('click',()=>copyPad('Copied'));
$('#padDownload').addEventListener('click',()=>downloadText('lyrics.txt',pad.value));
$('#padSuno').addEventListener('click',()=>copyPad('Suno copy'));
$('#padSunoDl').addEventListener('click',()=>downloadText('lyrics-suno.txt',pad.value));
const SUNO=['Intro','Verse 1','Pre-Chorus','Chorus','Bridge','Outro'];
$('#tagRow').innerHTML=SUNO.map(name=>`<button type="button" class="ghost tag" data-tag="${esc(name)}">[${esc(name)}]</button>`).join('');
$('#tagRow').addEventListener('click',e=>{const b=e.target.closest('[data-tag]');if(!b)return;insertTag(b.dataset.tag)});
function insertTag(name){const el=pad,i=el.selectionStart??el.value.length,j=el.selectionEnd??i;const before=el.value.slice(0,i),after=el.value.slice(j);
  const lead=before&&!before.endsWith('\n')?'\n':'';const chunk=lead+'['+name+']\n';el.value=before+chunk+after;const pos=(before+chunk).length;
  el.focus();el.setSelectionRange(pos,pos);el.dispatchEvent(new Event('input'))}
const savedPlan=deviceStore.getItem('rhymer-plan');if(savedPlan)$('#padPlan').value=savedPlan;
$('#padPlan').addEventListener('input',()=>{deviceStore.setItem('rhymer-plan',$('#padPlan').value);scheduleAnalysis()});
// ---------------- word bank (separate from rhymer-pad) ----------------
const BANK_KEY='rhymer-bank';
let bankSet=new Set(), bankMessage="";
const bankState=createWordBank(BANK_KEY,message=>{
  if(message!==undefined)bankMessage=message;
  renderBank();
});
for(const id of ['bankBox','padBankBox']){
  document.getElementById(id)?.insertAdjacentHTML('beforeend',
    '<p role="status" data-bank-status hidden></p><div data-bank-pending hidden>'+
    '<p>Unsaved word-bank edits are only in this tab. Download them before leaving.</p>'+
    '<button type="button" class="ghost" data-bank-retry>Retry word bank</button> '+
    '<button type="button" class="ghost" data-bank-download>Download unsaved words</button> '+
    '<button type="button" class="ghost" data-bank-discard>Discard unsaved words</button></div>');
}
document.querySelectorAll('[data-bank-retry]').forEach(b=>b.onclick=()=>bankState.flush());
document.querySelectorAll('[data-bank-download]').forEach(b=>b.onclick=()=>downloadText('unsaved-word-bank.json',JSON.stringify(bankState.exportEdits(),null,2)));
document.querySelectorAll('[data-bank-discard]').forEach(b=>b.onclick=()=>{
  if(!bankState.busy()&&confirm('Discard word-bank edits kept only in this tab?'))bankState.discard();
});

function bankRead(){return bankState.snapshot()}
function bankHas(text,kind){return bankSet.has(bankIdentity(String(text||''),kind))}
function renderBank(){const a=bankRead();bankSet=new Set(a.map(x=>bankIdentity(x.text,x.kind)));
  const html=a.length?a.map(x=>`<span class="bankitem" data-kind="${esc(x.kind||'word')}"><button type="button" class="banktxt bank-search" data-bank-search="${esc(x.text)}" aria-label="Find rhymes for ${esc(x.text)}">${esc(x.text)}</button><span class="bank-actions"><button type="button" class="ghost bcopy" data-copy="${esc(x.text)}">Copy</button><button type="button" class="ghost bins" data-insert="${esc(x.text)}" data-kind="${esc(x.kind||'word')}">Insert</button><button type="button" class="star on" data-save="${esc(x.text)}" data-kind="${esc(x.kind||'word')}" aria-pressed="true" aria-label="Remove from word bank">★</button></span></span>`).join(''):'<p class="hint">Nothing saved yet. Tap ★ on a rhyme, phrase, or line.</p>';
  ['#bankList','#padBank'].forEach(id=>{const n=$(id);if(n)n.innerHTML=html});
  const n=a.length;const c=$('#bankCount');if(c)c.textContent=String(n);const c2=$('#padBankCount');if(c2)c2.textContent=String(n);
  document.querySelectorAll('.star[data-save]').forEach(s=>{const on=bankHas(s.dataset.save,s.dataset.kind);s.classList.toggle('on',on);s.setAttribute('aria-pressed',on?'true':'false');s.setAttribute('aria-label',on?'Remove from word bank':'Save to word bank')});
  document.querySelectorAll('[data-bank-status]').forEach(n=>{n.textContent=bankMessage;n.hidden=!bankMessage});
  document.querySelectorAll('[data-bank-pending]').forEach(n=>{n.hidden=!bankState.unsaved()});
}
function bankWrite(a){return bankState.replace(a,(next,previous)=>window.songSheet?.beforeBank(next,previous))}
function bankToggle(text,kind){return bankState.toggle(text,kind,(next,previous)=>window.songSheet?.beforeBank(next,previous))}
function starBtn(text,kind){const on=bankHas(text,kind);return `<button type="button" class="star${on?' on':''}" data-save="${esc(text)}" data-kind="${kind||'word'}" aria-pressed="${on}" aria-label="${on?'Remove from word bank':'Save to word bank'}">★</button>`}
function insertIntoPad(text,kind){const el=pad;const i=el.selectionStart??el.value.length,j=el.selectionEnd??i;const before=el.value.slice(0,i),after=el.value.slice(j);let chunk;
  if(kind==='word'){
    // Preserve lyric punctuation when replacing a selected word or phrase.
    // Straight quotes are directional only when replacing text between them;
    // appending after a closed quote must still add the ordinary word space.
    const replacement=i<j;
    const leftJoined=/[\s\p{Ps}\p{Pi}—–-]$/u.test(before)||(replacement&&/["']$/.test(before));
    const rightJoined=/^[\s\p{Pe}\p{Pf},.!?;:%…—–-]/u.test(after)||(replacement&&/^["']/.test(after));
    const L=before&&!leftJoined?' ':'',R=after&&!rightJoined?' ':'';
    chunk=L+text+R;
  }
  else{const lead=before&&!before.endsWith('\n')?'\n':'';const trail=after===''||after.startsWith('\n')?'':'\n';chunk=lead+text+trail}
  el.value=before+chunk+after;const pos=(before+chunk).length;el.focus();try{el.setSelectionRange(pos,pos)}catch(e){}
  el.dispatchEvent(new Event('input'));if(location.hash!=='#pad')location.hash='#pad'}
document.addEventListener('click',e=>{const s=e.target.closest('.star');if(!s)return;e.preventDefault();e.stopPropagation();bankToggle(s.dataset.save,s.dataset.kind)},true);
document.addEventListener('click',e=>{const b=e.target.closest('.bins');if(!b)return;e.preventDefault();insertIntoPad(b.dataset.insert,b.dataset.kind||'word')});
document.addEventListener('click',e=>{const b=e.target.closest('[data-bank-search]');if(!b)return;e.preventDefault();
  const text=b.dataset.bankSearch;
  // The legacy server accepts only a single word. Keep the saved line
  // local and use its ending rather than sending the entire draft.
  q.value=window.songSheet?text:(text.match(/[a-zà-öø-ÿ][a-zà-öø-ÿ'.-]*/gi)?.at(-1)||"");
  search({targetTab:"rhymes"});$('#bankBox').open=false;scrollTo(0,0)});
document.addEventListener('click',e=>{const b=e.target.closest('.bcopy');if(!b)return;e.preventDefault();
  copyText(b.dataset.copy,b.closest('.bankitem')?.querySelector('.banktxt'),b)});
renderBank();
// restore theme toggle + initial tab
addEventListener('DOMContentLoaded',async()=>{
  showTab(location.hash.slice(1));
  const on=deviceStore.getItem('rhymer-theme-on');
  const optionsReady=loadThemes();
  if(on==='1'){
    await optionsReady;
    retryThemesButton.hidden=themesLoaded;tToggle.checked=true;tToggle.setAttribute('aria-checked','true');tSel.disabled=tOnly.disabled=false;document.body.classList.toggle('themed',!!tSel.value);
  }
  const restored=window.songSheet?.restore()??(init||recentSearches()[0]);
  if(restored&&!q.value){q.value=restored;search({lookupMeaning:!!init,initial:true})}
});

// ---------------- optional AI line writer ----------------
const AI_BASE=window.RHYMER_AI_BASE||(window.RHYMER_AI_URL?window.RHYMER_AI_URL.replace(/lines$/,''):'api/ai/');
async function aiGet(kind,body,timeout=30000){
  if(navigator.onLine===false)throw new Error('offline');
  const ac=new AbortController(),to=setTimeout(()=>ac.abort(),timeout);
  try{
    const r=await fetch(AI_BASE+kind,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:ac.signal,cache:'no-store'});
    let d;try{d=await r.json()}catch(e){d={}}if(!r.ok)throw new Error(d.error||('HTTP '+r.status));return d
  }catch(e){throw e.name==='AbortError'?new Error('timed out'):e}finally{clearTimeout(to)}
}
// Keep the button intact across rapid taps. Only the latest request
// may change selection or announce its outcome.
const copyStatus = document.createElement('div');
copyStatus.id = 'copyStatus';
copyStatus.setAttribute('role', 'status');
document.body.append(copyStatus);
let copyRequest = 0, copyTimer;
let confirmedButton = null;
function resetCopyFeedback() {
  if (confirmedButton) {
    confirmedButton.textContent = 'Copy';
    confirmedButton.classList.remove('copied');
    confirmedButton = null;
  }
  copyStatus.textContent = '';
}
async function copyText(text, source, button) {
  const request = ++copyRequest;
  clearTimeout(copyTimer);
  resetCopyFeedback();
  let copied = false;
  try {
    await navigator.clipboard.writeText(text);
    copied = true;
  } catch (error) {
    if (request !== copyRequest || !source?.isConnected) return;
    try {
      // Select just the word or line, excluding syllable counts and badges.
      const node = source.firstChild;
      if (node?.nodeType !== Node.TEXT_NODE || node.data !== text) throw error;
      const range = document.createRange();
      range.selectNodeContents(node);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      if (selection.toString() !== text) throw error;
      copied = document.execCommand('copy');
      if (copied) selection.removeAllRanges();
      else window.deviceHealth?.log('Copy text', error);
    } catch (failure) {
      window.deviceHealth?.log('Copy text', failure);
    }
  }
  if (request !== copyRequest) return;
  copyStatus.textContent = copied ? 'Copied' : 'Copy blocked. Touch and hold the text to copy it.';
  if (copied && button) {
    confirmedButton = button;
    button.classList.add('copied');
    button.textContent = button.classList.contains('cp') ? 'Copied ✓' : 'Copied';
  }
  copyTimer = setTimeout(resetCopyFeedback, copied ? 1400 : 5000);
}

// ---------------- AI line writer (Cloudflare Worker): many candidates, scored by the rhyme engine, best 8 shown ----------------
const MOODS=[['any','Any mood'],['related','Related to the line'],['hopeful','Hopeful'],['dark','Dark'],['nostalgic','Nostalgic'],['angry','Angry'],['dreamy','Dreamy']];
const RHYME_HINT=w=>/^[a-z]{3,}$/.test(w);
function fillMoods(){document.querySelectorAll('.aimood').forEach(s=>{const v=s.value;s.innerHTML=MOODS.map(([v,l])=>`<option value="${v}">${l}</option>`).join('')+
  (THEMES.length?'<optgroup label="Themes">'+THEMES.map(t=>`<option value="${esc(t.id)}">${esc(t.label)}</option>`).join('')+'</optgroup>':'');if(v)s.value=v})}
const scoreCls=s=>s>=80?'hi':s>=60?'mid':'lo';
function makeAI(box,{getInput,onInsert}){
  box.innerHTML=`<div class="card"><div class="aihead"><h2 class="ptitle">AI lines</h2><label class="chk">Mood <select class="aimood" aria-label="Mood"></select></label></div>
    <p class="hint aisrc"></p><div class="aistatus" aria-live="polite"></div><ol class="ailist"></ol>
    <div class="row"><button type="button" class="ghost aimore" hidden>More lines</button></div></div>`;
  fillMoods();const st=box.querySelector('.aistatus'),list=box.querySelector('.ailist'),more=box.querySelector('.aimore'),mood=box.querySelector('.aimood');
  let pool=[],shownTexts=new Set(),cur=null,busy=false,seed=0,hintsCache=null,stats={cands:0,model:''};
  async function hints(line,m){const p=new URLSearchParams({prev:line,line:'',limit:'40'});if(m==='related'||THEMES.some(t=>t.id===m))p.set('theme',m);
    const r=await fetch('api/line?'+p);const d=await r.json();if(!r.ok)throw new Error(d.error||r.status);
    if(!d.prev?.words?.at(-1)?.known)return d;
    // hints: perfect rhymes first (related to the line's meaning, then the most common), near rhymes only to fill up
    let rel=[];try{const rr=await fetch('api/related?'+new URLSearchParams({word:d.end_word,limit:'120',phrases:'0'}));if(rr.ok){const j=await rr.json();
      rel=j.related.filter(x=>x.group!=='slant'&&x.freq>=3.8&&x.pos.length&&RHYME_HINT(x.word))}}catch(e){}
    const H=[],addH=w=>{if(H.length<10&&!H.includes(w)&&w!==d.end_word&&allowSuggestion(w))H.push(w)};
    rel.filter(x=>x.tier==='perfect').slice(0,7).forEach(x=>addH(x.word));
    d.suggestions.perfect.filter(x=>x.freq>=4.2&&x.pos.length&&RHYME_HINT(x.word)).sort((a,b)=>b.freq-a.freq).slice(0,12).forEach(x=>{if(H.length<8)addH(x.word)});
    rel.forEach(x=>addH(x.word));d.hintWords=H;
    d.rhythm=(d.prev.words||[]).every(w=>w.known)?d.prev.words.map(w=>[...w.stress].map(c=>c==='/'?'DUM':'da').join('-')).join(' '):'';return d}
  function fallback(msg,h){box.dataset.state='fallback';more.hidden=true;
    const ends=h?['perfect','near'].flatMap(t=>h.suggestions[t]).slice(0,24):[];
    st.innerHTML=`<div class="note">AI unavailable (${esc(msg)}) — showing offline rhyme suggestions instead.</div>`+
      (ends.length?`<div class="words fb">${ends.map(x=>`<button type="button" class="w fbw" data-copy="${esc(x.word)}">${esc(x.word)}<sup>${x.syllables}</sup></button>`).join('')}</div>`:'');refreshClean()}
  function row(x){const det=[x.multi?`×${x.multi+1} multi`:'',x.internal?`${x.internal} internal`:''].filter(Boolean);
    return `<li class="ail t-${x.tier}"><span class="sc s-${scoreCls(x.score)}" title="Line score: end-rhyme strength, multi-syllable match, internal rhymes, syllable fit, freshness${x.sense!=null?', editor sense '+x.sense+'/10':''}">${x.score}</span><span class="tb t-${x.tier}">${x.tier==='assonant'?'vowel':x.tier}</span>${det.map(t=>`<span class="tb tx">${t}</span>`).join('')}<span class="txt">${esc(x.text)}</span><span class="syl" title="syllables">${x.syllables} syl</span>
      <button type="button" class="ghost cp" data-copy="${esc(x.text)}" aria-label="Copy line">Copy</button>${starBtn(x.text,'line')}${onInsert?`<button type="button" class="ghost ins" data-t="${esc(x.text)}">Insert</button>`:''}</li>`}
  const senseOf=new Map();
  async function rank(line,lines){lines=lines.slice(0,40).map(s=>String(s).slice(0,200));const body={line,lines,keep:40};
    if(lines.some(t=>senseOf.has(t)))body.sense=lines.map(t=>senseOf.has(t)?senseOf.get(t):6);
    const rr=await fetch('api/rank_lines',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    if(!rr.ok)return lines.map(t=>({text:t,tier:'none',syllables:0,score:0,multi:0,internal:0}));return(await rr.json()).lines}
  const eligible=x=>x.tier!=='none'&&x.score>=40&&!x.forced&&x.keep!==false;
  function showNext(limit=8){const fresh=pool.filter(x=>!shownTexts.has(x.text)&&eligible(x)&&allowSuggestion(x.text)).slice(0,limit);fresh.forEach(x=>shownTexts.add(x.text));
    list.insertAdjacentHTML('beforeend',fresh.map(row).join(''));return fresh.length}
  async function run(isMore){if(busy)return;const inp=getInput();if(!inp||!inp.line.trim()){box.hidden=false;box.dataset.state='error';st.innerHTML='<div class="err" role="alert">Write a lyric line first.</div>';return}
    busy=true;box.hidden=false;const line=inp.line.trim().slice(0,200);
    if(!isMore||!cur||cur.line!==inp.line||cur.context!==inp.context||cur.snapshot!==inp.snapshot||cur.anchor!==inp.anchor||cur.mood!==mood.value){pool=[];shownTexts=new Set();list.innerHTML='';seed=0;hintsCache=null;senseOf.clear();stats={cands:0,model:''}}cur={...inp,mood:mood.value};
    box.querySelector('.aisrc').innerHTML=`Next lines for “${esc(line)}”`;box.dataset.state='loading';more.hidden=true;
    if(isMore&&showNext()>0){box.dataset.state='done';status();busy=false;return}
    st.innerHTML=`<span class="spinner"></span>Generating ${isMore?'more ':''}suggestions and scoring eligible lines…`;let h=hintsCache;
    try{if(!h)h=hintsCache=await hints(line,mood.value)}catch(e){window.deviceHealth?.log("AI rhyme hints",e)}
    if(!h?.prev?.words?.at(-1)?.known){fallback(h?"Ending pronunciation is not verified":"Rhyme verification unavailable",h);busy=false;return}
    try{const body={line,mood:mood.value,count:24};if(seed)body.seed=seed;if(pool.length)body.exclude=pool.map(x=>x.text).slice(-60);
      if(h){body.syllables=Math.max(1,Math.min(40,h.target_syllables||1));if(/^[a-z][a-z'\-]{0,23}$/.test(h.end_word))body.end_word=h.end_word;
        if(h.hintWords.length)body.rhymes=h.hintWords.filter(allowSuggestion);if(h.rhythm&&/^[A-Za-z \-]{1,160}$/.test(h.rhythm))body.rhythm=h.rhythm;
        if(h.echo&&h.echo.words&&h.echo.words.length)body.echo={word:h.echo.word,words:h.echo.words.filter(allowSuggestion).slice(0,12)}}
      if(inp.context)body.context=inp.context.slice(-600);
      const d=await aiGet('lines',body,45000);seed++;
      if(!Array.isArray(d.lines)||!d.lines.length)throw new Error('no lines returned');
      if(Array.isArray(d.sense)&&d.sense.length===d.lines.length)d.lines.forEach((t,k)=>{const v=+d.sense[k];if(v>=0&&v<=10)senseOf.set(String(t).slice(0,200),v)});
      stats.cands+=d.lines.length;stats.model=d.model||stats.model;
      const known=new Set(pool.map(x=>x.text.toLowerCase()));const add=d.lines.filter(t=>!known.has(String(t).toLowerCase()));
      const ranked=await rank(line,[...pool.filter(x=>!shownTexts.has(x.text)).map(x=>x.text),...add].slice(0,40));
      pool=[...pool.filter(x=>shownTexts.has(x.text)),...ranked];
      const n=showNext();if(!n&&!list.children.length&&!pool.some(eligible))throw new Error('no strong rhymes this time — try again');
      box.dataset.state='done';status()}
    catch(e){if(list.children.length){box.dataset.state='done';status(' · couldn’t get more: '+e.message)}else fallback(e.message,h)}finally{busy=false}}
  function status(extra=''){const s=[...list.querySelectorAll('.ail:not([hidden]) .sc')].map(x=>+x.textContent),avg=s.length?Math.round(s.reduce((a,b)=>a+b,0)/s.length):0;
    const hidden=pool.filter(x=>eligible(x)&&!allowSuggestion(x.text)).length;
    st.innerHTML=`<span class="meta">Showing ${s.length} from ${stats.cands} returned AI candidates${s.length?' · average ranking score '+avg+'/100':' · no visible ranking scores'}${stats.model?' · '+esc(stats.model.split('/').pop()):''}${hidden?' · '+hidden+' hidden by word filter':''}${esc(extra)}</span>`;more.hidden=false}
  more.addEventListener('click',()=>run(true));mood.addEventListener('change',()=>{if(cur)run(false)});
  box.addEventListener('click',e=>{const c=e.target.closest('.cp,.fbw');if(c)copyText(c.dataset.copy,c.classList.contains('cp')?c.parentElement.querySelector('.txt'):c,c.classList.contains('cp')?c:null);const i=e.target.closest('.ins');if(i&&onInsert)onInsert(i.dataset.t)});
  function refreshClean(){
    for(const row of list.querySelectorAll('.ail'))row.hidden=!allowSuggestion(row.querySelector('.txt').textContent);
    for(const button of st.querySelectorAll('.fbw'))button.hidden=!allowSuggestion(button.dataset.copy);
    if(box.dataset.state==='done'){
      // Restore previously ranked candidates locally when the filter changes,
      // including a request made while every eligible candidate was hidden.
      showNext(Math.max(0,8-list.querySelectorAll('.ail:not([hidden])').length));status();
    }
  }
  return{run,refreshClean}}
const aiLine=makeAI($('#aiLine'),{getInput:()=>({line:$('#prevLine').value})});
$('#aiGo').addEventListener('click',()=>aiLine.run(false));
function padCurrent(){const lines=pad.value.split('\n');let idx=pad.value.slice(0,pad.selectionStart).split('\n').length-1;
  if(document.activeElement!==pad&&pad.selectionStart===0)idx=lines.length-1;
  while(idx>0&&!lines[idx].trim())idx--;return{lines,idx}}
let padIdx=0,padSnapshot=null;
const aiPad=makeAI($('#aiPad'),{getInput:()=>{const{lines,idx}=padCurrent();padIdx=idx;padSnapshot=pad.value;
    // Snapshot is local only; request bodies still send only the selected line
    // and the existing bounded context. Never insert against a changed draft.
    return{line:lines[idx]||'',context:lines.slice(Math.max(0,idx-4),idx).filter(l=>l.trim()).join('\n'),snapshot:padSnapshot,anchor:idx}},
  onInsert:t=>{
    if(pad.value!==padSnapshot){
      const status=$('#aiPad .aistatus');
      status.replaceChildren(Object.assign(document.createElement('span'),{className:'err',textContent:'Your draft changed. Choose AI next line again before inserting, or copy this suggestion.'}));
      status.firstChild.setAttribute('role','alert');
      return;
    }
    const lines=pad.value.split('\n');lines.splice(padIdx+1,0,t);padIdx++;
    pad.value=lines.join('\n');padSnapshot=pad.value;pad.dispatchEvent(new Event('input'));}});
$('#padAI').addEventListener('click',()=>aiPad.run(false));
// The optional filter changes presentation only, including suggestions already
// on-screen; it never submits a new AI request or rewrites saved lyrics.
document.addEventListener('change',event=>{
  if(event.target.id!=='clean')return;
  closeSug();
  if(lastLineResult)renderLine(lastLineResult);
  aiLine.refreshClean();
  aiPad.refreshClean();
});
