"""Run patches under several test oracles with the official SWE-bench harness (v4.1.0), one task at a time.

Oracles are SWE-bench-format datasets that differ only in their tests:
  orig  - SWE-bench Verified as released
  abs   - SWE-ABS augmented tests (OpenAgentLab/SWE-Bench_Verified_ABS)
  utb   - UTBoost augmented tests (Bertsekas/SWE-Bench_Verified_UTBoost); differs from orig on 26 tasks

For every task the script runs the gold patch under each oracle that differs from orig (and under orig itself);
for the tasks UTBoost changed it also runs every agent patch that passed the original tests under utb and abs.
Each run is a separate harness call with its own run id; results are appended to results/oracle_runs.jsonl, and
the task's image is deleted once its runs are done, to stay within disk space.

Usage: python run_oracles.py [phase] [n_workers]   phase: gold_utb (default)
"""
import json, os, subprocess, sys, time
from oracle_utils import remove_conflicting_chunks
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.abspath(__file__))
DS = {"orig": f"{ROOT}/ext/orig_verified.jsonl", "abs": f"{ROOT}/ext/swe_abs_verified.jsonl",
      "utb": f"{ROOT}/ext/utboost_verified.jsonl"}
# Verdicts under abs follow SWE-ABS's own rule (every test in the run must pass) and are computed from the saved
# test logs by grade.py; the harness's own "resolved" flag under abs is not used.
RUNS = f"{ROOT}/runs"
OUT = f"{ROOT}/results/oracle_runs.jsonl"
os.makedirs(RUNS, exist_ok=True)
os.makedirs(os.path.dirname(OUT), exist_ok=True)


def load(p):
    return {json.loads(l)["instance_id"]: json.loads(l) for l in open(p)}


D = {k: load(v) for k, v in DS.items()}
UTB_CHANGED = sorted(i for i in D["orig"] if D["utb"][i]["test_patch"] != D["orig"][i]["test_patch"]
                     or D["utb"][i]["FAIL_TO_PASS"] != D["orig"][i]["FAIL_TO_PASS"]
                     or D["utb"][i]["PASS_TO_PASS"] != D["orig"][i]["PASS_TO_PASS"])
AGENTS = sorted(f[:-6] for f in os.listdir(f"{ROOT}/patches") if f.endswith(".jsonl"))
PATCH = {a: {json.loads(l)["instance_id"]: json.loads(l)["model_patch"] for l in open(f"{ROOT}/patches/{a}.jsonl")}
         for a in AGENTS}
ABSV = {(r["agent_id"], r["instance_id"]): r for r in
        json.load(open(f"{ROOT}/ext/abs_data/swe_abs_per_instance_verdicts.json"))["records"]}

done = set()
if os.path.exists(OUT):
    for l in open(OUT):
        r = json.loads(l)
        if r.get("report") is not None:
            done.add((r["instance_id"], r["oracle"], r["source"]))


def have_report(inst, oracle, source):
    tag = f"{oracle}__{source}"
    return os.path.exists(f"{RUNS}/logs/run_evaluation/{tag}/{tag}/{inst}/report.json")


import random as _r
# the reference fix is re-run under SWE-ABS on the UTBoost tasks plus a seeded random 100 others (RQ1 reproduction);
# under orig it is run on all 500 tasks, since the FDT oracle needs its full test results
ABS_GOLD = set(UTB_CHANGED) | set(_r.Random(2026).sample(sorted(set(D["orig"]) - set(UTB_CHANGED)), 100))


def jobs_for(inst, phase):
    js = [("orig", "gold")] + ([("abs", "gold")] if inst in ABS_GOLD else [])
    if inst in UTB_CHANGED:
        js.append(("utb", "gold"))
        plaus = [a for a in AGENTS if (ABSV.get((a, inst)) or {}).get("original_tests_passed") and PATCH[a].get(inst)]
        js += [("utb", a) for a in plaus]
        # reproducibility check of the published SWE-ABS verdicts: 4 agents per task, fixed seed
        import random
        js += [("abs", a) for a in random.Random(inst).sample(plaus, min(4, len(plaus)))]
    return [j for j in js if (inst, j[0], j[1]) not in done and not have_report(inst, *j)]


def run_one(inst, oracle, source):
    patch = D["orig"][inst]["patch"] if source.startswith("gold") else PATCH[source][inst]  # gold, gold_rep2: reference fix
    if not patch.endswith("\n"):  # archived patch.diff files often lack the final newline; SWE-ABS adds it too
        patch += "\n"
    if oracle == "abs" and not source.startswith("gold"):  # as SWE-ABS does: drop agent edits to files its test patch changes
        patch = remove_conflicting_chunks(patch, D["abs"][inst]["test_patch"])
        patch = patch if patch.endswith("\n") else patch + "\n"
    tag = f"{oracle}__{source}"
    pred = f"{RUNS}/preds/{tag}__{inst}.jsonl"
    os.makedirs(os.path.dirname(pred), exist_ok=True)
    with open(pred, "w") as f:
        f.write(json.dumps({"instance_id": inst, "model_name_or_path": tag, "model_patch": patch}) + "\n")
    t0 = time.time()
    p = subprocess.run([sys.executable, "-m", "swebench.harness.run_evaluation", "-d", DS[oracle], "-p", pred,
                        "-i", inst, "-id", tag, "--max_workers", "1", "--cache_level", "instance", "-t", "1800"],
                       cwd=RUNS, capture_output=True, text=True)
    rep = f"{RUNS}/logs/run_evaluation/{tag}/{tag}/{inst}/report.json"
    res = None
    if os.path.exists(rep):
        r = json.load(open(rep)).get(inst, {})
        res = dict(resolved=r.get("resolved"), patch_applied=r.get("patch_successfully_applied"),
                   tests_status=r.get("tests_status"))
    return dict(instance_id=inst, oracle=oracle, source=source, secs=round(time.time() - t0, 1),
                rc=p.returncode, report=res, stderr_tail=None if res else (p.stdout + p.stderr)[-800:])


def do_instance(inst, phase):
    js = jobs_for(inst, phase)
    out = [run_one(inst, o, s) for o, s in js]
    img = f"swebench/sweb.eval.x86_64.{inst.replace('__', '_1776_')}:latest".lower()
    subprocess.run(["docker", "rmi", "-f", img], capture_output=True)
    subprocess.run("docker container prune -f", shell=True, capture_output=True)
    return inst, out


def main():
    phase = sys.argv[1] if len(sys.argv) > 1 else "gold_utb"
    nw = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    order = UTB_CHANGED + [i for i in sorted(D["orig"]) if i not in UTB_CHANGED]
    order = [i for i in order if jobs_for(i, phase)]
    print(f"{len(order)} tasks to run, {sum(len(jobs_for(i, phase)) for i in order)} harness calls", flush=True)
    with ThreadPoolExecutor(nw) as ex, open(OUT, "a") as f:
        for k, (inst, out) in enumerate(ex.map(lambda i: do_instance(i, phase), order)):
            for r in out:
                f.write(json.dumps(r) + "\n")
            f.flush()
            ok = sum(1 for r in out if r["report"] is not None)
            print(time.strftime("%H:%M:%S"), k, inst, f"{ok}/{len(out)} reported", flush=True)


if __name__ == "__main__":
    main()
