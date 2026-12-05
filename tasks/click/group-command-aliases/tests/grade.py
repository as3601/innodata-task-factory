"""Harbor verifier for factory-generated feature tasks (runs inside the verifier container).

Steps
  1. Bring the agent's work into the pristine repo (apply the collected patch in
     separate-verifier mode; in shared mode the work is already in place).
  2. Restore the protected test suite to the baseline version, so an agent can
     never "pass" by editing or deleting existing tests.
  3. Drop in the hidden feature tests.
  4. Reward 1 only if every fail-to-pass feature test passes AND every test that
     passed at baseline still passes (pass-to-pass regression check).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# Paths are overridable so the grader itself can be tested outside a container.
TESTS = Path(os.environ.get("GRADER_TESTS_DIR", "/tests"))
CFG = json.loads((TESTS / "task_config.json").read_text())
REPO = Path(os.environ.get("GRADER_REPO", CFG["repo_path"]))
LOGS = Path(os.environ.get("GRADER_LOGS_DIR", "/logs/verifier"))
LOGS.mkdir(parents=True, exist_ok=True)


def sh(*cmd: str, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, check=check)


def finish(reward: int, **details) -> None:
    (LOGS / "reward.txt").write_text(f"{reward}\n")
    (LOGS / "grading.json").write_text(json.dumps({"reward": reward, **details}, indent=2))
    print(json.dumps({"reward": reward, **{k: v for k, v in details.items() if k != "log"}}, indent=2))
    sys.exit(0)


def junit(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists() or path.stat().st_size == 0:
        return out
    for tc in ET.parse(path).getroot().iter("testcase"):
        file = (tc.get("file") or tc.get("classname", "").replace(".", "/") + ".py")
        tid = f"{file}::{tc.get('name')}"
        state = ("skipped" if tc.find("skipped") is not None else
                 "error" if tc.find("error") is not None else
                 "failed" if tc.find("failure") is not None else "passed")
        rank = {"passed": 0, "skipped": 1, "failed": 2, "error": 3}
        if tid not in out or rank[state] > rank[out[tid]]:
            out[tid] = state
    return out


def pytest(targets: list[str], xml: Path, timeout: int) -> dict[str, str]:
    try:
        subprocess.run([sys.executable, "-m", "pytest", *targets, "-p", "no:cacheprovider", "-q",
                        "-o", "junit_family=xunit1", f"--junitxml={xml}"],
                       cwd=REPO, timeout=timeout, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    except subprocess.TimeoutExpired:
        return {}
    return junit(xml)


def main() -> None:
    base = CFG["baseline_sha"]
    patch = Path(os.environ.get("GRADER_AGENT_PATCH", CFG["agent_patch"]))
    if patch.exists():
        if patch.stat().st_size > 0:
            r = sh("git", "apply", "--whitespace=nowarn", str(patch))
            if r.returncode != 0:
                finish(0, reason="agent patch does not apply", log=r.stderr[-2000:])
        mode = "separate"
    else:
        mode = "shared"

    # Baseline pass set: baked into the verifier image, or computed on the fly.
    baked = TESTS / "baseline.xml"
    if baked.exists():
        baseline = junit(baked)
    else:
        sh("git", "stash", "push", "-u", "-q")
        baseline = pytest([CFG["tests_dir"]], LOGS / "baseline.xml", 1200)
        sh("git", "stash", "pop", "-q")
    baseline_pass = {k for k, v in baseline.items() if v == "passed"}

    # Protect the existing test suite.
    for p in CFG["protected"]:
        sh("git", "checkout", base, "--", p)
        sh("git", "clean", "-fdq", "--", p)

    # Install hidden feature tests.
    for rel in CFG["hidden_tests"]:
        dst = REPO / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(TESTS / "hidden" / rel, dst)

    feature = pytest(CFG["hidden_tests"], LOGS / "feature.xml", 600)
    f2p = CFG["fail_to_pass"] + CFG.get("guards", [])
    f2p_failed = [t for t in f2p if feature.get(t) != "passed"]

    suite = pytest([CFG["tests_dir"]], LOGS / "suite.xml", 1800)
    suite_pass = {k for k, v in suite.items() if v == "passed"}
    hidden = tuple(h + "::" for h in CFG["hidden_tests"])
    regressions = sorted(t for t in baseline_pass if t not in suite_pass and not t.startswith(hidden))

    ok = not f2p_failed and not regressions and bool(baseline_pass)
    finish(1 if ok else 0, mode=mode,
           fail_to_pass={"total": len(f2p), "failed": f2p_failed},
           pass_to_pass={"total": len(baseline_pass), "regressions": regressions[:50],
                         "regression_count": len(regressions)})


if __name__ == "__main__":
    main()
