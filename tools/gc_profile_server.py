"""Opt-in benchmark wrapper. No changes to the application's serving defaults."""
import gc
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server

original_freeze=gc.freeze
original_header=server.H.send_header

def trace_freeze():
    original_freeze()
    if os.environ.get("RHYME_GC_EXPERIMENT")=="1":
        gc.set_threshold(4000,20,20)
    started={}
    def callback(phase,info):
        gen=info["generation"]
        if phase=="start":
            started[gen]=(time.perf_counter_ns(),time.thread_time_ns())
        else:
            start,cpu=started.pop(gen,(0,0))
            end=time.perf_counter_ns()
            ms=(end-start)/1e6
            if ms>=5 or gen>=2:
                sys.stderr.write(json.dumps({"gc_gen":gen,"pid":os.getpid(),"start_ns":start,
                    "end_ns":end,"ms":ms,"cpu_ms":(time.thread_time_ns()-cpu)/1e6,
                    "collected":info["collected"]})+"\n")
    gc.callbacks.append(callback)

def profile_header(self,name,value):
    original_header(self,name,value)
    if name=="X-Rhyme-Context-Switches":
        original_header(self,"X-Rhyme-Worker",str(os.getpid()))

if __name__=="__main__":
    gc.freeze=trace_freeze
    server.H.send_header=profile_header
    server.serve(int(sys.argv[1]))
