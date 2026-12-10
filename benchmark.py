"""Evaluator-only CPU timing; not inference or model workflow latency."""
import json,platform,time,statistics
from a06 import ROOT,run

load=lambda n: json.loads((ROOT/"fixtures"/n).read_text())
ca,ru=load("cases.json"),load("rubric.json")
runs=[]
for trial in range(5):
    start=time.perf_counter()
    for seed in range(1000):
        run(ca,ru,seed)
    runs.append(round((time.perf_counter()-start)*1000,3))
print(json.dumps({"scope":"1,000 runs, eight input cases per run, both strategies and blind reversal; evaluator CPU time only, no I/O or inference",
                  "python":platform.python_version(),"trials_ms":runs,"median_ms":statistics.median(runs)},indent=2))
