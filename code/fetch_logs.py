"""Download report.json and test_output.txt for every (agent, task) from the public swe-bench-submissions bucket."""
import os, sys
from concurrent.futures import ThreadPoolExecutor
import boto3
from botocore import UNSIGNED
from botocore.config import Config
s3 = boto3.client("s3", config=Config(signature_version=UNSIGNED, max_pool_connections=24))
agents = sorted(f[:-6] for f in os.listdir("patches") if f.endswith(".jsonl"))
import json
inst = sorted({json.loads(l)["instance_id"] for l in open("patches/" + agents[0] + ".jsonl")})
jobs = [(a, i, fn) for a in agents for i in inst for fn in ("report.json", "test_output.txt")]
def get(j):
    a, i, fn = j
    out = f"logs/{a}/{i}/{fn}"
    if os.path.exists(out):
        return 0
    os.makedirs(os.path.dirname(out), exist_ok=True)
    try:
        s3.download_file("swe-bench-submissions", f"verified/{a}/logs/{i}/{fn}", out)
        return 0
    except Exception:
        return 1
with ThreadPoolExecutor(20) as ex:
    miss = sum(ex.map(get, jobs))
print(len(jobs), "requested,", miss, "missing")
