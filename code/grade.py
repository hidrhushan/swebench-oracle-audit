"""Grade every patch under every oracle from saved test logs, with each oracle's own pass rule.

Oracles and rules
  orig  SWE-bench's own verdict (report.json "resolved"): all FAIL_TO_PASS and PASS_TO_PASS tests pass.
  utb   the same rule with UTBoost's test patch and test lists (26 tasks differ from orig); Django tests printed
        with a docstring are read by their id, as UTBoost's patched parser does.
  abs   SWE-ABS's rule: the patch passes the original tests AND every test in SWE-ABS's test run is OK, PASSED or
        SKIPPED (analyze_eval_status_map in SWE-ABS's run_evaluation_test.py). Published SWE-ABS verdicts are used
        for every patch; our own re-runs are used to check reproducibility.
  fdt   full developer tests: the patch passes the original tests AND no test in the PR's test files that passes
        with the gold patch fails or errors with the agent patch (tests absent from the agent's log are not counted) (computed from the agents' own submitted logs, so the
        agent and gold runs execute the same test files).

Writes results/verdicts.csv: one row per (agent, task) with one column per oracle (1 pass, 0 fail, blank unknown).
"""
import csv, json, os, re, sys
from swebench.harness.grading import MAP_REPO_TO_PARSER, MAP_REPO_VERSION_TO_SPECS, get_logs_eval
from swebench.harness.test_spec.test_spec import make_test_spec

ROOT = os.path.dirname(os.path.abspath(__file__))
RUNS = f"{ROOT}/runs/logs/run_evaluation"
OK = {"PASSED", "OK", "SKIPPED", "XFAIL"}


def load(p):
    return {json.loads(l)["instance_id"]: json.loads(l) for l in open(p)}


ORIG = load(f"{ROOT}/ext/orig_verified.jsonl")
UTBD = load(f"{ROOT}/ext/utboost_verified.jsonl")
TEST_ID = re.compile(r"^[a-zA-Z_]\w*\s\([\w.]+\)$")


def django_two_line(body):
    """Django prints 'test_name (module.Class)' on one line and, when the test has a docstring, the result after the
    docstring on the next line. The official parser keys those results by the docstring; UTBoost's lists use the test
    id, so its authors patched their parser to look back to the id line. This re-implements that rule."""
    out, last_id = {}, None
    for line in body.splitlines():
        line = line.strip()
        if TEST_ID.match(line):
            last_id = line
            continue
        if " ... " in line and last_id:
            res = line.rsplit(" ... ", 1)[1].strip().lower()
            out[last_id] = {"ok": "PASSED", "skipped": "SKIPPED", "fail": "FAILED", "error": "ERROR"}.get(
                res.split()[0] if res else "", "FAILED")
            last_id = None
        elif line and not line.startswith(("test_", "Test")):
            pass
    return out
ABSD = load(f"{ROOT}/ext/swe_abs_verified.jsonl")
_spec = {}


def spec(inst, ds=ORIG):
    k = (inst, id(ds))
    if k not in _spec:
        _spec[k] = make_test_spec(ds[inst])
    return _spec[k]


def status_map(inst, log_fp, ds=ORIG):
    if not os.path.exists(log_fp):
        return None
    sm, ok = get_logs_eval(spec(inst, ds), log_fp)
    return sm if ok else {}


def run_report(tag, inst):
    p = f"{RUNS}/{tag}/{tag}/{inst}/report.json"
    if not os.path.exists(p):
        return None
    return json.load(open(p)).get(inst, {})


EMPTY_ABS = []


def abs_rule(inst, tag):
    """SWE-ABS's own pass rule applied to one of our runs under the abs dataset."""
    sm = status_map(inst, f"{RUNS}/{tag}/{tag}/{inst}/test_output.txt", ABSD)
    if sm is None:
        return None
    if not sm:
        # SWE-ABS's analyze_eval_status_map finds no failing test in an empty status map and counts the run as a
        # pass; we mirror that and count such runs separately (EMPTY_ABS) so they can be reported.
        EMPTY_ABS.append((tag, inst))
        return 1
    return int(all(str(v).upper() in OK for v in sm.values()))


