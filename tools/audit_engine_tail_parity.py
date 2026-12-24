"""Run cold fixed HTTP-corpus words directly, storing full response digests."""
import hashlib
import json
import time
from audit_http_tail import corpus, Engine

def run():
    words=corpus()
    e=Engine()
    rows=[]
    for w in words:
        start=time.perf_counter()
        result=e.rhymes(w,limit=300)
        ms=(time.perf_counter()-start)*1000
        rows.append({"word":w,"ms":round(ms,4),"digest":hashlib.sha256(
            json.dumps(result,sort_keys=True,separators=(",",":")).encode()).hexdigest()})
    return {"count":len(rows),"rows":rows}

if __name__=="__main__":print(json.dumps(run(),separators=(",",":")))
