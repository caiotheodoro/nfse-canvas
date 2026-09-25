"""Run model arms on any single-GPU box (e.g. a Lightning Studio). Resumable, time-capped.

  PYTHONPATH=src python run_local.py --arm dg-pin --seed 0 --deadline-s 3600
Reads data/units.jsonl and data/pseudo/units/<id>.png (pseudonymized, G1-passed); writes runs/<arm>-s<seed>.jsonl.
"""
import argparse

from nfse_canvas.arms.runner import ARRunner, DGRunner, ordered_ids

ap = argparse.ArgumentParser()
ap.add_argument("--arm", required=True, choices=["dg-pin", "dg-free", "ar"])
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--deadline-s", type=float, default=None)
ap.add_argument("--only-non-bc", action="store_true")
a = ap.parse_args()
ids = ordered_ids("data/units.jsonl")
if a.only_non_bc:
    import json
    lay = {json.loads(l)["id"]: json.loads(l)["layout"] for l in open("data/units.jsonl")}
    ids = [i for i in ids if not lay[i].startswith("BALNEARIO")]
runner = ARRunner() if a.arm == "ar" else DGRunner()
print("done", runner.run(ids, "data/pseudo/units", a.arm, a.seed, f"runs/{a.arm}-s{a.seed}.jsonl", a.deadline_s), flush=True)
