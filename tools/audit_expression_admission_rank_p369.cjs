// Reproduce actual rank order from before/after complete row evidence.
// Add only the reviewed canonical spelling; remove only the qualifying
// duplicate, then apply the unchanged ranker.
const fs=require('fs'), zlib=require('zlib'), vm=require('vm'), path=require('path');
const [before,raw,final,output]=process.argv.slice(2);
if(!output)throw Error('Usage: node tools/audit_expression_admission_rank_p369.cjs BEFORE RAW FINAL OUTPUT');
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
 const [a,b,c]=[before,raw,final].map(read);
 const manifests=JSON.parse(fs.readFileSync(path.join(before,format+'-manifest.json')));
 let checked=0;const changed=[];
 for(let i=0;i<a.length;i++){
  const x=a[i].rows,y=b[i].rows,z=c[i].rows;
  const ids=l=>l.map(r=>r.word);
  if(JSON.stringify(ids(x))===JSON.stringify(ids(y))&&JSON.stringify(ids(y))===JSON.stringify(ids(z)))continue;
  const focus=manifests[i].case.options.focus, added=y.find(r=>r.word==='question mark');
  if(!added||i!==46)throw Error(format+' unexpected case '+i);
  if(JSON.stringify(rank(x,focus))!==JSON.stringify(ids(x)))throw Error('baseline rank');
  if(JSON.stringify(rank([...x,added],focus))!==JSON.stringify(ids(y)))throw Error('admission rank');
  if(JSON.stringify(rank([...x.filter(r=>r.word!=='question-mark'),added],focus))!==JSON.stringify(ids(z)))throw Error('coalesced rank');
  ++checked;changed.push(i);
 }
 details[format]={cases:checked,indices:changed};console.log(format,details[format]);
}
fs.writeFileSync(output,JSON.stringify(details,null,2)+'\n');
