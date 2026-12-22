# Who Checks the Checkers? Test-augmentation oracles for SWE-bench Verified

Code, per-run results and logs for the study "Who Checks the Checkers? A Head-to-Head Study of Test-Augmentation Oracles for SWE-bench Verified" by Bhushan S. Chaudhari (Pimpri Chinchwad University, Pune, India; ORCID 0000-0002-9414-3066).

The study runs three oracles side by side on the 10,379 SWE-bench Verified patches from 28 agents that pass the official tests: UTBoost's augmented tests, SWE-ABS's strengthened tests, and the full developer test files. It checks each oracle on the developers' own fix, measures how often the oracles agree, reads the added tests on tasks where nearly every agent fails, and recomputes the leaderboard.

## Layout
- `code/` – all scripts (see the table below).
- `results/` – per-run outcomes and verdicts. `oracle_runs.jsonl.gz` is gzip-compressed.
- `run_logs/` – harness reports for every run, plus full test logs for the reference-fix and adjudication runs, as a tar.gz split into parts. Rebuild with `cat run_logs/run_logs.tar.gz.part-* > run_logs.tar.gz && tar -xzf run_logs.tar.gz`.
- `dataset_links.md` – sources of all external data (SWE-bench, leaderboard submissions, UTBoost, SWE-ABS).

| Script | Purpose |
|---|---|
| `fetch_patches.py`, `fetch_logs.py` | download agent patches, reports and logs from the public leaderboard archive |
| `run_oracles.py` | run reference fixes and agent patches under each oracle (SWE-bench harness 4.1.0) |
| `oracle_utils.py` | SWE-ABS hunk filtering (MIT-licensed code from SWE-ABS, attributed in the file) |
| `grade.py` | turn logs into verdicts for the official tests, UTBoost, SWE-ABS and full developer tests |
| `rerun_fdt.py` | environment-controlled re-runs of developer-test rejections; repeats of reference-fix failures |
| `adjud_runs.py`, `adjudication.py` | SWE-ABS re-runs on high-rejection tasks and the adjudication table |
| `analysis.py` | Cohen's and Fleiss' kappa, Hui–Walter latent-class model |

## Key result files
- `results/verdicts_final.csv` – one row per agent–task pair: official verdict, published and re-run SWE-ABS verdicts, UTBoost verdict, developer-test verdict (raw and environment-controlled).
- `results/agent_rates.csv`, `results/agent_rates_ci.csv` – resolution rates per agent with 95% task-bootstrap intervals.
- `results/gold_checks.csv`, `results/gold_repeats.csv` – reference-fix runs under each oracle.
- `results/adjudication.csv` – the ten adjudicated tasks, with the category and reason for each.

## Reproducing
Python 3.11, Docker, `pip install swebench==4.1.0 pandas scipy`, then run the scripts in the order of the table. Runs need Docker Hub and Hugging Face access. Tests that need network access from inside the container fail without it (17 tasks under the official tests, listed in the paper).

## Licence
Code: MIT. Results and logs: CC BY 4.0. Third-party data keep their own licences (see `dataset_links.md`).
