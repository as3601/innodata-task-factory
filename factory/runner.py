"""Run pytest inside a worktree and return per-test outcomes (via JUnit XML)."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from .config import RepoProfile


@dataclass
class RunResult:
    outcomes: dict[str, str] = field(default_factory=dict)  # test id -> passed|failed|error|skipped
    returncode: int = 0
    output: str = ""
    timed_out: bool = False

    @property
    def passed(self) -> set[str]:
        return {k for k, v in self.outcomes.items() if v == "passed"}

    @property
    def not_passed(self) -> set[str]:
        return {k for k, v in self.outcomes.items() if v in ("failed", "error")}


def run_pytest(
    profile: RepoProfile,
    wt: Path,
    targets: list[str] | None = None,
    timeout: int = 900,
    extra: list[str] | None = None,
) -> RunResult:
    fd, xml_path = tempfile.mkstemp(suffix=".xml")
    os.close(fd)
    env = dict(os.environ)
    # Import the package from the worktree, not from the venv's editable install.
    env["PYTHONPATH"] = str(wt / Path(profile.src_dir).parent) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cmd = [
        sys.executable, "-m", "pytest", *(targets or [profile.tests_dir]),
        "-p", "no:cacheprovider", "-q", "--tb=short", "-o", "junit_family=xunit1",
        f"--junitxml={xml_path}", *(extra or []),
    ]
    try:
        p = subprocess.run(cmd, cwd=wt, env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        res = RunResult(returncode=p.returncode, output=p.stdout[-6000:] + p.stderr[-3000:])
    except subprocess.TimeoutExpired as e:
        return RunResult(returncode=-1, output=str(e), timed_out=True)
    try:
        res.outcomes = parse_junit(Path(xml_path))
    finally:
        Path(xml_path).unlink(missing_ok=True)
    return res


def parse_junit(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists() or path.stat().st_size == 0:
        return out
    root = ET.parse(path).getroot()
    for tc in root.iter("testcase"):
        file = (tc.get("file") or tc.get("classname", "").replace(".", "/") + ".py").replace("\\", "/")
        tid = f"{file}::{tc.get('name')}"
        if tc.find("skipped") is not None:
            state = "skipped"
        elif tc.find("error") is not None:
            state = "error"
        elif tc.find("failure") is not None:
            state = "failed"
        else:
            state = "passed"
        # setup + call can both appear for one test; keep the worst outcome
        rank = {"passed": 0, "skipped": 1, "failed": 2, "error": 3}
        if tid not in out or rank[state] > rank[out[tid]]:
            out[tid] = state
    return out
