"""Compare temporary engine variants on an unchanged query corpus and full response hashes."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import resource
import shutil
import subprocess
import statistics
import sys
import tempfile
import time
import gc

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def candidate(source):
    init='        self._cache_lock = threading.Lock()\n'
    if source.count(init)!=1:
        raise ValueError("Missing cache anchor")
    source=source.replace(init,init+'        self._slant_signature_cache = {}\n')
    start='    def _candidates(self, w):'
    new='''    def _signature_matches(self, asson, sg):
        key=(asson,sg)
        hit=self._slant_signature_cache.get(key)
        if hit is not None:
            return hit
        results=[]
        for sig, ids in self.assonsig.get(asson, {}).items():
            if one_inner_coda_change(sg,sig):
                results.append((ids,0.9,True))
                continue
            sc=cons_sim(sg,sig)
            if sc>=SLANT_MIN:
                results.append((ids,sc,False))
        result=tuple(results)
        with self._cache_lock:
            hit=self._slant_signature_cache.get(key)
            if hit is not None:
                return hit
            if len(self._slant_signature_cache)>=512:
                self._slant_signature_cache.clear()
            self._slant_signature_cache[key]=result
        return result

'''
    source=source.replace(start,new+start,1)
    a='''            for sig, ids in self.assonsig.get(k["asson"], {}).items():
                if one_inner_coda_change(sg, sig):'''
    b='''            for ids, sc, inner in self._signature_matches(k["asson"], sg):
                if inner:'''
    if source.count(a)!=1:
        raise ValueError("Missing signature anchor")
    source=source.replace(a,b)
    source=source.replace('''                sc = cons_sim(sg, sig)
                if sc < SLANT_MIN: continue
                for i in ids:''','''                for i in ids:''',1)
    return source

def benchmark(path, variant, output):
    spec=importlib.util.spec_from_file_location("temporary_engine",path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    e=mod.Engine()
    gc.freeze()
    rng=random.Random(42)
    common=[w for w in e.words if e.info[w]["freq"]>=3 and w.isalpha()]
    words=rng.sample(common,1000)+rng.sample(e.words,800)+["".join(rng.choices("abcdefghijklmnopqrstuvwxyz",k=rng.randint(4,10))) for _ in range(200)]
    rng.shuffle(words)
    cases=[(q,{"limit":300}) for q in words]
    opts=[{},{"limit":1},{"limit":0},{"limit":5000},{"limit":-1},{"sort":"freq"},{"sort":"alpha"},{"sort":"length"},{"sort":"syllables"},{"syllables":[2],"pos":["n","v"]},{"verified_words":True},{"theme":"love","theme_only":True},{"line_names":False},{"line_names":True}]
    cases += [(w,args) for w in ("forget","aggression","stems","ionization","night","love","heart","dadri","baltz","orange","light") for args in opts]
    data=[]
    for q,args in cases:
        t=time.thread_time_ns()
        try:r=e.rhymes(q,**args)
        except ValueError as exc:r={"error":str(exc)}
        elapsed=(time.thread_time_ns()-t)/1e6
        data.append({"query":q,"options":args,"cpu_ms":elapsed,"sha256":hashlib.sha256(json.dumps(r,sort_keys=True,separators=(",",":")).encode()).hexdigest()})
    times=[r["cpu_ms"] for r in data[:len(words)]]
    summary={"variant":variant,"count":len(data),"median_ms":statistics.median(times),"p99_ms":sorted(times)[int(len(times)*.99)],"rss_max_mib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024}
    output.write_text(json.dumps({"summary":summary,"rows":data},indent=2)+"\n")
    print(summary,flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--variant",choices=["baseline","candidate"],required=True)
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--full-stress",action="store_true",help="Run the unchanged stress.py against the isolated temporary engine")
    args=ap.parse_args()
    source=(ROOT/"engine.py").read_text()
    if args.variant=="candidate":
        source=candidate(source)
    with tempfile.TemporaryDirectory() as t:
        path=Path(t)/"engine.py"
        path.write_text(source)
        (Path(t)/"data").symlink_to(ROOT/"data",target_is_directory=True)
        if args.full_stress:
            for name in ("server.py","build_index.py"):
                shutil.copy2(ROOT/name,Path(t)/name)
            (Path(t)/"tests").mkdir()
            shutil.copy2(ROOT/"tests/stress.py",Path(t)/"tests/stress.py")
            with args.output.open("w") as log:
                result=subprocess.run([sys.executable,str(Path(t)/"tests/stress.py")],
                                      stdout=log,stderr=subprocess.STDOUT,check=False)
            sys.exit(result.returncode)
        benchmark(path,args.variant,args.output)
