"""Write a validated spec out as a Harbor (v0.25.x) task directory.

    tasks/<repo>/<task-id>/
      instruction.md           what the agent sees
      task.toml                Harbor config + provenance metadata
      environment/Dockerfile   repo pinned at the baseline commit (no hidden tests, no future history)
      solution/solve.sh        oracle: applies the reference patch
      solution/solution.patch
      tests/Dockerfile         separate verifier image (pristine baseline + baked baseline results)
      tests/test.sh            entry point -> grade.py, writes /logs/verifier/reward.txt
      tests/grade.py           fail-to-pass + pass-to-pass grader with test-suite protection
      tests/task_config.json
      tests/fail_to_pass.json
      tests/pass_to_pass.json
      tests/hidden/...         hidden feature tests
      README.md                validation evidence
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from .config import TASKS, RepoProfile
from .spec import TaskSpec
from .validate import Report, baseline_results

TEMPLATES = Path(__file__).parent / "templates"
AGENT_PATCH = "/tmp/harbor/agent.patch"
ORG = "innodata-factory"


def _q(s: str) -> str:
    return json.dumps(s)  # a JSON string literal is a valid TOML basic string


def _repo_setup(p: RepoProfile) -> str:
    deps = " ".join(p.test_deps)
    return f"""FROM {p.python_image}

