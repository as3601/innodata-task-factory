"""The validation gauntlet. A spec becomes a task only if it survives every gate.

Gates (in order, cheapest first):
  G0 static      - spec is well formed, no leaks, protected paths untouched
  G1 applies     - reference edits apply cleanly to the baseline commit
  G2 fail@base   - every hidden feature test FAILS on the untouched baseline
  G3 pass@ref    - every hidden feature test PASSES with the reference solution
  G4 stable      - feature tests give identical results on a re-run (no flakiness)
  G5 regression  - every test that passed at baseline still passes (pass-to-pass)
  G6 mutation    - feature tests kill >= threshold of mutants of the reference code
  G7 spec-align  - every new public name the tests rely on is named in the instruction
"""

from __future__ import annotations

import ast
import json
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .config import REPORTS, WORK, RepoProfile
from .mutate import generate_mutants
from .runner import run_pytest
from .spec import TaskSpec
from .workspace import EditError, apply_edits, changed_lines, diff_against, reset, worktree, write_tests

MIN_TESTS = 3
MUTATION_THRESHOLD = 0.70
MAX_MUTANTS = 30


@dataclass
class Gate:
    name: str
    passed: bool
    detail: str = ""


@dataclass
class Report:
    task_id: str
    repo: str
    baseline_sha: str
    accepted: bool = False
    gates: list[Gate] = field(default_factory=list)
    fail_to_pass: list[str] = field(default_factory=list)
    guards: list[str] = field(default_factory=list)
    pass_to_pass_count: int = 0
    mutation: dict = field(default_factory=dict)
    solution_patch: str = ""
    seconds: float = 0.0
    logs: dict = field(default_factory=dict)  # output tails, fed back to the generator on failure

    def gate(self, name: str, ok: bool, detail: str = "") -> bool:
        self.gates.append(Gate(name, ok, detail))
        return ok

    def save(self) -> Path:
        out = REPORTS / self.repo / f"{self.task_id}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        return out

    def summary(self) -> str:
        marks = " ".join(f"{g.name}:{'ok' if g.passed else 'FAIL'}" for g in self.gates)
        return f"[{'ACCEPT' if self.accepted else 'REJECT'}] {self.task_id}  {marks}"

    def first_failure(self) -> str:
        for g in self.gates:
            if not g.passed:
                return f"{g.name}: {g.detail}"
        return ""


# --------------------------------------------------------------------------- #
def baseline_results(profile: RepoProfile, refresh: bool = False) -> set[str]:
    """Test ids that pass on the untouched baseline (cached)."""
    cache = WORK / "cache" / f"{profile.name}-{profile.baseline_sha[:12]}-baseline.json"
    if cache.exists() and not refresh:
        return set(json.loads(cache.read_text())["passed"])
    with worktree(profile) as wt:
        res = run_pytest(profile, wt)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"passed": sorted(res.passed),
                                 "not_passed": sorted(res.not_passed)}, indent=1))
    return res.passed


def validate(spec: TaskSpec, profile: RepoProfile, mutation: bool = True) -> Report:
    t0 = time.time()
    rep = Report(spec.id, profile.name, profile.baseline_sha)
    try:
        _run_gates(spec, profile, rep, mutation)
    finally:
        rep.accepted = bool(rep.gates) and all(g.passed for g in rep.gates) and len(rep.gates) == 8
        rep.seconds = round(time.time() - t0, 1)
        rep.save()
    return rep


