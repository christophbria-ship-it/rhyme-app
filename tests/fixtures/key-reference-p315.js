// Frozen P315 key builder, independent P316 oracle.
const VOWELS=new Set("AA AE AH AO AW AY EH ER EY IH IY OW OY UH UW".split(" ")),FAM={},MANNER={};
Object.entries({STOP_V:"B D G",STOP_U:"P T K",FRIC_V:"V DH Z ZH",FRIC_U:"F TH S SH HH",NAS:"M N NG",LIQ:"L R",AFF:"CH JH",GLD:"W Y"}).forEach(([g,ps])=>ps.split(" ").forEach(p=>FAM[p]=g));
Object.entries({stop:"B D G P T K",fric:"V DH Z ZH F TH S SH HH",aff:"CH JH",nas:"M N NG",liq:"L R",gld:"W Y"}).forEach(([g,ps])=>ps.split(" ").forEach(p=>MANNER[p]=g));
function keys(ph){const raw=tail(ph),t=raw.map(strip),stressed=raw.some(p=>/[12]$/.test(p));
  return{perfect:t.join(" "),family:t.map(p=>VOWELS.has(p)?p:(FAM[p]||p)).join(" "),
    asson:(stressed?"":"u:")+t.filter(p=>VOWELS.has(p)).join(" "),conson:t.map(p=>VOWELS.has(p)?"*":p).join(" ")}}
