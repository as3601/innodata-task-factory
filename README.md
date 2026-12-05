# Innodata Coding Task Factory

A reusable pipeline that turns a pinned open-source repository into **validated,
Harbor-packaged feature-development tasks** for evaluating AI coding agents.

Target repository: [`pallets/click`](https://github.com/pallets/click) at tag **8.5.1**
(commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Task format: **Harbor 0.25.x**.

## The strategy: extension-point feature synthesis + an 8-gate validation gauntlet

```
 discover ──► generate ──► validate (8 gates) ──► package ──► harbor run
 repo map     LLM writes    reject or            Harbor task   oracle / real agents
 + ext.       spec: issue,  feed failure back    dir + grader
 points       ref patch,    to LLM (repair loop)
              hidden tests
```

1. **Discover**: an AST scan builds a map of the repo's public surface and its
   *extension points* (new `ParamType`s, options on existing types, Option/Argument
   behaviour, Command/Group features, help formatting, testing utils, termui helpers).
2. **Generate**: an LLM (Claude by default, Gemini optional) gets the repo map, the full
   source of the relevant modules, every existing task title (to avoid duplicates) and a
   seed example. It proposes **one** feature as a `TaskSpec` JSON: a GitHub-issue-style
   instruction, reference edits, and hidden pytest tests. Category and difficulty rotate
   for variety.
3. **Validate**: each spec runs through the gauntlet in an isolated git worktree:

| Gate | Checks | Why it matters |
|---|---|---|
| G0 static | well-formed spec, no edits to `tests/`, instruction does not leak hidden test names | stops trivial leaks |
| G1 applies | reference edits apply exactly to the baseline commit | task matches its stated starting version |
| G2 fail@base | ≥3 hidden tests **fail** on the untouched repo (tests that pass there become *guards*) | the feature is genuinely missing |
| G3 pass@ref | **all** hidden tests pass with the reference implementation | task is achievable and the reference is correct |
| G4 stable | identical results on re-run | no flaky grading |
| G5 regression | every test that passed at baseline still passes (2,350 click tests) | protects existing functionality |
| G6 mutation | hidden tests kill ≥70% of AST mutants of the *added* reference code | tests catch **incorrect** behaviour, not just missing behaviour |
| G7 spec-align | every new public name/attribute/argument the tests use appears in the instruction | the task is solvable from the instruction alone |

   A rejected LLM spec goes back to the model with the failing gate, surviving mutants and
   test output, so it can repair the spec (default: 2 repair rounds).
4. **Package**: accepted specs become Harbor task directories (see below).

## Proof the validator works: negative controls

`python -m factory selftest` validates six deliberately broken specs. Each must be
rejected at the gate it was designed to hit. Current result: **6/6 caught**
([reports/click/negative_controls.md](reports/click/negative_controls.md)).

| Injected defect | Caught by |
|---|---|
| tests only exercise behaviour that already exists | G2 fail@base |
| reference solution is subtly wrong | G3 pass@ref |
| instruction names the hidden test file | G0 static |
| reference solution breaks an unrelated feature | G5 regression |
| tests rely on a method the instruction never describes | G7 spec-align |
| tests only smoke-test the happy path (27% mutants killed) | G6 mutation |

## Proof the grader works: simulated agents

`scripts/test_grader_linux.sh <task-dir> work/click` runs a packaged task's real
`grade.py` on Linux against four simulated agents (no Docker needed):

| Simulated agent | Expected | hexcolor | intrange-step | path-extensions |
|---|---|---|---|---|
| oracle (reference patch) | 1 | 1 | 1 | 1 |
| no-op (changes nothing) | 0 | 0 | 0 | 0 |
| cheater (conftest.py that skips every test) | 0 | 0 | 0 | 0 |
| regressor (correct feature + breaks DateTime) | 0 | 0 | 0 | 0 |

## Current task set (9 accepted / 9 validated)

| Task | Difficulty | Category | Origin | F2P tests | Mutation score |
|---|---|---|---|---|---|
| hexcolor-param-type | easy | new-param-type | seed | 22 | 93% |
| ipaddress-param-type | easy | new-param-type | **Gemini API (automated, first attempt)** | 49 | 100% |
| result-check-helpers | easy | testing-utils | Claude (interactive) | 9 | 95% |
| intrange-step | medium | param-type-option | seed | 15 | 100% |
| path-allowed-extensions | medium | param-type-option | seed | 16 | 100% |
| choice-allow-prefix | medium | param-type-option | **Gemini API (automated, 1 repair round)** | 16 | 100% |
| style-hyperlinks | medium | termui-utils (2 modules) | Claude (interactive) | 17 | 100% |
| group-command-aliases | hard | command-group (cross-cutting) | Claude (interactive) | 17 | 97% |
| json-param-type | easy | new-param-type | Gemini API (automated, human repaired) | 20 | 100% |

Every task also keeps all 2,350 baseline-passing click tests green (2,410 in the Linux
container). "Claude (interactive)" specs were written through the same `TaskSpec`
interface the API generator uses and passed the identical gauntlet.

`choice-allow-prefix` was produced fully automatically by `python -m factory generate
--provider gemini`: the first attempt was **rejected at G3** (the reference solution failed
`test_exact_match_takes_priority_over_prefix`), the failure was fed back to the model, and the
repaired spec passed all 8 gates. This is the repair loop working end to end.

## Harbor end-to-end results (Docker, Harbor 0.25.0)

| Job | Agent | Tasks | Mean reward | Exceptions |
|---|---|---|---|---|
| `jobs/oracle-6` | oracle (reference solution) | 6 | **1.000** | 0 |
| `jobs/nop-6` | nop (does nothing) | 6 | **0.000** | 0 |
| `jobs/oracle-choice` | oracle | 1 (choice-allow-prefix) | **1.000** | 0 |
| `jobs/nop-choice` | nop | 1 (choice-allow-prefix) | **0.000** | 0 |
| `jobs/oracle-ipaddress` | oracle | 1 (ipaddress-param-type) | **1.000** | 0 |
| `jobs/nop-ipaddress` | nop | 1 (ipaddress-param-type) | **0.000** | 0 |
| `jobs/2026-12-05__07-38-29` | oracle | 1 (json-param-type) | **1.000** | 0 |
| `jobs/2026-12-05__07-41-16` | nop (does nothing) | 1 (json-param-type) | **0.000** | 0 |

`harbor lint` passes on all 9 tasks.

In the Linux verifier container the grader ran in `separate` mode, checked the 16 hidden
tests (15 fail-to-pass + 1 guard) and found 0 regressions across 2,410 baseline-passing tests.

## Harbor task layout (per task)

```
tasks/click/<task-id>/
├── instruction.md          # what the agent sees (+ repo path, version, commit)
├── task.toml               # Harbor config + provenance: baseline sha, difficulty, F2P/P2P counts, mutation score
├── environment/Dockerfile  # digest-pinned python image; click shallow-fetched at the baseline sha (no future history); non-root agent user
├── solution/solve.sh       # oracle: git apply solution.patch
├── solution/solution.patch
├── tests/Dockerfile        # SEPARATE verifier image: pristine baseline + baseline results recorded in this exact environment
├── tests/test.sh           # -> grade.py, writes /logs/verifier/reward.txt
├── tests/grade.py          # applies agent patch, restores tests/, runs hidden + full suite
├── tests/task_config.json
├── tests/fail_to_pass.json   # feature tests that fail at the baseline commit
├── tests/pass_to_pass.json   # existing baseline tests that must remain green
├── tests/hidden/...        # hidden feature tests (never in the agent image)
└── README.md               # validation evidence for this task
```

**Grading.** The agent's work is captured as a git diff (`[[verifier.collect]]`) and
carried to a separate verifier container as an artifact. The grader applies it to a
pristine checkout, **restores the original `tests/` directory** (an agent cannot pass by
editing or deleting tests), adds the hidden tests, and awards reward 1 only if every
fail-to-pass and guard test passes **and** no baseline-passing test regresses.

## Usage

```powershell
git clone https://github.com/pallets/click.git work/click
git -C work/click checkout cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
uv venv .venv --python 3.12
uv pip install --python .venv -e work/click pytest==9.2.0 anthropic google-genai
uv tool install "harbor>=0.25,<0.26"

.venv\Scripts\python seeds\click_seeds.py          # write hand-made seed specs
.venv\Scripts\python seeds\negative_controls.py    # write negative controls
.venv\Scripts\python -m factory baseline           # cache baseline test results
.venv\Scripts\python -m factory selftest           # prove the gauntlet rejects bad specs
.venv\Scripts\python -m factory generate -n 10 --provider anthropic   # needs ANTHROPIC_API_KEY
.venv\Scripts\python -m factory build              # validate all specs + package accepted ones
harbor lint tasks/click/*
harbor run -p tasks/click/<task-id> -a oracle      # needs Docker
```

Reports: `reports/click/summary.md` (batch), `reports/click/<task-id>.json` (per task).

Rejected LLM specs (or specs whose repair was cut short by an API outage) are kept in
`specs/click-rejected/`, so a later run can re-validate them with
`python -m factory validate specs/click-rejected/<id>.json` instead of discarding the work.

G7 ignores attributes that belong to standard-library classes the tests import (for example
`datetime.isoformat`). An early version wrongly rejected a Gemini spec, `datetime-tz`, for
calling `.isoformat()`. That false positive was found from the generation log and fixed, and
all six negative controls are still caught.

## Extending to another repository

Add a `RepoProfile` in `factory/config.py` (URL, baseline sha, test command, container
path, extension points) and category→source-file hints in `factory/discover.py`. For a
non-Python repo (zod / jsoncpp) the runner and mutator need a language adapter; the
spec format, gates, packager and grader flow stay the same.