RUN apt-get update \\
 && apt-get install -y --no-install-recommends git ca-certificates \\
 && rm -rf /var/lib/apt/lists/*

# Shallow-fetch exactly the baseline commit: the agent never sees later history.
WORKDIR {p.container_path}
RUN git init -q . \\
 && git remote add origin {p.url} \\
 && git fetch -q --depth 1 origin {p.baseline_sha} \\
 && git checkout -q FETCH_HEAD \\
 && git config --system user.email agent@example.com \\
 && git config --system user.name agent \\
 && git config --system --add safe.directory {p.container_path}

RUN pip install --no-cache-dir -e . {deps}

# The agent works as an unprivileged user that owns the repository.
RUN useradd -m agent && chown -R agent:agent {p.container_path}
"""


def package(spec: TaskSpec, rep: Report, profile: RepoProfile, out_root: Path = TASKS) -> Path:
    if not rep.accepted:
        raise ValueError(f"refusing to package rejected task {spec.id}")
    d = out_root / profile.name / spec.id
    if d.exists():
        shutil.rmtree(d)
    (d / "environment").mkdir(parents=True)
    (d / "solution").mkdir()
    (d / "tests" / "hidden").mkdir(parents=True)

    # instruction ------------------------------------------------------------
    instruction = spec.instruction.strip() + f"""

---
**Environment.** The `{profile.name}` repository is checked out at `{profile.container_path}`
(version {profile.baseline_ref}, commit `{profile.baseline_sha[:12]}`) and installed in editable mode.
Implement the feature in the library source code. Existing tests must keep passing; do not
modify or delete existing tests (any changes to `{profile.tests_dir}/` are discarded before grading).
"""
    (d / "instruction.md").write_text(instruction, encoding="utf-8", newline="\n")

    # task.toml --------------------------------------------------------------
    collect = (f"mkdir -p /tmp/harbor && cd {profile.container_path} && git add -A "
               f"&& git diff --cached --binary {profile.baseline_sha} > {AGENT_PATCH}")
    toml = f"""schema_version = "1.4"
artifacts = [{_q(AGENT_PATCH)}]

[task]
name = {_q(f"{ORG}/{profile.name}-{spec.id}")}
version = "1.0.0"
description = {_q(spec.title)}
authors = []
keywords = {json.dumps([profile.name, profile.language, "feature-development", spec.category, *spec.tags])}

[metadata]
repository = {_q(profile.url)}
baseline_ref = {_q(profile.baseline_ref)}
baseline_sha = {_q(profile.baseline_sha)}
base_commit = {_q(profile.baseline_sha)}
license = {_q(profile.license)}
difficulty = {_q(spec.difficulty)}
category = {_q(spec.category)}
origin = {_q(spec.origin)}
generator = "innodata-task-factory"
fail_to_pass_tests = {len(rep.fail_to_pass)}
guard_tests = {len(rep.guards)}
pass_to_pass_tests = {rep.pass_to_pass_count}
mutation_score = {rep.mutation.get("score", 1.0)}
mutants_killed = {rep.mutation.get("killed", 0)}
mutants_total = {rep.mutation.get("total", 0)}

[verifier]
timeout_sec = 1800.0
environment_mode = "separate"

[[verifier.collect]]
command = {_q(collect)}
timeout_sec = 120.0

[agent]
timeout_sec = 3600.0
user = "agent"

[environment]
network_mode = "public"
build_timeout_sec = 900.0
os = "linux"
cpus = 2
memory_mb = 4096
"""
    (d / "task.toml").write_text(toml, encoding="utf-8", newline="\n")

    # environment ------------------------------------------------------------
    (d / "environment" / "Dockerfile").write_text(_repo_setup(profile), encoding="utf-8", newline="\n")

    # solution ---------------------------------------------------------------
    (d / "solution" / "solution.patch").write_text(rep.solution_patch, encoding="utf-8", newline="\n")
    (d / "solution" / "solve.sh").write_text(f"""#!/bin/bash
# Oracle: apply the validated reference implementation.
set -euo pipefail
cd {profile.container_path}
git apply --whitespace=nowarn /solution/solution.patch
""", encoding="utf-8", newline="\n")

    # verifier ---------------------------------------------------------------
    for t in spec.test_files:
        p = d / "tests" / "hidden" / t.path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t.content, encoding="utf-8", newline="\n")
    cfg = {
        "repo_path": profile.container_path,
        "baseline_sha": profile.baseline_sha,
        "tests_dir": profile.tests_dir,
        "protected": list(profile.protected),
        "hidden_tests": [t.path for t in spec.test_files],
        "fail_to_pass": rep.fail_to_pass,
        "guards": rep.guards,
        "agent_patch": AGENT_PATCH,
        "fail_to_pass_file": "fail_to_pass.json",
        "pass_to_pass_file": "pass_to_pass.json",
    }
    (d / "tests" / "task_config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    (d / "tests" / "fail_to_pass.json").write_text(
        json.dumps(rep.fail_to_pass, indent=2) + "\n", encoding="utf-8"
    )
    (d / "tests" / "pass_to_pass.json").write_text(
        json.dumps(sorted(baseline_results(profile)), indent=2) + "\n", encoding="utf-8"
    )
    shutil.copyfile(TEMPLATES / "grade.py", d / "tests" / "grade.py")
    (d / "tests" / "test.sh").write_text("""#!/bin/bash
# Grades the agent's change: hidden feature tests (fail-to-pass) + full regression suite
# (pass-to-pass). Writes /logs/verifier/reward.txt (1 or 0) and grading.json.
mkdir -p /logs/verifier
python3 /tests/grade.py || echo 0 > /logs/verifier/reward.txt
""", encoding="utf-8", newline="\n")
    (d / "tests" / "Dockerfile").write_text(_repo_setup(profile) + f"""
COPY . /tests/

# Record which tests pass on the pristine baseline *in this exact environment*.
RUN python -m pytest {profile.tests_dir} -p no:cacheprovider -q -o junit_family=xunit1 \\
      --junitxml=/tests/baseline.xml > /dev/null 2>&1 || true
""", encoding="utf-8", newline="\n")

    # README / evidence -------------------------------------------------------
    gates = "\n".join(f"| {g.name} | {'PASS' if g.passed else 'FAIL'} | {g.detail} |" for g in rep.gates)
    (d / "README.md").write_text(f"""# {spec.title}

- **Repository:** {profile.url} @ `{profile.baseline_sha}` ({profile.baseline_ref})
- **Difficulty:** {spec.difficulty} | **Category:** {spec.category} | **Origin:** {spec.origin}

## Validation evidence

| Gate | Result | Detail |
|---|---|---|
{gates}

Fail-to-pass tests: {len(rep.fail_to_pass)} | Pass-to-pass tests: {rep.pass_to_pass_count} |
Mutation score: {rep.mutation.get("score", "n/a")}
""", encoding="utf-8", newline="\n")
    return d