def _run_gates(spec: TaskSpec, profile: RepoProfile, rep: Report, mutation: bool) -> None:
    problems = spec.static_problems(profile.protected, profile.tests_dir)
    if not rep.gate("G0-static", not problems, "; ".join(problems)):
        return
    test_paths = [t.path for t in spec.test_files]
    base_pass = baseline_results(profile)

    with worktree(profile) as wt:
        # G1 -----------------------------------------------------------------
        try:
            apply_edits(wt, spec.solution_edits)
            write_tests(wt, spec.test_files)
        except EditError as e:
            rep.gate("G1-applies", False, str(e))
            return
        rep.solution_patch = diff_against(wt, profile.baseline_sha, exclude=tuple(test_paths))
        rep.gate("G1-applies", True, f"{len(spec.solution_edits)} edits")

        # G3 (run first: we need the list of feature tests) -------------------
        ref = run_pytest(profile, wt, test_paths, timeout=300)
        feature = {k: v for k, v in ref.outcomes.items() if _in(k, test_paths)}
        ok = bool(feature) and all(v == "passed" for v in feature.values()) and len(feature) >= MIN_TESTS
        bad = [k for k, v in feature.items() if v != "passed"]
        detail = f"{len(feature)} tests, {len(bad)} not passing" + (f": {bad[:3]}" if bad else "")
        if not feature:
            detail = "no tests collected: " + ref.output[-800:]
        elif len(feature) < MIN_TESTS:
            detail = f"only {len(feature)} tests (< {MIN_TESTS})"
        # G2 -----------------------------------------------------------------
        reset(wt, profile.baseline_sha)
        write_tests(wt, spec.test_files)
        base = run_pytest(profile, wt, test_paths, timeout=300)
        base_feature = {k: v for k, v in base.outcomes.items() if _in(k, test_paths)}
        # Tests that already pass at baseline are kept as *guards* (they protect
        # existing behaviour), but the task needs >= MIN_TESTS true fail-to-pass tests.
        guards = sorted(k for k in feature if base_feature.get(k) == "passed")
        rep.guards = guards
        rep.fail_to_pass = sorted(k for k in feature if k not in guards)
        n_f2p = len(rep.fail_to_pass)
        if base.returncode != 0 and not base_feature:
            note = "test module fails to import at baseline (feature symbols missing)"
        else:
            note = f"{n_f2p} fail-to-pass, {len(guards)} guard tests pass at baseline"
        rep.gate("G2-fail@base", n_f2p >= MIN_TESTS,
                 note if n_f2p >= MIN_TESTS else f"only {n_f2p} fail-to-pass tests: {note}")
        if not ok:
            rep.logs["reference_test_output"] = ref.output[-4000:]
        if not rep.gate("G3-pass@ref", ok, detail):
            return

        # G4 -----------------------------------------------------------------
        reset(wt, profile.baseline_sha)
        apply_edits(wt, spec.solution_edits)
        write_tests(wt, spec.test_files)
        again = run_pytest(profile, wt, test_paths, timeout=300)
        again_f = {k: v for k, v in again.outcomes.items() if _in(k, test_paths)}
        rep.gate("G4-stable", again_f == feature, "identical outcomes on re-run"
                 if again_f == feature else "outcomes differ between runs (flaky)")

        # G5 -----------------------------------------------------------------
        full = run_pytest(profile, wt)
        regressions = sorted(t for t in base_pass if t not in full.passed and not _in(t, test_paths))
        rep.pass_to_pass_count = len(base_pass) - len(regressions)
        if regressions:
            rep.logs["regression_output"] = full.output[-4000:]
        rep.gate("G5-regression", not regressions,
                 f"{len(base_pass)} baseline tests still pass" if not regressions
                 else f"{len(regressions)} regressions: {regressions[:5]}")

        # G6 -----------------------------------------------------------------
        if mutation:
            _mutation_gate(spec, profile, wt, test_paths, rep)
        else:
            rep.gate("G6-mutation", True, "skipped (--no-mutation)")

    # G7 ---------------------------------------------------------------------
    missing = unmentioned_new_names(spec, profile)
    rep.gate("G7-spec-align", not missing,
             "all new public names used by tests appear in the instruction" if not missing
             else f"tests rely on names absent from instruction: {missing}")


