// Recompute the unchanged ranker from fully retained actual browser rows.
const fs=require('fs'), zlib=require('zlib'), vm=require('vm'), path=require('path');
const [baseline,candidate,output]=process.argv.slice(2);
if(!output)throw Error('Usage: node tools/audit_expression_self_rank_p368.cjs BASELINE CANDIDATE OUTPUT');
const context={window:{}};vm.createContext(context);vm.runInContext(fs.readFileSync(path.join(__dirname,'../static/rank-diversity.js'),'utf8'),context);
const {apply}=context.window.RhymeRankDiversity;
const pattern=p=>p.filter(x=>/\d/.test(x)).map(x=>x.at(-1)).join('').replaceAll('2','1');
const rank=(rows,focus)=>{
 const r=rows.slice().sort((a,b)=>Number(!a.strength)-Number(!b.strength)||Number(b.strength===100)-Number(a.strength===100)||b.score-a.score||a.word.localeCompare(b.word));
 if(focus==='End rhyme')apply(r,pattern);
 return r.map(r=>r.word);
};
const details={};
for(const format of ['primary','phone']){
 const read=(d)=>zlib.gunzipSync(fs.readFileSync(path.join(d,format+'.jsonl.gz'))).toString().trim().split('\n').map(JSON.parse);
 const before=read(baseline),after=read(candidate);
 const manifests=JSON.parse(fs.readFileSync(path.join(baseline,format+'-manifest.json')));
 let checked=0,rankChanged=0;const cases=[];
 for(let i=0;i<before.length;i++){
   const a=before[i].rows,b=after[i].rows,bs=new Set(b.map(x=>x.word));if(a.length===b.length)continue;
   const focus=manifests[i].case.options.focus, base=rank(a,focus),newRank=rank(a.filter(x=>bs.has(x.word)),focus);
   if(JSON.stringify(base)!==JSON.stringify(a.map(x=>x.word)))throw Error(format+' '+i+' baseline rank');
   if(JSON.stringify(newRank)!==JSON.stringify(b.map(x=>x.word)))throw Error(format+' '+i+' candidate rank');
   ++checked;
   if(JSON.stringify(a.filter(x=>bs.has(x.word)).map(x=>x.word))!==JSON.stringify(b.map(x=>x.word))){rankChanged++;cases.push(i)}
 }
 details[format]={cases:checked,rediversified_cases:rankChanged,indices:cases};console.log(format,details[format]);
}
fs.writeFileSync(output,JSON.stringify(details,null,2)+'\n');
