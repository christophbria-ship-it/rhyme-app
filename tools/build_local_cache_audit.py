"""Build temporary derived-cache startup candidates from exact P271 postings.

Neither variant is a deployment artifact. Use only an isolated new directory.
The prebuilt data must be generated from the same current static site; the
browser verifies the pinned canonical bytes before storing/reusing any cache.
"""
import argparse
from pathlib import Path
import json,hashlib,shutil,base64

ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prebuilt",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    output=args.output.resolve()
    output.mkdir(parents=True,exist_ok=False)
    base=output/"baseline"
    out=output/"cached"
    new=output/"chunked"
    for path in (base,out):
        shutil.copytree(ROOT/"site",path)
    for phone in (False,True):
     scope='phone/' if phone else ''
     p=out/scope/'api-shim.js';s=p.read_text()
     raw=json.dumps(json.loads((args.prebuilt/scope/'data/prebuilt.json').read_text()),ensure_ascii=False,separators=(',',':')).encode()
     sha=hashlib.sha256(raw).hexdigest()
     print(scope or 'primary','canonical bytes',len(raw),'sha',sha,flush=True)
     code=f"""
    // Experimental, isolated local cache; no shipped posting file.
    const derivedExpected="{sha}",derivedBytes={len(raw)};
    const derivedName="p272-{'phone' if phone else 'primary'}-"+derivedExpected;
    const derivedURL=new URL("data/__derived_search_cache__",document.baseURI).href;
    async function derivedHash(buffer){{
      const digest=await crypto.subtle.digest("SHA-256",buffer);
      return [...new Uint8Array(digest)].map(n=>n.toString(16).padStart(2,"0")).join("");
    }}
    async function readDerivedIndex(){{
      performance.mark('derived-cache-read-start');
      window.p272CacheStatus="miss";
      let cache;
      try{{
        if(!window.caches||!window.DecompressionStream||!await caches.has(derivedName))return null;
        cache=await caches.open(derivedName);
        const response=await cache.match(derivedURL);
        if(!response)return null;
        const reader=response.body.pipeThrough(new DecompressionStream("gzip")).getReader();
        const bytes=new Uint8Array(derivedBytes);let offset=0;
        while(true){{
          const {{value,done}}=await reader.read();
          if(done)break;
          if(offset+value.length>bytes.length){{await reader.cancel();throw Error("Derived index exceeds expected size")}}
          bytes.set(value,offset);offset+=value.length;
        }}
        if(offset!==bytes.length||await derivedHash(bytes)!==derivedExpected)throw Error("Derived index integrity mismatch");
        const parsed=JSON.parse(new TextDecoder().decode(bytes));
        window.p272CacheStatus="hit";return parsed;
      }}catch(error){{
        window.p272CacheStatus="invalid";
        try{{if(cache)await cache.delete(derivedURL)}}catch(ignored){{window.deviceHealth?.log("Derived cache eviction",ignored)}}
        window.deviceHealth?.log("Derived local search index",error);return null;
      }}finally{{performance.mark('derived-cache-read-end');}}
    }}
    async function saveDerivedIndex(idx,groups,alternate){{
      const start=performance.now();
      const payload={{idx:Object.fromEntries(Object.entries(idx).map(([name,map])=>[name,[...map].map(([k,v])=>[k,v instanceof Map?[...v]:v])])),
        groups:[...groups].map(([k,v])=>[k,[...v]]),alternate:[...alternate]}};
      const bytes=new TextEncoder().encode(JSON.stringify(payload));
      const hash=await derivedHash(bytes);
      if(hash!==derivedExpected||bytes.length!==derivedBytes)throw Error("Derived index mismatch "+hash+" "+bytes.length);
      const packed=await new Response(new Blob([bytes]).stream().pipeThrough(new CompressionStream("gzip"))).arrayBuffer();
      const cache=await caches.open(derivedName);
      await cache.put(derivedURL,new Response(packed,{{headers:{{"Content-Type":"application/gzip"}}}}));
      return {{stored:true,rawBytes:bytes.length,compressedBytes:packed.byteLength,ms:performance.now()-start,hash}};
    }}
    window.p272CacheDetails={{name:derivedName,url:derivedURL,expected:derivedExpected}};
    """
     anchor='async function buildDictionary(){'
     assert s.count(anchor)==1
     s=s.replace(anchor,code+anchor,1)
     s=s.replace('const [parts,lx]=await Promise.all([Promise.all(shards),dictionaryFile("lex.json")]);','const [parts,lx,cached]=await Promise.all([Promise.all(shards),dictionaryFile("lex.json"),readDerivedIndex()]);',1)
     s=s.replace('info=new Map(),alternate=new Map(),suffixBuckets','info=new Map(),alternate=new Map(cached?.alternate||[]),suffixBuckets',1)
     line=next(l for l in s.splitlines() if l.strip().startswith('const idx={'))
     fallback=line.strip().removeprefix('const idx=').removesuffix(';')
     s=s.replace(line,'''  const idx=cached?Object.fromEntries(Object.entries(cached.idx).map(([name,entries])=>[name,
        new Map(name==="embedded"?entries.map(([key,items])=>[key,new Map(items.map(([k,v])=>[k===null?undefined:k,v]))]):entries)])):'''+fallback+';',1)
     s=s.replace('const groups=new Map(),positions=new Map(),suffixIndexes=new Map();','const groups=new Map(cached?cached.groups.map(([k,v])=>[k,new Map(v)]):[]),positions=new Map(),suffixIndexes=new Map();',1)
     s=s.replace('for(let reading=0;reading<pl.length;reading++){','if(!cached) for(let reading=0;reading<pl.length;reading++){',1)
     anchor=next(l for l in s.splitlines() if l.startswith('  W={words,maxWordLength'))
     s=s.replace(anchor,anchor+'\n  window.p272PrepareIndex=()=>saveDerivedIndex(idx,groups,alternate);',1)
     p.write_text(s)
    # Fresh isolated origins; re-pin the modified script in each test worker.
    for scope in ("","phone/"):
        site=out/scope
        sw=site/"sw.js"
        s=sw.read_text()
        marker="const WORD_INTEGRITY = "
        start=s.index(marker)+len(marker)
        end=s.index(";",start)
        values=json.loads(s[start:end])
        values["api-shim.js"]="sha256-"+base64.b64encode(hashlib.sha256((site/"api-shim.js").read_bytes()).digest()).decode()
        sw.write_text(s[:start]+json.dumps(values)+s[end:])
    old=out
    shutil.copytree(old,new)
    for phone in (False,True):
     site=new/('phone' if phone else '')
     p=site/'api-shim.js';s=p.read_text()
     s=s.replace('const [parts,lx,cached]=await Promise.all','let [parts,lx,cached]=await Promise.all',1)
     s=s.replace('  let maxWordLength=0;','  const useCached=!!cached;\n  let maxWordLength=0;',1)
     s=s.replace('alternate=new Map(cached?.alternate||[])','alternate=new Map()',1)
     i=s.index('  const idx=cached?');j=s.index('\n',s.index('])):entries)])):',i)) if False else None
     # The fallback literal follows the final ternary delimiter.
     end=s.index('\n  const groups=',i)
     block=s[i:end]
     fallback=("{perfect:new Map(),family:new Map(),asson:new Map(),conson:new Map(),echo:new Map()};"
               if phone else "{embedded:new Map(),echo:new Map(),perfect:new Map(),family:new Map(),asson:new Map(),conson:new Map()};")
     s=s[:i]+'  const idx='+fallback+s[end:]
     s=s.replace('const groups=new Map(cached?cached.groups.map(([k,v])=>[k,new Map(v)]):[])','const groups=new Map()',1)
     anchor='  function indexBatch(part,first,end){'
     assert s.count(anchor)==1
     insert='''  if(useCached){
        let deadline=performance.now()+12, count=0;
        for(const [name,entries] of Object.entries(cached.idx)){
          for(const [key,value] of entries){
            idx[name].set(key,name==="embedded"
              ? new Map(value.map(([k,v])=>[k===null?undefined:k,v])) : value);
            if(++count%256===0&&performance.now()>=deadline){await pause();deadline=performance.now()+12}
          }
        }
        for(const [key,entries] of cached.groups){
          const group=new Map();groups.set(key,group);
          for(const [mask,ids] of entries){
            group.set(mask,ids);
            if(++count%256===0&&performance.now()>=deadline){await pause();deadline=performance.now()+12}
          }
        }
        for(const [key,values] of cached.alternate){
          alternate.set(key,values);
          if(++count%256===0&&performance.now()>=deadline){await pause();deadline=performance.now()+12}
        }
        cached=null;
      }
    '''
     s=s.replace(anchor,insert+anchor,1)
     s=s.replace('if(!cached) for(let reading=0;reading<pl.length;reading++){','if(!useCached) for(let reading=0;reading<pl.length;reading++){',1)
     s=s.replace('const parsed=JSON.parse(new TextDecoder().decode(bytes));','await new Promise(resolve=>setTimeout(resolve,0));\n    const parsed=JSON.parse(new TextDecoder().decode(bytes));',1)
     p.write_text(s)
     sw=site/'sw.js';s=sw.read_text();m='const WORD_INTEGRITY = ';i=s.index(m)+len(m);j=s.index(';',i);d=json.loads(s[i:j]);d['api-shim.js']='sha256-'+base64.b64encode(hashlib.sha256(p.read_bytes()).digest()).decode();sw.write_text(s[:i]+json.dumps(d)+s[j:])

if __name__=="__main__":main()
