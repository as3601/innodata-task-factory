"""Isolated git worktrees pinned at the baseline commit.

Every validation step runs in a throwaway worktree so specs can be checked in
parallel and never pollute the pristine clone.
"""

from __future__ import annotations

import shutil
import subprocess
import uuid
from contextlib import contextmanager
from pathlib import Path

from .config import WORK, RepoProfile
from .spec import Edit, TestFile


class EditError(Exception):
    pass


def git(repo: Path, *args: str, check: bool = True) -> str:
    r = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8"
    )
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def ensure_clone(profile: RepoProfile) -> Path:
    path = profile.local_path
    if not (path / ".git").exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", profile.url, str(path)], check=True)
    head = git(path, "rev-parse", "HEAD").strip()
    if head != profile.baseline_sha:
        git(path, "checkout", "-q", profile.baseline_sha)
    return path


@contextmanager
def worktree(profile: RepoProfile, keep: bool = False):
    base = ensure_clone(profile)
    wt = WORK / "wt" / f"{profile.name}-{uuid.uuid4().hex[:8]}"
    wt.parent.mkdir(parents=True, exist_ok=True)
    git(base, "worktree", "add", "-q", "--detach", str(wt), profile.baseline_sha)
    try:
        yield wt
    finally:
        if not keep:
            git(base, "worktree", "remove", "--force", str(wt), check=False)
            shutil.rmtree(wt, ignore_errors=True)
            git(base, "worktree", "prune", check=False)


def reset(wt: Path, sha: str) -> None:
    git(wt, "reset", "-q", "--hard", sha)
    git(wt, "clean", "-qfdx", "-e", "__pycache__")


def apply_edits(wt: Path, edits: list[Edit]) -> None:
    for e in edits:
        target = wt / e.path
        if e.content is not None:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(e.content, encoding="utf-8", newline="\n")
            continue
        if not target.exists():
            raise EditError(f"{e.path}: file does not exist for find/replace")
        text = target.read_text(encoding="utf-8")
        n = text.count(e.find)
        if n != 1:
            raise EditError(f"{e.path}: 'find' block matched {n} times (must be exactly 1)")
        target.write_text(text.replace(e.find, e.replace, 1), encoding="utf-8", newline="\n")


def write_tests(wt: Path, tests: list[TestFile]) -> None:
    for t in tests:
        p = wt / t.path
        if p.exists():
            raise EditError(f"hidden test {t.path} already exists at baseline")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t.content, encoding="utf-8", newline="\n")


def diff_against(wt: Path, sha: str, exclude: tuple[str, ...] = ()) -> str:
    """Binary-safe patch of the working tree (incl. new files) vs ``sha``."""
    git(wt, "add", "-A")
    pathspec = ["--", "."] + [f":(exclude){p}" for p in exclude]
    out = git(wt, "diff", "--cached", "--binary", sha, *pathspec)
    git(wt, "reset", "-q")
    return out


def changed_lines(wt: Path, sha: str, path: str) -> set[int]:
    """Line numbers (new side) touched in ``path`` relative to ``sha``."""
    git(wt, "add", "-A")
    out = git(wt, "diff", "--cached", "-U0", sha, "--", path)
    git(wt, "reset", "-q")
    lines: set[int] = set()
    for line in out.splitlines():
        if line.startswith("@@"):
            new = line.split("+", 1)[1].split(" ", 1)[0]
            start, _, count = new.partition(",")
            c = int(count) if count else 1
            lines.update(range(int(start), int(start) + max(c, 1)))
    return lines
