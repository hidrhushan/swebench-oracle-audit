"""Re-run, in our environment, every agent patch that the FDT oracle rejects, so that the agent's full test results and
the gold patch's come from the same harness, image and clock."""
import json, os, subprocess
import pandas as pd
import run_oracles as R
v = pd.read_csv(f"{R.ROOT}/results/verdicts.csv")
F = v[(v.orig == 1) & (v.fdt == 0)]
with open(f"{R.ROOT}/results/fdt_reruns.jsonl", "a") as f:
    for inst, grp in F.groupby("instance_id"):
        for a in list(grp.agent)[:4]:  # at most 4 agents per task; enough to tell environment from patch effects
            if R.have_report(inst, "orig", a):
                continue
            f.write(json.dumps(R.run_one(inst, "orig", a)) + "\n"); f.flush()
        img = f"swebench/sweb.eval.x86_64.{inst.replace('__', '_1776_')}:latest".lower()
        subprocess.run(["docker", "rmi", "-f", img], capture_output=True)
print("done")

# repeat each reference-fix run that failed under any oracle, to separate flaky from deterministic failures
g = pd.read_csv(f"{R.ROOT}/results/gold_checks.csv")
with open(f"{R.ROOT}/results/gold_reruns.jsonl", "a") as f:
    for col in ("orig", "abs", "utb"):
        for inst in g[g[col] == 0].instance_id:
            if not R.have_report(inst, col, "gold_rep2"):
                f.write(json.dumps(R.run_one(inst, col, "gold_rep2")) + "\n"); f.flush()
print("gold reruns done")
