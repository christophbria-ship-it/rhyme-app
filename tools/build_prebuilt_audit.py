"""Build isolated experimental precomputed-index sites, never publish them.

Run after the ordinary static build. The output must not exist. No production
assets are modified; candidate service workers are intentionally unsupported
because the comparison uses fresh, service-worker-blocked browser contexts.
"""
import argparse
import pickle
import json
import shutil
import re
import hashlib
import base64
import gzip
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

fam={p:g for g,ps in {'STOP_V':'B D G','STOP_U':'P T K','FRIC_V':'V DH Z ZH','FRIC_U':'F TH S SH HH','NAS':'M N NG','LIQ':'L R','AFF':'CH JH','GLD':'W Y'}.items() for p in ps.split()}
def append(d,key,value):
 arr=d.setdefault(key,[])
 if not arr or arr[-1]!=value:arr.append(value)
def build(data,phone):
 names=['perfect','family','asson','conson','echo'] if phone else ['embedded','echo','perfect','family','asson','conson']
 idx={k:{} for k in names};groups={};alternate={}
 for ident,w in enumerate(data['words']):
  row=data['info'][w];eligible=row['conf']!='g2p'
  for reading in row['prons']:
   ph=reading.split();primary=secondary=weak=previous=last=-1
   for i,p in enumerate(ph):
    mark=p[-1]
    if mark=='1':primary=i
    elif mark=='2':secondary=i
    elif mark=='0':weak=i
    else:continue
    if eligible and not phone:append(idx['embedded'].setdefault(p,{}),ph[i+1] if i+1<len(ph) else None,ident)
    previous,last=last,i
   if eligible and previous>=0:append(idx['echo'],ph[previous][:-1]+' '+ph[last][:-1],ident if phone else w)
   if eligible and secondary>primary>=0:append(alternate,' '.join(re.sub(r'\d','',p) for p in ph[secondary:]),w)
   start=primary if primary>=0 else secondary if secondary>=0 else weak
   tail=ph[max(0,start):]
   sounds=[p[:-1] if p[-1] in '012' else p for p in tail]
   vowels=[p[-1] in '012' for p in tail]
   perfect=' '.join(sounds)
   family=' '.join(s if v else fam.get(s,s) for s,v in zip(sounds,vowels))
   asson=('u:' if start<0 or ph[start].endswith('0') else '')+' '.join(s for s,v in zip(sounds,vowels) if v)
   conson=' '.join('*' if v else s for s,v in zip(sounds,vowels))
   for m,k in [('perfect',perfect),('family',family),('asson',asson),('conson',conson)]:append(idx[m],k,ident)
   append(groups.setdefault(asson,{}),conson,ident)
 result={'idx':{name:[[k,list(v.items()) if name=='embedded' else v] for k,v in m.items()] for name,m in idx.items()},
         'groups':[[k,list(v.items())] for k,v in groups.items()],'alternate':list(alternate.items())}
 return result

def varint(buf,n):
 while n>=128:
  buf.append((n&127)|128);n>>=7
 buf.append(n)
