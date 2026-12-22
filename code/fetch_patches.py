"""Download each agent's patch for every SWE-bench Verified task from the public swe-bench-submissions S3 bucket."""
import json, os, sys
from concurrent.futures import ThreadPoolExecutor
import boto3
from botocore import UNSIGNED
from botocore.config import Config

s3 = boto3.client("s3", config=Config(signature_version=UNSIGNED, max_pool_connections=16))
R = json.load(open("ext/abs_data/swe_abs_per_instance_verdicts.json"))["records"]
agents = sorted({r["agent_id"] for r in R})
inst = sorted({r["instance_id"] for r in R})

def get(agent):
    out = f"patches/{agent}.jsonl"
    if os.path.exists(out):
        return agent, "cached"
    rows, miss = [], 0
    for i in inst:
        try:
            body = s3.get_object(Bucket="swe-bench-submissions", Key=f"verified/{agent}/logs/{i}/patch.diff")["Body"].read().decode("utf-8", "replace")
        except Exception:
            body, miss = None, miss + 1
        rows.append({"instance_id": i, "model_name_or_path": agent, "model_patch": body})
    with open(out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return agent, f"{500 - miss} patches"

with ThreadPoolExecutor(6) as ex:
    for a, msg in ex.map(get, agents):
        print(a, msg, flush=True)