def _mutation_gate(spec, profile, wt, test_paths, rep) -> None:
    src_files = sorted({e.path for e in spec.solution_edits if e.path.endswith(".py")})
    killed, total, survivors = 0, 0, []
    for path in src_files:
        file = wt / path
        original = file.read_text(encoding="utf-8")
        lines = changed_lines(wt, profile.baseline_sha, path)
        for m in generate_mutants(path, original, lines, limit=MAX_MUTANTS):
            file.write_text(m.source, encoding="utf-8")
            r = run_pytest(profile, wt, test_paths, timeout=120, extra=["-x"])
            total += 1
            if r.returncode != 0 or r.timed_out:
                killed += 1
            else:
                survivors.append(f"{path}:{m.line} {m.operator}")
        file.write_text(original, encoding="utf-8")
    score = killed / total if total else 1.0
    rep.mutation = {"killed": killed, "total": total, "score": round(score, 3),
                    "survivors": survivors[:15]}
    rep.gate("G6-mutation", score >= MUTATION_THRESHOLD,
             f"killed {killed}/{total} mutants ({score:.0%}, threshold {MUTATION_THRESHOLD:.0%})")


def _in(test_id: str, paths: list[str]) -> bool:
    return any(test_id.startswith(p.replace("\\", "/") + "::") for p in paths)


# --------------------------------------------------------------------------- #
def _common_attrs() -> set[str]:
    import pathlib

    import pytest

    names: set[str] = {"parametrize", "skipif", "xfail", "usefixtures", "fixture", "filterwarnings"}
    for obj in (str, bytes, list, dict, tuple, set, int, float, pathlib.Path, pytest, object):
        names.update(dir(obj))
    return names


_COMMON_ATTRS = _common_attrs()


def _stdlib_attrs(modules: set[str]) -> set[str]:
    """Attribute names of every class in the standard-library modules a test imports,
    e.g. ``datetime`` -> ``isoformat``, ``tzinfo``... Those are not new API the agent
    must guess. Only stdlib modules are imported (never arbitrary packages)."""
    import importlib
    import inspect
    import sys

    names: set[str] = set()
    for mod_name in modules:
        if mod_name.split(".")[0] not in sys.stdlib_module_names:
            continue
        try:
            mod = importlib.import_module(mod_name)
        except Exception:
            continue
        names.update(dir(mod))
        for _, obj in inspect.getmembers(mod, inspect.isclass):
            names.update(dir(obj))
    return names


def unmentioned_new_names(spec: TaskSpec, profile: RepoProfile) -> list[str]:
    """Public names the tests use from the package that do not exist at baseline
    and are not mentioned in the instruction (an agent could not guess them)."""
    pkg = Path(profile.src_dir).name
    base_src = "\n".join(p.read_text(encoding="utf-8", errors="ignore")
                         for p in (profile.local_path / profile.src_dir).rglob("*.py"))
    used: set[str] = set()
    local: set[str] = set()
    other_modules: set[str] = set()
    imported_modules: set[str] = set()
    for t in spec.test_files:
        try:
            tree = ast.parse(t.content)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                other_modules.update((a.asname or a.name).split(".")[0] for a in node.names
                                     if a.name.split(".")[0] != pkg)
                imported_modules.update(a.name for a in node.names if a.name.split(".")[0] != pkg)
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0 \
                    and node.module.split(".")[0] != pkg:
                imported_modules.add(node.module)
            elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                local.add(node.name)
                local.update(a.arg for a in node.args.args) if isinstance(node, ast.FunctionDef) else None
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                local.add(node.id)
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                if isinstance(node.value, ast.Name) and node.value.id in other_modules:
                    continue  # os.path..., pathlib.Path...
                used.add(node.attr)
            elif isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == pkg:
                used.update(a.name for a in node.names)
            elif isinstance(node, ast.keyword) and node.arg:
                used.add(node.arg)
    missing = []
    for name in sorted(used - local - _COMMON_ATTRS - _stdlib_attrs(imported_modules)):
        if name.startswith("_"):
            continue
        if re.search(rf"\b{re.escape(name)}\b", base_src):
            continue  # exists at baseline
        if name not in spec.instruction:
            missing.append(name)
    return missing
