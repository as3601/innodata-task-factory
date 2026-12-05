"""Repository profiles: everything the factory needs to know about a target repo.

Adding a new repository (zod, jsoncpp, ...) means adding a profile here plus a
language-specific runner/mutator; the rest of the pipeline is repo-agnostic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
SPECS = ROOT / "specs"
TASKS = ROOT / "tasks"
REPORTS = ROOT / "reports"


@dataclass(frozen=True)
class RepoProfile:
    name: str
    url: str
    baseline_ref: str  # human readable tag
    baseline_sha: str  # the verified starting commit every task is pinned to
    language: str
    src_dir: str  # package source, relative to repo root
    tests_dir: str
    container_path: str  # where the repo lives inside the task container
    license: str  # SPDX identifier for the target repository
    # Pinned by digest (python:3.12-slim, resolved 2026-11-30) for reproducible builds.
    python_image: str = (
        "python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"
    )
    test_deps: tuple[str, ...] = ("pytest==9.2.0",)
    # Paths the reference solution / agent must never change.
    protected: tuple[str, ...] = ("tests",)
    extension_points: tuple[str, ...] = field(default_factory=tuple)

    @property
    def local_path(self) -> Path:
        return WORK / self.name


CLICK = RepoProfile(
    name="click",
    url="https://github.com/pallets/click.git",
    baseline_ref="8.5.1",
    baseline_sha="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
    language="python",
    src_dir="src/click",
    tests_dir="tests",
    container_path="/app/click",
    license="BSD-3-Clause",
    extension_points=(
        "new-param-type",  # subclass click.ParamType (types.py)
        "param-type-option",  # new keyword on an existing type (IntRange, Path, Choice...)
        "parameter-behaviour",  # Option/Argument behaviour in core.py
        "command-group",  # Command / Group features in core.py
        "formatting-help",  # HelpFormatter / help output (formatting.py)
        "testing-utils",  # CliRunner / Result helpers (testing.py)
        "termui-utils",  # style/echo/prompt helpers (termui.py, utils.py)
    ),
)

PROFILES: dict[str, RepoProfile] = {CLICK.name: CLICK}


def get_profile(name: str) -> RepoProfile:
    try:
        return PROFILES[name]
    except KeyError:
        raise SystemExit(f"Unknown repo profile {name!r}. Known: {sorted(PROFILES)}")
