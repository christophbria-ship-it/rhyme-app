// Frozen P314 scorer; independent oracle for P315 regression.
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

