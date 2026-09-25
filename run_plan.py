"""Single-GPU plan (PREREG A12): load each model once, non-BC units first, then BC; hard wall-clock cap.

  PYTHONPATH=src python run_plan.py --total-s 8000
Resumable: rerun after any preemption; finished records are skipped.
"""
import argparse
import json
import time

from nfse_canvas.arms.runner import ARRunner, DGRunner, ordered_ids

ap = argparse.ArgumentParser()
ap.add_argument("--total-s", type=float, required=True)
a = ap.parse_args()
T0 = time.time()
left = lambda: a.total_s - (time.time() - T0)

lay = {json.loads(l)["id"]: json.loads(l)["layout"] for l in open("data/units.jsonl")}
ids = ordered_ids("data/units.jsonl")
non_bc = [i for i in ids if not lay[i].startswith("BALNEARIO")]
bc = [i for i in ids if lay[i].startswith("BALNEARIO")]
IMG = "data/pseudo/units"
DG_JOBS = [("dg-pin", 0), ("dg-pin", 1), ("dg-free", 0), ("dg-free", 1)]


def phase(runner, jobs, subset, share):
    for arm, seed in jobs:
        budget = min(left() * share, left())
        if budget <= 60:
            return
        n = runner.run(subset, IMG, arm, seed, f"runs/{arm}-s{seed}.jsonl", deadline_s=budget)
        print(f"[{time.time()-T0:7.0f}s] {arm} s{seed}: +{n}", flush=True)


# 1) all arms on non-BC units (keep ~45% of the budget for AR, the slowest arm)
dg = DGRunner()
for k, job in enumerate(DG_JOBS):
    phase(dg, [job], non_bc, share=0.55 / (len(DG_JOBS) - k))
del dg
import torch; torch.cuda.empty_cache()
ar = ARRunner()
phase(ar, [("ar", 0)], non_bc, share=1.0)
# 2) remaining budget: extend BC coverage for AR (fewest BC units so far), then stop
phase(ar, [("ar", 0)], bc, share=1.0)
print(f"plan finished at {time.time()-T0:.0f}s", flush=True)
