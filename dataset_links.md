# Data sources used in this study

| Resource | What we used | Link |
|---|---|---|
| SWE-bench Verified | 500 tasks, official test lists | https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified |
| SWE-bench harness | version 4.1.0, prebuilt images (namespace `swebench`) | https://github.com/SWE-bench/SWE-bench |
| SWE-bench leaderboard submissions | patches, reports and logs of 28 agents (`verified/<agent>/logs/<task>/`) | https://github.com/SWE-bench/experiments (files hosted in the public S3 bucket `swe-bench-submissions`) |
| UTBoost test suite | augmented tests for 26 Verified tasks | https://huggingface.co/datasets/Bertsekas/SWE-Bench_Verified_UTBoost |
| SWE-ABS test suite | strengthened tests for SWE-bench Verified | https://huggingface.co/datasets/OpenAgentLab/SWE-Bench_Verified_ABS |
| SWE-ABS per-patch verdicts and grading code | published verdicts for the top-30 agents | https://github.com/OpenAgentEval/SWE-ABS |
| UTBoost code | re-implemented Django log-parser fix | https://github.com/CUHK-Shenzhen-SE/UTBoost |

The 28 agents are listed in `code/run_oracles.py` (`AGENTS`) and in `results/agent_rates.csv`.
