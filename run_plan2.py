"""Phase 2 (PREREG A12): extend BC coverage in chunks where ALL arms score the same units,
so every added unit is paired for H1 and H2. Model swap per chunk; hard wall-clock cap; resumable.

  PYTHONPATH=src python run_plan2.py --total-s 4800 --chunk 40
"""
import argparse
import gc
import json
import time

import torch

from nfse_canvas.arms.runner import ARRunner, DGRunner, ordered_ids

ap = argparse.ArgumentParser()
ap.add_argument("--total-s", type=float, required=True)
ap.add_argument("--chunk", type=int, default=40)
a = ap.parse_args()
T0 = time.time()
left = lambda: a.total_s - (time.time() - T0)
IMG = "data/pseudo/units"
lay = {json.loads(l)["id"]: json.loads(l)["layout"] for l in open("data/units.jsonl")}
bc = [i for i in ordered_ids("data/units.jsonl") if lay[i].startswith("BALNEARIO")]
done = lambda arm, s: {json.loads(l)["id"] for l in open(f"runs/{arm}-s{s}.jsonl")}
JOBS = [("dg-pin", 0), ("dg-pin", 1), ("dg-free", 0), ("dg-free", 1), ("ar", 0)]

while left() > 300:
    todo = [u for u in bc if any(u not in done(arm, s) for arm, s in JOBS)][: a.chunk]
    if not todo:
        break
    for family, jobs in (("dg", JOBS[:4]), ("ar", JOBS[4:])):
        if left() < 120:
            break
        r = DGRunner() if family == "dg" else ARRunner()
        for arm, s in jobs:
            n = r.run(todo, IMG, arm, s, f"runs/{arm}-s{s}.jsonl", deadline_s=max(0, left() - 60))
            print(f"[{time.time()-T0:6.0f}s] {arm} s{s}: +{n}", flush=True)
        del r
        gc.collect()
        torch.cuda.empty_cache()
print(f"plan2 finished at {time.time()-T0:.0f}s", flush=True)
