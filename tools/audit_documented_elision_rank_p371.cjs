// Verify the complete retained result ordering against the unchanged ranker.
const fs=require('fs'), zlib=require('zlib'), vm=require('vm'), path=require('path');
const [baseline,candidate,output]=process.argv.slice(2);
if(!output)throw Error('Usage: node tools/audit_documented_elision_rank_p371.cjs BASELINE CANDIDATE OUTPUT');
const context={window:{}};vm.createContext(context);
vm.runInContext(fs.readFileSync(path.join(__dirname,'../static/rank-diversity.js'),'utf8'),context);
const {apply}=context.window.RhymeRankDiversity;
const pattern=p=>p.filter(x=>/\d/.test(x)).map(x=>x.at(-1)).join('').replaceAll('2','1');
const rank=rows=>{
 const r=rows.slice().sort((a,b)=>Number(!a.strength)-Number(!b.strength)||Number(b.strength===100)-Number(a.strength===100)||b.score-a.score||a.word.localeCompare(b.word));
 apply(r,pattern);return r.map(r=>r.word);
};
const details={};
for(const format of ['primary','phone']){
 const read=d=>zlib.gunzipSync(fs.readFileSync(path.join(d,format+'.jsonl.gz'))).toString().trim().split('\n').map(JSON.parse);
 const before=read(baseline),after=read(candidate);
 let checked=0;const indices=[];
 for(let i=0;i<before.length;i++){
  const a=before[i].rows,b=after[i].rows,as=new Set(a.map(x=>x.word));
  if(a.length===b.length)continue;
  const added=b.filter(x=>!as.has(x.word));
  if(JSON.stringify(rank(a))!==JSON.stringify(a.map(x=>x.word)))throw Error(format+' '+i+' baseline rank');
  if(JSON.stringify(rank([...a,...added]))!==JSON.stringify(b.map(x=>x.word)))throw Error(format+' '+i+' candidate rank');
  ++checked;
  if(JSON.stringify(b.filter(x=>as.has(x.word)).map(x=>x.word))!==JSON.stringify(a.map(x=>x.word)))indices.push(i);
 }
 details[format]={cases:checked,rediversified_cases:indices.length,indices};
}
fs.writeFileSync(output,JSON.stringify(details,null,2)+'\n');console.log(details);