def utb_rule(inst, tag):
    """UTBoost's verdict: every FAIL_TO_PASS and PASS_TO_PASS test of its dataset passes (Django docstring tests read
    by their id, as UTBoost's patched parser does)."""
    fp = f"{RUNS}/{tag}/{tag}/{inst}/test_output.txt"
    sm = status_map(inst, fp, UTBD)
    if sm is None:
        return None
    if not sm:
        return 0
    if UTBD[inst]["repo"] == "django/django":
        body = open(fp, errors="replace").read().split(">>>>> Start Test Output")[1].split(">>>>> End Test Output")[0]
        sm = {**sm, **django_two_line(body)}
    lst = lambda k: json.loads(UTBD[inst][k]) if isinstance(UTBD[inst][k], str) else UTBD[inst][k]
    return int(all(str(sm.get(t, "MISSING")).upper() in OK for t in lst("FAIL_TO_PASS") + lst("PASS_TO_PASS")))


def resolved_of(rp, inst):
    """report.json is either {inst: {...}} or flat {...} depending on the harness version that wrote it."""
    try:
        d = json.load(open(rp))
    except Exception:
        return None
    d = d.get(inst, d)
    return None if "resolved" not in d else int(bool(d["resolved"]))


def gold_passing_tests(inst):
    sm = status_map(inst, f"{RUNS}/orig__gold/orig__gold/{inst}/test_output.txt")
    if not sm:
        return None
    return {t for t, v in sm.items() if str(v).upper() in OK}


def main():
    agents = sorted(f[:-6] for f in os.listdir(f"{ROOT}/patches") if f.endswith(".jsonl"))
    absv = {(r["agent_id"], r["instance_id"]): r for r in
            json.load(open(f"{ROOT}/ext/abs_data/swe_abs_per_instance_verdicts.json"))["records"]}
    gold_cache = {}
    rows = []
    for a in agents:
        for inst in sorted(ORIG):
            rp = f"{ROOT}/logs/{a}/{inst}/report.json"
            orig = resolved_of(rp, inst) if os.path.exists(rp) else None
            v = absv.get((a, inst), {})
            pub_abs = None
            if v.get("re_evaluation_status") in ("passed", "failed"):
                pub_abs = int(v["re_evaluation_status"] == "passed")
            elif v.get("original_tests_passed") is False:
                pub_abs = 0
            if orig == 0:  # SWE-ABS only re-checks patches that passed the original tests
                pub_abs = 0
            # fdt from the agent's own submitted test log
            fdt, fdt_missing = None, None
            if orig == 0:
                fdt = 0
            elif orig == 1:
                if inst not in gold_cache:
                    gold_cache[inst] = gold_passing_tests(inst)
                g = gold_cache[inst]
                sm = status_map(inst, f"{ROOT}/logs/{a}/{inst}/test_output.txt")
                if g is not None and sm is not None:
                    # a gold-passing test counts against the patch only if it ran and failed or errored in the agent's
                    # own log; tests absent from that log (harness-version naming differences, skipped backends) are
                    # not counted, and their number is kept in fdt_missing
                    fdt = int(all(str(sm[t]).upper() in OK for t in g if t in sm)) if sm else 0
                    fdt_missing = sum(1 for t in g if t not in sm) if sm else None
            u = utb_rule(inst, f"utb__{a}")
            utb = None if u is None else int(u == 1 and orig == 1)
            ours_abs = abs_rule(inst, f"abs__{a}")
            rows.append(dict(agent=a, instance_id=inst, repo=ORIG[inst]["repo"], orig=orig, abs_pub=pub_abs,
                             abs_rerun=None if ours_abs is None else int(ours_abs == 1 and orig == 1),
                             utb=utb, fdt=fdt, fdt_missing=fdt_missing))
    gold = []
    for inst in sorted(ORIG):
        r = run_report("orig__gold", inst)
        gold.append(dict(instance_id=inst, orig=None if r is None else int(bool(r.get("resolved"))),
                         abs=abs_rule(inst, "abs__gold"),
                         utb=utb_rule(inst, "utb__gold")))
    os.makedirs(f"{ROOT}/results", exist_ok=True)
    for name, data in (("verdicts", rows), ("gold_checks", gold)):
        with open(f"{ROOT}/results/{name}.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
    json.dump(EMPTY_ABS, open(f"{ROOT}/results/abs_empty_status_runs.json", "w"))
    print(len(rows), "patch rows;", sum(1 for g in gold if g["orig"] is not None), "gold runs graded;",
          len(EMPTY_ABS), "abs runs with an empty status map counted as passes (SWE-ABS rule)")


if __name__ == "__main__":
    main()
