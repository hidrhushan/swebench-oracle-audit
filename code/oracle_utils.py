"""Helpers copied from SWE-ABS (MIT licence, https://github.com/OpenAgentEval/SWE-ABS, swe-bench/swebench/harness/utils.py)
so that agent patches are prepared exactly as SWE-ABS prepares them before its tests are run."""
import re


def get_apply_files(code_patch: str) -> list[str]:
    apply_files = []
    for line in code_patch.splitlines():
        if line.startswith("diff --git"):
            apply_files.append(line.strip().split()[2][2:])
    return apply_files


def remove_conflicting_chunks(model_patch: str, model_test_patch: str) -> str:
    """Drop every diff chunk of model_patch that touches a file also changed by model_test_patch."""
    files = get_apply_files(model_test_patch)
    chunks = []
    if "diff --git a/" in model_patch:
        for m in re.finditer(r"(diff --git a/(?P<file>.+?) b/.+?)(?=diff --git a/|\Z)", model_patch, flags=re.DOTALL):
            if m.group("file") not in files:
                chunks.append(m.group(0))
    else:
        pat = r"(--- (?P<old>.+?)\n\+\+\+ (?P<new>.+?)\n.+?)(?=\n--- |\Z)"
        for m in re.finditer(pat, model_patch, flags=re.DOTALL):
            p = m.group("new") if m.group("old") == "/dev/null" else m.group("old")
            if p.startswith(("a/", "b/")):
                p = p[2:]
            if p not in files:
                chunks.append(m.group(0))
    return "\n".join(chunks)
