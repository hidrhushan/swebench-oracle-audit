"""Re-run SWE-ABS tests on near-unanimously rejected tasks for the two top agents, keeping logs for adjudication."""
import json, subprocess
import pandas as pd
import run_oracles as R
hi = pd.read_csv(f"{R.ROOT}/results/abs_high_rejection_tasks.csv")
pick = ["astropy__astropy-7166", "django__django-13410", "django__django-16527", "scikit-learn__scikit-learn-12682",
        "pydata__xarray-3095", "sphinx-doc__sphinx-8593", "sympy__sympy-11618", "pytest-dev__pytest-5787",
        "matplotlib__matplotlib-25775", "django__django-11276"]
agents = ["20251205_sonar-foundation-agent_claude-opus-4-5", "20251215_livesweagent_claude-opus-4-5"]
with open(f"{R.ROOT}/results/adjud_runs.jsonl", "a") as f:
    for inst in pick:
        for a in agents + ["gold"]:
            if R.have_report(inst, "abs", a) or not (a == "gold" or R.PATCH[a].get(inst)):
                continue
            f.write(json.dumps(R.run_one(inst, "abs", a)) + "\n"); f.flush()
        subprocess.run(["docker", "rmi", "-f", f"swebench/sweb.eval.x86_64.{inst.replace('__', '_1776_')}:latest".lower()], capture_output=True)
print("done")
