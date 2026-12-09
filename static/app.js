const $=s=>document.querySelector(s),q=$('#q'),sug=$('#sug'),status=$('#status'),results=$('#results');
let sugIdx=-1,sugTimer,sugSeq=0,ctrl,lastRhymes;
const soundMode=$('#soundMode');
try{soundMode.checked=localStorage.getItem('rhymer-sound-alikes')==='1'}catch(e){}
soundMode.addEventListener('change',()=>{
  try{localStorage.setItem('rhymer-sound-alikes',soundMode.checked?'1':'0')}catch(e){}
  renderSoundAlikes();
});
function renderSoundAlikes(){
  $('#soundCard')?.remove();
  if(!soundMode.checked||!lastRhymes||!window.SoundAlikes)return;
  const picks=window.SoundAlikes.suggest(lastRhymes,$('#tiers').value);
  results.insertAdjacentHTML('afterbegin',`<section id="soundCard" class="card sound-card" aria-labelledby="sound-title">
    <h2 id="sound-title" class="ptitle">Sound-alikes</h2>
    <p class="hint">Alternate and invented spellings. Read each like its source word. These do not change your rhyme results.</p>
    ${picks.length?`<ul class="sound-list">${picks.map(x=>`<li><button class="ghost sound-copy" type="button" data-sound="${esc(x.text)}" aria-label="Copy ${esc(x.text)}">${esc(x.text)}</button><span>like <b>${esc(x.source)}</b> · ${x.kind==='coined'?'coined':'alternate'}</span>${starBtn(x.text,'word')}</li>`).join('')}</ul>`:'<p class="hint">No useful spellings for this search. Try another word or loosen the rhyme filters.</p>'}
    <p id="soundFeedback" role="status" class="hint"></p></section>`);
}
results.addEventListener('click',async e=>{
  const b=e.target.closest('[data-sound]');if(!b)return;
  const out=$('#soundFeedback');try{await navigator.clipboard.writeText(b.dataset.sound);out.textContent='Copied '+b.dataset.sound}
  catch(err){out.textContent='Copy unavailable. Save it to the Word bank or select the spelling to copy it.'}
});
const esc=s=>s.replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function closeSug(){sugSeq++;clearTimeout(sugTimer);sug.hidden=true;sugIdx=-1;q.setAttribute('aria-expanded','false');q.removeAttribute('aria-activedescendant')}
q.addEventListener('input',()=>{closeSug();const v=q.value.trim();if(v)sugTimer=setTimeout(()=>loadSug(v,sugSeq),120)});
async function loadSug(v,seq){
  if(document.activeElement!==q)return;
  try{const r=await fetch('api/suggest?q='+encodeURIComponent(v));const d=await r.json();
    if(seq!==sugSeq||document.activeElement!==q||v!==q.value.trim())return;
    if(!r.ok||!Array.isArray(d.suggestions)||!d.suggestions.length){closeSug();return}
    sugIdx=-1;sug.innerHTML=d.suggestions.map((w,i)=>`<li id="word-suggestion-${i}" role="option" aria-selected="false" data-w="${esc(w)}">${esc(w)}</li>`).join('');
    sug.hidden=false;q.setAttribute('aria-expanded','true');
  }catch(e){if(seq===sugSeq)closeSug()}}
function chooseSug(li){q.value=li.dataset.w;closeSug();search()}
sug.addEventListener('mousedown',e=>{const li=e.target.closest('[role=option]');if(li){e.preventDefault();chooseSug(li)}});
sug.addEventListener('click',e=>{const li=e.target.closest('[role=option]');if(li&&!sug.hidden)chooseSug(li)});
q.addEventListener('keydown',e=>{const items=[...sug.querySelectorAll('[role=option]')];if(sug.hidden||!items.length)return;
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();
    sugIdx=sugIdx<0?(e.key==='ArrowDown'?0:items.length-1):(sugIdx+(e.key==='ArrowDown'?1:-1)+items.length)%items.length;
    items.forEach((li,i)=>li.setAttribute('aria-selected',i===sugIdx));q.setAttribute('aria-activedescendant',items[sugIdx].id);items[sugIdx].scrollIntoView({block:'nearest'})}
  else if(e.key==='Enter'&&sugIdx>=0){e.preventDefault();chooseSug(items[sugIdx])}
  else if(e.key==='Escape'){e.preventDefault();closeSug()}});
q.addEventListener('blur',()=>{sugSeq++;clearTimeout(sugTimer);const marker=sugSeq;setTimeout(()=>{if(marker===sugSeq)closeSug()},150)});
$('#f').addEventListener('submit',e=>{e.preventDefault();search()});
['#syl','#pos','#freq','#minl','#maxl','#sort','#tiers','#match'].forEach(s=>$(s).addEventListener('change',()=>q.value.trim()&&search()));
results.addEventListener('click',e=>{
  if(e.target.closest('#showSlant')&&lastRhymes){
    $('#tiers').value='all';
    render(lastRhymes);
    const heading=results.querySelector('[data-tier="slant"] h2');
    if(heading){heading.tabIndex=-1;heading.focus()}
    return
  }
  const w=e.target.closest('.w');if(w){q.value=w.dataset.w;search();scrollTo(0,0)}});