def encode(ids):
 buf=bytearray();varint(buf,len(ids));last=0
 for i in ids:
  assert i>=last
  varint(buf,i-last);last=i
 return base64.b64encode(buf).decode()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    output=args.output.resolve()
    output.mkdir(parents=True,exist_ok=False)
    base=output/"baseline"
    raw=output/"prebuilt"
    compact=output/"compact"
    for dst in (base,raw,compact):
        shutil.copytree(ROOT/"site",dst)
    with open(ROOT/"data/index.pkl","rb") as handle:
        data=pickle.load(handle)
    wordids={w:i for i,w in enumerate(data["words"])}
    candidate=raw
    for phone in (False,True):
     site=candidate/('phone' if phone else '')
     prebuilt=build(data,phone)
     blob=json.dumps(prebuilt,separators=(',',':')).encode()
     f=site/'data/prebuilt.json';f.write_bytes(blob)
     print('phone' if phone else 'primary','bytes',len(blob),'gzip',len(gzip.compress(blob,mtime=0)),flush=True)
     p=site/'api-shim.js';s=p.read_text()
     marker='const '+('phoneManifest' if phone else 'manifest')+'='
     start=s.index(marker)+len(marker);end=s.index(';',start);man=json.loads(s[start:end]);man['integrity']['data/prebuilt.json']='sha256-'+base64.b64encode(hashlib.sha256(blob).digest()).decode();man['bytes']['data/prebuilt.json']=len(blob);s=s[:start]+json.dumps(man,separators=(',',':'))+s[end:]
     s=s.replace('words-\\d+|lex|themes|expressions','words-\\d+|lex|themes|expressions|prebuilt')
     old='const [parts,lx]=await Promise.all([Promise.all(shards),dictionaryFile("lex.json")]);'
     assert s.count(old)==1
     s=s.replace(old,'const [parts,lx,prebuilt]=await Promise.all([Promise.all(shards),dictionaryFile("lex.json"),dictionaryFile("prebuilt.json")]);')
     s=s.replace('info=new Map(),alternate=new Map(),suffixBuckets','info=new Map(),alternate=new Map(prebuilt.alternate),suffixBuckets',1)
     line=next(l for l in s.splitlines() if l.strip().startswith('const idx={'))
     s=s.replace(line,'''  const idx=Object.fromEntries(Object.entries(prebuilt.idx).map(([name,entries])=>[name,
        new Map(name==="embedded"?entries.map(([key,items])=>[key,new Map(items.map(([k,v])=>[k===null?undefined:k,v]))]):entries)]));''',1)
     s=s.replace('const groups=new Map(),positions=new Map(),suffixIndexes=new Map();','const groups=new Map(prebuilt.groups.map(([k,v])=>[k,new Map(v)])),positions=new Map();',1)
     st=s.index('  function bucket(map,key,id){');en=s.index('  let slices=0;',st);s=s[:st]+s[en:]
     st=s.index('      for(let reading=0;reading<pl.length;reading++){');en=s.index('\n      }\n    }\n  }',st);s=s[:st]+s[en+len('\n      }\n'):]
     s=s.replace('  suffixIndexes.clear();\n','',1)
     p.write_text(s)
    candidate=compact
    for phone in (False,True):
     old=raw/('phone' if phone else '');site=candidate/('phone' if phone else '')
     p=old/'data/prebuilt.json';o=json.loads(p.read_bytes());table=[];known={}
     def ref(values):
      if values and isinstance(values[0],str):values=[wordids[w] for w in values]
      key=tuple(values)
      if key not in known:
       known[key]=len(table);table.append(encode(key))
      return known[key]
     doc={'idx':{name:[[k,[[kk,ref(ids)] for kk,ids in v] if name=='embedded' else ref(v)] for k,v in m] for name,m in o['idx'].items()},
          'groups':[[k,[[kk,ref(ids)] for kk,ids in v]] for k,v in o['groups']],
          'alternate':[[k,ref(v)] for k,v in o['alternate']],'postings':table}
     blob=json.dumps(doc,separators=(',',':')).encode()
     (site/'data/prebuilt.json').write_bytes(blob)
     print('phone' if phone else 'primary','postings',len(table),'raw',len(blob),'gzip',len(gzip.compress(blob,mtime=0)),flush=True)
     s=(old/'api-shim.js').read_text()
     marker='const '+('phoneManifest' if phone else 'manifest')+'='
     st=s.index(marker)+len(marker);en=s.index(';',st);man=json.loads(s[st:en]);man['integrity']['data/prebuilt.json']='sha256-'+base64.b64encode(hashlib.sha256(blob).digest()).decode();man['bytes']['data/prebuilt.json']=len(blob);s=s[:st]+json.dumps(man,separators=(',',':'))+s[en:]
     s=s.replace('let maxWordLength=0;', '''function expand(ref){
        const bytes=atob(prebuilt.postings[ref]);let value=0,shift=0,index=0,last=0,output=null;
        for(let i=0;i<bytes.length;i++){
          const byte=bytes.charCodeAt(i);
          value|=(byte&127)<<shift;
          if(byte&128){shift+=7;continue}
          if(output===null)output=new Array(value);
          else{last+=value;output[index++]=last}
          value=shift=0;
        }
        if(output===null||index!==output.length||shift)throw Error("Invalid precomputed posting");
        return output;
      }
      let maxWordLength=0;''',1)
     s=s.replace('alternate=new Map(prebuilt.alternate)','alternate=new Map(prebuilt.alternate.map(([k,v])=>[k,expand(v)]))',1)
     oldidx='new Map(name==="embedded"?entries.map(([key,items])=>[key,new Map(items.map(([k,v])=>[k===null?undefined:k,v]))]):entries)'
     newidx='new Map(name==="embedded"?entries.map(([key,items])=>[key,new Map(items.map(([k,v])=>[k===null?undefined:k,expand(v)]))]):entries.map(([key,v])=>[key,expand(v)]))'
     assert oldidx in s;s=s.replace(oldidx,newidx,1)
     s=s.replace('new Map(prebuilt.groups.map(([k,v])=>[k,new Map(v)]))','new Map(prebuilt.groups.map(([k,v])=>[k,new Map(v.map(([key,ref])=>[key,expand(ref)]))]))',1)
     anchor='  if(info.size!==man.words)throw '+('' if phone else 'new ')+'Error("Dictionary word count mismatch");'
     assert anchor in s
     convert='  for(const values of alternate.values())for(let i=0;i<values.length;i++)values[i]=words[values[i]];\n'
     if not phone:convert+='  for(const values of idx.echo.values())for(let i=0;i<values.length;i++)values[i]=words[values[i]];\n'
     s=s.replace(anchor,anchor+'\n'+convert,1)
     (site/'api-shim.js').write_text(s)


if __name__=="__main__":main()