const HISTORY_KEY='rhymer-recent-searches';
function recentSearches(){
  try{const saved=JSON.parse(localStorage.getItem(HISTORY_KEY)||'[]');return Array.isArray(saved)?saved.filter(x=>typeof x==='string'&&x.length>0&&x.length<=80).slice(0,12):[]}
  catch(e){return[]}
}
function displayRecent(){
  const prior=recentSearches(), box=$('#historyList');
  box.innerHTML=prior.length?prior.map(w=>`<button type="button" class="ghost recent-word" data-history="${esc(w)}">${esc(w)}</button>`).join(''):'<p class="hint">Search for a word to start a list.</p>';
  $('#historyCount').textContent=String(prior.length);$('#historyClear').hidden=!prior.length;
}
function rememberSearch(w){
  if(!w||w.length>80)return;
  try{localStorage.setItem(HISTORY_KEY,JSON.stringify([w,...recentSearches().filter(x=>x.toLowerCase()!==w.toLowerCase())].slice(0,12)));displayRecent()}catch(e){}
}
$('#historyList').addEventListener('click',e=>{const b=e.target.closest('button[data-history]');if(b){q.value=b.dataset.history;q.focus();search()}});
$('#historyClear').addEventListener('click',()=>{try{localStorage.removeItem(HISTORY_KEY);displayRecent();$('#historyBox summary').focus()}catch(e){}});
displayRecent();
async function search(){closeSug();ctrl?.abort();lastRhymes=undefined;
  const request=new AbortController();ctrl=request;
  const w=q.value.trim();
  const dictionary=window.RhymerMeanings;
  dictionary?.lookup(w);
  if(!w){showErr('Please enter a word.');return}
  const p=themeParams(new URLSearchParams({word:w,sort:$('#sort').value,limit:'1000'}));
  [['syllables','#syl'],['pos','#pos'],['min_freq','#freq'],['min_len','#minl'],['max_len','#maxl'],['min_match','#match']].forEach(([k,s])=>{if($(s).value)p.set(k,$(s).value)});
  history.replaceState(null,'','?'+new URLSearchParams({w})+location.hash);
  if(dictionary?.headword(w)&&!/^[a-z][a-z'.-]{0,44}$/i.test(w)){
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
function render(d){
  lastRhymes=d;
  const show=$('#tiers').value,tiers=[['perfect','Perfect','Same ending sound. ×2 or more is a multi-syllable rhyme.'],['near','Near','Close consonants, same stressed vowel.'],['slant','Slant','Looser matches that share some sounds, not necessarily the ending.']].filter(t=>show==='all'||show===t[0]||(show==='close'&&t[0]!=='slant'));
  const total=tiers.reduce((a,t)=>a+(d[t[0]+'_total']||0),0);
  const mm=$('#match').value;
  let meta=`<span class="meta">${esc(d.word)}${d.pronunciations.length?' · /'+esc(d.pronunciations[0])+'/':''}${d.guessed_from?` · not in dictionary, pronunciation guessed from “${esc(d.guessed_from)}”`:''} · ${total} results in ${d.elapsed_ms} ms${mm?` · multi-syllable ×${esc(mm)}+`:''}${d.theme?` · <span class="ontheme">✦ ${d.themed_total} on theme</span>`:''}</span>`;
  const more=show==='close'&&d.slant?.length
    ? '<p><button type="button" id="showSlant" class="ghost">Show looser rhymes</button></p>' : '';
  const empty=total?'':`<div class="empty" id="empty">No ${show==='close'?'perfect or near ':''}rhymes found for “${esc(d.word)}”. ${more?'Try looser rhymes below.':'Try loosening the filters or another word.'}</div>`;
  status.dataset.state=total?'done':'empty';status.innerHTML=meta;
  const related=d.theme==='related'?'<div id="relSlot"></div>':'';
  results.innerHTML=empty+tiers.map(([k,title,desc])=>{const items=d[k];if(!items.length)return'';
    const groups={};items.forEach(it=>(groups[it.syllables]=groups[it.syllables]||[]).push(it));
    return `<section class="tier" data-tier="${k}"><h2>${title}<span class="badge b-${k}">${d[k+'_total']}</span> <small>${desc}</small></h2>`+
      Object.keys(groups).sort((a,b)=>a-b).map(s=>`<div class="group"><h3>${s} syllable${s==1?'':'s'}</h3><div class="words">`+
        groups[s].map(it=>`<span class="chip"><button type="button" class="w ${it.freq>=4?'common':it.freq<1?'rare':''}${it.conf&&it.conf!=='dict'?' gen':''}${it.themed?' on':''}${it.matched_syllables>1?' multi':''}" data-w="${esc(it.word)}" title="${esc((it.pos.join(', ')||'—')+' · zipf '+it.freq+(it.conf&&it.conf!=='dict'?' · generated pronunciation ('+it.conf+')':'')+(it.themed?' · on theme':'')+(it.matched_syllables>1?' · multi-syllable ×'+it.matched_syllables:''))}">${esc(it.word)}${it.matched_syllables>1?`<sup>×${it.matched_syllables}</sup>`:''}</button>${starBtn(it.word,'word')}</span>`).join('')+'</div></div>').join('')+'</section>'}).join('')+more+related;
  if(related)loadRelated(d.word);
  renderSoundAlikes()}
const init=new URLSearchParams(location.search).get('w');

// ---------------- tabs ----------------
const TABS=['rhymes','line','pad'];
function showTab(t){if(!TABS.includes(t))t='rhymes';TABS.forEach(x=>{const tab=$('#t-'+x),selected=x===t;$('#tab-'+x).hidden=!selected;tab.setAttribute('aria-selected',selected);tab.tabIndex=selected?0:-1});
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
async function loadThemes(){if(themesLoaded)return;
  tSel.innerHTML='<option value="related">Related to my word</option>';tSel.value='related';
  try{const r=await fetch('api/themes');const d=await r.json();THEMES=d.themes;
    tSel.innerHTML+='<optgroup label="Mood themes">'+d.themes.map(t=>`<option value="${esc(t.id)}">${esc(t.label)}</option>`).join('')+'</optgroup>';themesLoaded=true;
    fillMoods()}catch(e){}
  const saved=localStorage.getItem('rhymer-theme');if(saved&&(saved==='related'||THEMES.some(t=>t.id===saved)))tSel.value=saved}
function themeParams(p){if(tToggle.checked&&tSel.value){p.set('theme',tSel.value);if(tOnly.checked)p.set('theme_only','1')}return p}
function themeChanged(){tToggle.setAttribute('aria-checked',tToggle.checked);tSel.disabled=tOnly.disabled=!tToggle.checked;
  document.body.classList.toggle('themed',tToggle.checked&&!!tSel.value);localStorage.setItem('rhymer-theme-on',tToggle.checked?'1':'');
  if(tSel.value)localStorage.setItem('rhymer-theme',tSel.value);rerun()}
function rerun(){const t=document.body.dataset.tab;if(t==='line'){if($('#prevLine').value.trim())lineHelp()}else if(q.value.trim())search()}
tToggle.addEventListener('change',async()=>{if(tToggle.checked){await loadThemes();if(!tSel.value)tSel.value='related'}themeChanged()});
tSel.addEventListener('change',themeChanged);tOnly.addEventListener('change',themeChanged);
// ---------------- line helper ----------------
const lineStatus=$('#lineStatus'),lineOut=$('#lineOut');
const meter=l=>!l||!l.words.length?'<span class="meta">—</span>':l.words.map(w=>`<span class="mw${w.known?'':' unk'}" title="${esc(w.stress.replace(/\//g,'DUM ').replace(/u/g,'da ').trim())}"><b>${esc(w.word)}</b><i>${esc(w.stress.replace(/\//g,'●').replace(/u/g,'○'))}</i></span>`).join('');
async function lineHelp(){const prev=$('#prevLine').value.trim();if(!prev){lineStatus.dataset.state='error';lineStatus.innerHTML='<div class="err" role="alert">Write the line you want to rhyme with first.</div>';lineOut.innerHTML='';return}
  lineStatus.dataset.state='loading';lineStatus.innerHTML='<span class="spinner"></span>Counting syllables…';
  const p=themeParams(new URLSearchParams({prev,line:$('#curLine').value,limit:'60'}));
  try{const r=await fetch('api/line?'+p);const d=await r.json();if(!r.ok)throw new Error(d.error||('HTTP '+r.status));renderLine(d)}
  catch(e){lineStatus.dataset.state='error';lineStatus.innerHTML=`<div class="err" role="alert">Something went wrong: ${esc(e.message)}</div>`;lineOut.innerHTML=''}}
function renderLine(d){const all=['perfect','near','slant'].flatMap(t=>d.suggestions[t].map(x=>({...x,tier:t})));
  const need=d.needed?`needs <strong>${d.needed}</strong> more syllable${d.needed==1?'':'s'}`:'is already as long as the first line';
  lineStatus.dataset.state=all.length?'done':'empty';
  lineStatus.innerHTML=`<span class="meta">Rhyming with “${esc(d.end_word)}” · ${d.target_syllables} syllables · your line ${need}${d.needed&&!d.fits_count?' — no rhymes fit exactly, showing any length':''}</span>`;
  lineOut.innerHTML=`<div class="card meters"><div class="mrow"><span class="ml">${d.prev.syllables}</span><div class="mws">${meter(d.prev)}</div></div>
    <div class="mrow"><span class="ml">${d.line.syllables}</span><div class="mws">${meter(d.line)}</div></div></div>`+
    (all.length?['perfect','near','slant'].filter(t=>d.suggestions[t].length).map(t=>`<section class="tier" data-tier="${t}"><h2>${{perfect:'Perfect endings',near:'Near endings',slant:'Slant endings'}[t]}<span class="badge b-${t}">${d.suggestions[t].length}</span></h2><div class="words">`+
      d.suggestions[t].map(x=>`<span class="chip"><button type="button" class="w sugw${x.themed?' on':''}${x.conf!=='dict'?' gen':''}" data-w="${esc(x.word)}" title="${x.syllables} syllable${x.syllables==1?'':'s'}${x.themed?' · on theme':''}">${esc(x.word)}<sup>${x.syllables}</sup></button>${starBtn(x.word,'word')}</span>`).join('')+'</div></section>').join('')
    :`<div class="empty" id="lineEmpty">No endings found for “${esc(d.end_word)}”. Try a different word at the end of the first line.</div>`)}
lineOut.addEventListener('click',e=>{const b=e.target.closest('.sugw');if(!b)return;const c=$('#curLine');c.value=(c.value.trim()+' '+b.dataset.w).trim();c.focus();lineHelp()});
$('#lineGo').addEventListener('click',lineHelp);
['#prevLine','#curLine'].forEach(s=>$(s).addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();lineHelp()}}));
$('#lineSample').addEventListener('click',()=>{$('#prevLine').value='The waves were crashing at my feet';$('#curLine').value='My heart was skipping';lineHelp()});
// ---------------- lyrics pad ----------------
const pad=$('#pad'),padLines=$('#padLines');let padTimer,padSeq=0;
pad.value=localStorage.getItem('rhymer-pad')||'';
pad.addEventListener('input',()=>{localStorage.setItem('rhymer-pad',pad.value);$('#padSaved').textContent='Saved';clearTimeout(padTimer);padTimer=setTimeout(padAnalyze,180)});
const LCOL=['#7A3E1D','#2F6B5E','#6B4C9A','#9A3B52','#3E6A9A','#8A6A1F','#4F7A2E','#A0522D'];
function padPlanValue(){const raw=($('#padPlan').value||'').trim();if(!raw||raw.toLowerCase()==='free')return{plan:'',note:''};
  const plan=raw.toUpperCase();if(!/^[A-H]{2,8}$/.test(plan))return{plan:'',note:'Target scheme should be 2–8 letters, A through H.'};return{plan,note:''}}
async function padAnalyze(){const seq=++padSeq,text=pad.value;const{plan,note}=padPlanValue();
  try{const body={text};if(plan)body.plan=plan;
    const r=await fetch('api/analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const d=await r.json();
    if(seq!==padSeq)return;if(!r.ok)throw new Error(d.error);
    padLines.innerHTML=d.lines.map((l,i)=>{
      if(l.section)return `<li class="sec" data-n="${i+1}"><span class="stag">[${esc(l.section)}]</span></li>`;
      if(!l.words.length)return '<li class="blank"></li>';
      const tip=l.plan==='hit'?'matches the target scheme':l.plan==='miss'?'does not match the target scheme':l.plan==='need'?'still needs a rhyme':(l.match?l.match+' rhyme':'new rhyme sound');
      return `<li data-n="${i+1}"><span class="syl" title="syllables">${l.syllables}</span><span class="let${l.match?' m-'+l.match:''}${l.plan?' plan-'+l.plan:''}" style="--c:${LCOL[(l.letter.charCodeAt(0)-65)%LCOL.length]}" title="${esc(tip)}">${l.letter}</span><button type="button" class="endw" data-w="${esc(l.end)}">${esc(l.end)}</button>${starBtn(l.end,'word')}</li>`}).join('');
    const internal=d.lines.flatMap((l,i)=>(l.internal||[]).map(x=>({...x,line:i+1})));
    $('#internalCount').textContent=String(internal.length);
    $('#internalList').innerHTML=internal.length?internal.slice(0,120).map(x=>`<li><span class="internal-line">Line ${x.line}</span> <strong>${esc(x.left)} / ${esc(x.right)}</strong> <span>${x.tier==='perfect'?'Perfect':'Near'}</span></li>`).join('')+(internal.length>120?'<li>Showing the first 120 pairs.</li>':''):'<li>No internal rhymes found yet.</li>';
    const words=d.lines.reduce((a,l)=>a+l.words.length,0);
    const notes=[note,...(d.plan_notes||[])].filter(Boolean).map(n=>`<span class="pnote">${esc(n)}</span>`).join('');
    $('#padStats').innerHTML=d.total_lines?`<span id="scheme">Scheme <b>${esc(d.scheme)}</b></span>${d.plan?` · Plan <b>${esc(d.plan)}</b>`:''} · ${d.total_lines} line${d.total_lines==1?'':'s'} · ${words} words · ${d.total_syllables} syllables · <span id="density" title="Rhyme density: average length (in vowels) of the longest rhyme each word makes with the 15 words before it. Typical pop lyrics ≈ 0.7–0.9; dense rap 1.1+">Rhyme density <b>${d.rhyme_density.toFixed(2)}</b></span>${notes}`:(note?`<span class="pnote">${esc(note)}</span>`:'Your verse analysis will appear here.');
  }catch(e){if(seq===padSeq){$('#internalCount').textContent='0';$('#internalList').replaceChildren();$('#padStats').innerHTML=`<div class="err" role="alert">Couldn't analyse lyrics: ${esc(e.message)}</div>`}}}
padLines.addEventListener('click',e=>{const b=e.target.closest('.endw');if(!b)return;q.value=b.dataset.w;location.hash='#rhymes';search()});
$('#padClear').addEventListener('click',()=>{if(!pad.value||confirm('Clear the lyrics pad?')){pad.value='';localStorage.removeItem('rhymer-pad');padAnalyze()}});
function copyPad(label){const text=pad.value;const done=()=>{$('#padSaved').textContent=label};
  navigator.clipboard.writeText(text).then(done).catch(()=>{pad.select();document.execCommand('copy');done()})}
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
const savedPlan=localStorage.getItem('rhymer-plan');if(savedPlan)$('#padPlan').value=savedPlan;
$('#padPlan').addEventListener('input',()=>{localStorage.setItem('rhymer-plan',$('#padPlan').value);clearTimeout(padTimer);padTimer=setTimeout(padAnalyze,180)});
// ---------------- word bank (separate from rhymer-pad) ----------------
const BANK_KEY='rhymer-bank';
let bankSet=new Set();
function bankRead(){try{const a=JSON.parse(localStorage.getItem(BANK_KEY)||'[]');return Array.isArray(a)?a.filter(x=>x&&typeof x.text==='string'&&x.text&&x.text.length<=200).slice(0,200):[]}catch(e){return []}}
function bankHas(text){return bankSet.has(String(text||'').toLowerCase())}
function renderBank(){const a=bankRead();bankSet=new Set(a.map(x=>x.text.toLowerCase()));
  const html=a.length?a.map(x=>`<span class="bankitem"><span class="banktxt">${esc(x.text)}</span><button type="button" class="ghost bcopy" data-copy="${esc(x.text)}">Copy</button><button type="button" class="ghost bins" data-insert="${esc(x.text)}" data-kind="${esc(x.kind||'word')}">Insert</button><button type="button" class="star on" data-save="${esc(x.text)}" data-kind="${esc(x.kind||'word')}" aria-pressed="true" aria-label="Remove from word bank">★</button></span>`).join(''):'<p class="hint">Nothing saved yet. Tap ★ on a rhyme, phrase, or line.</p>';
  ['#bankList','#padBank'].forEach(id=>{const n=$(id);if(n)n.innerHTML=html});
  const n=a.length;const c=$('#bankCount');if(c)c.textContent=String(n);const c2=$('#padBankCount');if(c2)c2.textContent=String(n);
  document.querySelectorAll('.star[data-save]').forEach(s=>{const on=bankHas(s.dataset.save);s.classList.toggle('on',on);s.setAttribute('aria-pressed',on?'true':'false');s.setAttribute('aria-label',on?'Remove from word bank':'Save to word bank')})}
function bankWrite(a){localStorage.setItem(BANK_KEY,JSON.stringify(a.slice(0,200)));renderBank()}
function bankToggle(text,kind){text=String(text||'').trim().slice(0,200);if(!text)return;const a=bankRead();const i=a.findIndex(x=>x.text.toLowerCase()===text.toLowerCase());
  if(i>=0)a.splice(i,1);else a.unshift({text,kind:kind||'word'});bankWrite(a)}
function starBtn(text,kind){const on=bankHas(text);return `<button type="button" class="star${on?' on':''}" data-save="${esc(text)}" data-kind="${kind||'word'}" aria-pressed="${on}" aria-label="${on?'Remove from word bank':'Save to word bank'}">★</button>`}
function insertIntoPad(text,kind){const el=pad;const i=el.selectionStart??el.value.length,j=el.selectionEnd??i;const before=el.value.slice(0,i),after=el.value.slice(j);let chunk;
  if(kind==='word'){const L=before&&!/\s$/.test(before)?' ':'';const R=after&&!/^\s/.test(after)?' ':'';chunk=L+text+R}
  else{const lead=before&&!before.endsWith('\n')?'\n':'';const trail=after===''||after.startsWith('\n')?'':'\n';chunk=lead+text+trail}
  el.value=before+chunk+after;const pos=(before+chunk).length;el.focus();try{el.setSelectionRange(pos,pos)}catch(e){}
  el.dispatchEvent(new Event('input'));if(location.hash!=='#pad')location.hash='#pad'}
document.addEventListener('click',e=>{const s=e.target.closest('.star');if(!s)return;e.preventDefault();e.stopPropagation();bankToggle(s.dataset.save,s.dataset.kind)},true);
document.addEventListener('click',e=>{const b=e.target.closest('.bins');if(!b)return;e.preventDefault();insertIntoPad(b.dataset.insert,b.dataset.kind||'word')});
document.addEventListener('click',e=>{const b=e.target.closest('.bcopy');if(!b)return;e.preventDefault();
  navigator.clipboard.writeText(b.dataset.copy).then(()=>{b.textContent='Copied'}).catch(()=>{});setTimeout(()=>{b.textContent='Copy'},900)});
renderBank();
// restore theme toggle + initial tab
(async()=>{const on=localStorage.getItem('rhymer-theme-on');await loadThemes();  // default: off; preserve a saved choice
  if(on==='1'){tToggle.checked=true;tToggle.setAttribute('aria-checked','true');tSel.disabled=tOnly.disabled=false;document.body.classList.toggle('themed',!!tSel.value)}
  showTab(location.hash.slice(1));if(init){q.value=init;search()}})();

// ---------------- related rhymes card ("Related to my word") + AI brainstorm ----------------
const TIERNAME={perfect:'perfect',near:'near',slant:'slant',assonant:'vowel match'};
const AI_V='6f';const AI_BASE=window.RHYMER_AI_BASE||(window.RHYMER_AI_URL?window.RHYMER_AI_URL.replace(/lines$/,''):'api/ai/');
const GROUPS=[['perfect','Perfect & near','Same ending sound'],['multi','Multi-syllable','Longer words and multi-syllable matches'],['slant','Slant & vowel','Shared vowel, close consonants'],['phrase','Phrases','Multi-word & compound rhymes — tap to copy']];
const bsOn=()=>localStorage.getItem('rhymer-bs')==='1';
function lsGet(k,maxAge){try{const v=JSON.parse(localStorage.getItem(k));if(v&&Date.now()-v.t<maxAge)return v.d}catch(e){}return null}
function lsSet(k,d){try{localStorage.setItem(k,JSON.stringify({t:Date.now(),d}))}catch(e){try{Object.keys(localStorage).filter(x=>x.startsWith('rhymer-c:')).slice(0,50).forEach(x=>localStorage.removeItem(x))}catch(_){}}}
async function aiGet(kind,body,timeout=30000){const privateLine=kind==='lines',key=privateLine?null:'rhymer-c:'+AI_V+kind+':'+JSON.stringify(body),hit=key&&lsGet(key,30*864e5);if(hit)return{...hit,cached:true};
  if(navigator.onLine===false)throw new Error('offline');const ac=new AbortController(),to=setTimeout(()=>ac.abort(),timeout);
  try{const q=JSON.stringify(body);const r=!privateLine&&AI_BASE.startsWith('http')&&q.length<6000?await fetch(AI_BASE+kind+'?v='+AI_V+'&q='+encodeURIComponent(q),{signal:ac.signal}):
      await fetch(AI_BASE+kind,{method:'POST',headers:{'Content-Type':'application/json'},body:q,signal:ac.signal,cache:privateLine?'no-store':'default'});
    let d;try{d=await r.json()}catch(e){d={}}if(!r.ok)throw new Error(d.error||('HTTP '+r.status));if(key)lsSet(key,d);return d}
  catch(e){throw e.name==='AbortError'?new Error('timed out'):e}finally{clearTimeout(to)}}
function chip(x,ai){const t=x.tier,sym=t==='perfect'?'●':t==='near'?'◐':'○';
  return `<span class="chip"><span class="w rel t-${t}${x.conf&&x.conf!=='dict'?' gen':''}${ai?' ai':''}" data-w="${esc(x.word)}" title="${esc(TIERNAME[t]+(x.assoc!=null?' · association '+x.assoc:'')+(x.matched>1?' · '+x.matched+' syllables match':'')+(ai?' · AI brainstorm, verified':''))}">${esc(x.word)}<sup>${ai?'✨':sym}${x.matched>1?'×'+x.matched:''}</sup></span>${starBtn(x.word,'word')}</span>`}
function phraseBtn(p,ai){return `<span class="chip"><button type="button" class="phrase t-${p.tier}${ai?' ai':''}" data-copy="${esc(p.text)}" title="${esc(TIERNAME[p.tier]+(p.source?' · '+({ai:'lyric bank',wikt:'idiom',cn:'ConceptNet',combo:'word combo'}[p.source]||p.source):'')+(ai?' · AI brainstorm, verified':''))}">${esc(p.text)}${ai?' ✨':''}</button>${starBtn(p.text,'phrase')}</span>`}
const REL_CAP={perfect:30,multi:24,slant:30,phrase:16},relOpen=new Set();
function renderRel(slot,d,bs){const g={perfect:[],multi:[],slant:[],phrase:[]},seen=new Set();
  const show=$('#tiers').value,only=tOnly.checked;
  const include=t=>!only||(t!=='assonant'&&(show===t||show==='all'||(show==='close'&&(t==='perfect'||t==='near'))));
  d.related.filter(x=>include(x.tier)).forEach(x=>{g[x.group].push(chip(x,false));seen.add(x.word)});
  d.phrases.filter(p=>include(p.tier)).forEach(p=>{g.phrase.push(phraseBtn(p,false));seen.add(p.text)});
  let added=0;const ai={};if(!only&&bs&&bs.items)bs.items.forEach(x=>{if(seen.has(x.text)||!include(x.tier))return;seen.add(x.text);added++;
    const k=x.group==='phrase'?'phrase':x.group;(ai[k]=ai[k]||[]).push(k==='phrase'?phraseBtn({text:x.text,tier:x.tier},true):chip({word:x.text,tier:x.tier,matched:x.matched},true))});
  for(const k in ai)g[k].splice(Math.min(10,g[k].length),0,...ai[k]);
  const words=only?[]:(d.associations||[]).filter(w=>!seen.has(w));
  const total=Object.values(g).reduce((a,x)=>a+x.length,0);
  const bsState=only?'paused':!bsOn()?'off':bs===undefined?'loading':bs&&bs.error?'error':bs?'done':'off';
  slot.innerHTML=`<section class="card relcard" id="relCard" data-bs="${bsState}"><div class="relhead"><h2 class="ptitle">Related to “${esc(d.word)}” <span class="badge b-perfect" id="relTotal">${total}</span></h2>
    <label class="chk bschk"><input type="checkbox" id="bsToggle"${bsOn()?' checked':''}${only?' disabled aria-describedby="bsPaused"':''}> ✨ Cloud brainstorm</label></div>
    ${only?'<p id="bsPaused" class="hint">Cloud brainstorm is paused in Rhymes only so every result stays on theme.</p>':''}
    ${words.length?`<div class="relgroup theme-words"><h3 class="subh">Related words <span class="cnt">${words.length}</span></h3><p class="hint">Connected by meaning, not necessarily by sound.</p><div class="words">${words.map(w=>`<span class="chip"><button type="button" class="w" data-w="${esc(w)}">${esc(w)}</button>${starBtn(w,'word')}</span>`).join('')}</div></div>`:''}
    <p class="hint">Rhymes connected to your word's meaning, strongest first · ● perfect ◐ near ○ slant/vowel · ×2 = multi-syllable match${bsState==='done'?` · <span class="bsnote">✨ ${added} more from AI${bs.model?' ('+esc(bs.model.split('/').pop())+')':''}, verified by the rhyme engine</span>`:bsState==='loading'?' · <span class="bsnote"><span class="spinner"></span>AI brainstorming…</span>':bsState==='error'?` · <span class="bsnote">AI brainstorm unavailable (${esc(bs.error)})</span>`:''}</p>
    ${only&&!total?'<p class="hint">No related rhymes match these filters. Turn off Rhymes only to explore related words.</p>':''}
    ${GROUPS.map(([k,t,desc])=>{const n=g[k].length,cap=REL_CAP[k];if(!n)return'';const open=relOpen.has(k);
      return `<div class="relgroup${open?' open':''}" data-group="${k}"><h3 class="subh">${t} <span class="cnt">${n}</span> <small>${desc}</small></h3><div class="words${k==='phrase'?' phrases':''}">${g[k].map((h,i)=>i<cap?h:h.replace(/^<(span|button) class="/,'<$1 class="xtra ')).join('')}</div>${n>cap?`<button type="button" class="ghost relmore" data-g="${k}" aria-expanded="${open}">${open?'Show fewer':`Show all ${n}`}</button>`:''}</div>`}).join('')}</section>`;
  slot.querySelectorAll('.relmore').forEach(b=>b.addEventListener('click',()=>{const k=b.dataset.g,grp=b.parentElement,o=!grp.classList.contains('open');
    grp.classList.toggle('open',o);o?relOpen.add(k):relOpen.delete(k);b.setAttribute('aria-expanded',o);b.textContent=o?'Show fewer':`Show all ${g[k].length}`}));
  slot.querySelector('#bsToggle').addEventListener('change',e=>{localStorage.setItem('rhymer-bs',e.target.checked?'1':'0');loadRelated(d.word)})}
async function brainstorm(word){
  const d=await aiGet('brainstorm',{word},40000);
  const items=[...new Set(['perfect','multi','slant','phrases'].flatMap(k=>Array.isArray(d[k])?d[k]:[]).filter(s=>typeof s==='string'&&s&&s.length<=60))].slice(0,200);
  const r=await fetch('api/verify',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({word,items})});const v=await r.json();if(!r.ok)throw new Error(v.error||r.status);
  return{items:v.items,model:d.model,proposed:items.length}}
async function loadRelated(word){const slot=$('#relSlot');if(!slot)return;
  slot.innerHTML='<div class="card relcard"><div class="skel" style="width:60%"></div></div>';
  try{const r=await fetch('api/related?'+new URLSearchParams({word,limit:'300',phrases:'120'}));const d=await r.json();if(!r.ok)throw new Error(d.error||r.status);
    if($('#q').value.trim().toLowerCase()!==d.word||$('#relSlot')!==slot)return;
    if(!d.in_vocab||!(d.associations?.length||d.related.length||d.phrases.length)){slot.innerHTML=`<div class="card relcard" id="relCard"><h2 class="ptitle">Related to “${esc(d.word)}”</h2><p class="hint">No associations for this word yet.</p></div>`;return}
    const on=!tOnly.checked&&bsOn()&&navigator.onLine!==false;renderRel(slot,d,on?undefined:null);
    if(on){let bs;try{bs=await brainstorm(d.word)}catch(e){bs={error:e.message}}
      if($('#q').value.trim().toLowerCase()===d.word&&$('#relSlot')===slot)renderRel(slot,d,bs)}}
  catch(e){slot.innerHTML=`<div class="card relcard"><div class="err" role="alert">Related words unavailable: ${esc(e.message)}</div></div>`}}
async function copyText(t,btn){try{await navigator.clipboard.writeText(t)}catch(e){const ta=document.createElement('textarea');ta.value=t;document.body.appendChild(ta);ta.select();document.execCommand('copy');ta.remove()}
  if(btn){const o=btn.textContent;btn.classList.add('copied');btn.dataset.label=o;btn.textContent='Copied ✓';setTimeout(()=>{btn.textContent=btn.dataset.label;btn.classList.remove('copied')},1200)}}
document.addEventListener('click',e=>{const b=e.target.closest('.phrase');if(b){e.stopPropagation();copyText(b.dataset.copy,b)}},true);

// ---------------- AI line writer (Cloudflare Worker): many candidates, scored by the rhyme engine, best 8 shown ----------------
const MOODS=[['any','Any mood'],['related','Related to the line'],['hopeful','Hopeful'],['dark','Dark'],['nostalgic','Nostalgic'],['angry','Angry'],['dreamy','Dreamy']];
const RHYME_HINT=w=>/^[a-z]{3,}$/.test(w);
function fillMoods(){document.querySelectorAll('.aimood').forEach(s=>{const v=s.value;s.innerHTML=MOODS.map(([v,l])=>`<option value="${v}">${l}</option>`).join('')+
  (THEMES.length?'<optgroup label="Themes">'+THEMES.map(t=>`<option value="${esc(t.id)}">${esc(t.label)}</option>`).join('')+'</optgroup>':'');if(v)s.value=v})}
const scoreCls=s=>s>=80?'hi':s>=60?'mid':'lo';
function makeAI(box,{getInput,onInsert}){
  box.innerHTML=`<div class="card"><div class="aihead"><h2 class="ptitle">✨ AI lines</h2><label class="chk">Mood <select class="aimood" aria-label="Mood"></select></label></div>
    <p class="hint aisrc"></p><div class="aistatus" aria-live="polite"></div><ol class="ailist"></ol>
    <div class="row"><button type="button" class="ghost aimore" hidden>More lines</button></div></div>`;
  fillMoods();const st=box.querySelector('.aistatus'),list=box.querySelector('.ailist'),more=box.querySelector('.aimore'),mood=box.querySelector('.aimood');
  let pool=[],shownTexts=new Set(),cur=null,busy=false,seed=0,hintsCache=null,stats={cands:0,model:''};
  async function hints(line,m){const p=new URLSearchParams({prev:line,line:'',limit:'40'});if(m==='related'||THEMES.some(t=>t.id===m))p.set('theme',m);
    const r=await fetch('api/line?'+p);const d=await r.json();if(!r.ok)throw new Error(d.error||r.status);
    // hints: perfect rhymes first (related to the line's meaning, then the most common), near rhymes only to fill up
    let rel=[];try{const rr=await fetch('api/related?'+new URLSearchParams({word:d.end_word,limit:'120',phrases:'0'}));if(rr.ok){const j=await rr.json();
      rel=j.related.filter(x=>x.group!=='slant'&&x.freq>=3.8&&x.pos.length&&RHYME_HINT(x.word))}}catch(e){}
    const H=[],addH=w=>{if(H.length<10&&!H.includes(w)&&w!==d.end_word)H.push(w)};
    rel.filter(x=>x.tier==='perfect').slice(0,7).forEach(x=>addH(x.word));
    d.suggestions.perfect.filter(x=>x.freq>=4.2&&x.pos.length&&RHYME_HINT(x.word)).sort((a,b)=>b.freq-a.freq).slice(0,12).forEach(x=>{if(H.length<8)addH(x.word)});
    rel.forEach(x=>addH(x.word));d.hintWords=H;
    d.rhythm=(d.prev.words||[]).map(w=>[...w.stress].map(c=>c==='/'?'DUM':'da').join('-')).join(' ');return d}
  function fallback(msg,h){box.dataset.state='fallback';more.hidden=true;
    const ends=h?['perfect','near'].flatMap(t=>h.suggestions[t]).slice(0,24):[];
    st.innerHTML=`<div class="note">AI unavailable (${esc(msg)}) — showing offline rhyme suggestions instead.</div>`+
      (ends.length?`<div class="words fb">${ends.map(x=>`<button type="button" class="w fbw" data-copy="${esc(x.word)}">${esc(x.word)}<sup>${x.syllables}</sup></button>`).join('')}</div>`:'')}
  function row(x){const det=[x.multi?`×${x.multi+1} multi`:'',x.internal?`${x.internal} internal`:''].filter(Boolean);
    return `<li class="ail t-${x.tier}"><span class="sc s-${scoreCls(x.score)}" title="Line score: end-rhyme strength, multi-syllable match, internal rhymes, syllable fit, freshness${x.sense!=null?', editor sense '+x.sense+'/10':''}">${x.score}</span><span class="tb t-${x.tier}">${x.tier==='assonant'?'vowel':x.tier}</span>${det.map(t=>`<span class="tb tx">${t}</span>`).join('')}<span class="txt">${esc(x.text)}</span><span class="syl" title="syllables">${x.syllables} syl</span>
      <button type="button" class="ghost cp" data-copy="${esc(x.text)}" aria-label="Copy line">Copy</button>${starBtn(x.text,'line')}${onInsert?`<button type="button" class="ghost ins" data-t="${esc(x.text)}">Insert</button>`:''}</li>`}
  const senseOf=new Map();
  async function rank(line,lines){lines=lines.slice(0,40).map(s=>String(s).slice(0,200));const body={line,lines,keep:40};
    if(lines.some(t=>senseOf.has(t)))body.sense=lines.map(t=>senseOf.has(t)?senseOf.get(t):6);
    const rr=await fetch('api/rank_lines',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    if(!rr.ok)return lines.map(t=>({text:t,tier:'none',syllables:0,score:0,multi:0,internal:0}));return(await rr.json()).lines}
  function showNext(){const fresh=pool.filter(x=>!shownTexts.has(x.text)&&x.tier!=='none'&&x.score>=40).slice(0,8);fresh.forEach(x=>shownTexts.add(x.text));
    list.insertAdjacentHTML('beforeend',fresh.map(row).join(''));return fresh.length}
  async function run(isMore){if(busy)return;const inp=getInput();if(!inp||!inp.line.trim()){box.hidden=false;box.dataset.state='error';st.innerHTML='<div class="err" role="alert">Write a lyric line first.</div>';return}
    busy=true;box.hidden=false;const line=inp.line.trim().slice(0,200);
    if(!isMore||!cur||cur.line!==inp.line||cur.mood!==mood.value){pool=[];shownTexts=new Set();list.innerHTML='';seed=0;hintsCache=null;stats={cands:0,model:''}}cur={...inp,mood:mood.value};
    box.querySelector('.aisrc').innerHTML=`Next lines for “${esc(line)}”`;box.dataset.state='loading';more.hidden=true;
    if(isMore&&showNext()>=8){box.dataset.state='done';status();busy=false;return}
    st.innerHTML=`<span class="spinner"></span>Writing ${isMore?'more ':''}lines and checking every rhyme…`;let h=hintsCache;
    try{if(!h)h=hintsCache=await hints(line,mood.value)}catch(e){}
    try{const body={line,mood:mood.value,count:24};if(seed)body.seed=seed;if(pool.length)body.exclude=pool.map(x=>x.text).slice(-60);
      if(h){body.syllables=Math.max(1,Math.min(40,h.target_syllables||1));if(/^[a-z][a-z'\-]{0,23}$/.test(h.end_word))body.end_word=h.end_word;
        if(h.hintWords.length)body.rhymes=h.hintWords;if(h.rhythm&&/^[A-Za-z \-]{1,160}$/.test(h.rhythm))body.rhythm=h.rhythm;
        if(h.echo&&h.echo.words&&h.echo.words.length)body.echo={word:h.echo.word,words:h.echo.words.slice(0,12)}}
      if(inp.context)body.context=inp.context.slice(-600);
      const d=await aiGet('lines',body,45000);seed++;
      if(!Array.isArray(d.lines)||!d.lines.length)throw new Error('no lines returned');
      if(Array.isArray(d.sense)&&d.sense.length===d.lines.length)d.lines.forEach((t,k)=>{const v=+d.sense[k];if(v>=0&&v<=10)senseOf.set(String(t).slice(0,200),v)});
      stats.cands+=d.lines.length;stats.model=d.model||stats.model;
      const known=new Set(pool.map(x=>x.text.toLowerCase()));const add=d.lines.filter(t=>!known.has(String(t).toLowerCase()));
      const ranked=await rank(line,[...pool.filter(x=>!shownTexts.has(x.text)).map(x=>x.text),...add].slice(0,40));
      pool=[...pool.filter(x=>shownTexts.has(x.text)),...ranked];
      const n=showNext();if(!n&&!list.children.length)throw new Error('no strong rhymes this time — try again');
      box.dataset.state='done';status()}
    catch(e){if(list.children.length){box.dataset.state='done';status(' · couldn’t get more: '+e.message)}else fallback(e.message,h)}finally{busy=false}}
  function status(extra=''){const s=[...list.querySelectorAll('.sc')].map(x=>+x.textContent),avg=s.length?Math.round(s.reduce((a,b)=>a+b,0)/s.length):0;
    st.innerHTML=`<span class="meta">Best ${list.children.length} of ${stats.cands} AI candidates · scored by the rhyme engine (avg ${avg}/100)${stats.model?' · '+esc(stats.model.split('/').pop()):''}${esc(extra)}</span>`;more.hidden=false}
  more.addEventListener('click',()=>run(true));mood.addEventListener('change',()=>{if(cur)run(false)});
  box.addEventListener('click',e=>{const c=e.target.closest('.cp,.fbw');if(c)copyText(c.dataset.copy,c.classList.contains('cp')?c:null);const i=e.target.closest('.ins');if(i&&onInsert)onInsert(i.dataset.t)});
  return{run}}
const aiLine=makeAI($('#aiLine'),{getInput:()=>({line:$('#prevLine').value})});
$('#aiGo').addEventListener('click',()=>aiLine.run(false));
function padCurrent(){const lines=pad.value.split('\n');let idx=pad.value.slice(0,pad.selectionStart).split('\n').length-1;
  if(document.activeElement!==pad&&pad.selectionStart===0)idx=lines.length-1;
  while(idx>0&&!lines[idx].trim())idx--;return{lines,idx}}
let padIdx=0;
const aiPad=makeAI($('#aiPad'),{getInput:()=>{const{lines,idx}=padCurrent();padIdx=idx;
    return{line:lines[idx]||'',context:lines.slice(Math.max(0,idx-4),idx).filter(l=>l.trim()).join('\n')}},
  onInsert:t=>{const lines=pad.value.split('\n');lines.splice(padIdx+1,0,t);padIdx++;pad.value=lines.join('\n');pad.dispatchEvent(new Event('input'))}});
$('#padAI').addEventListener('click',()=>aiPad.run(false));
