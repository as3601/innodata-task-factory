"""Command line entry point:  python -m factory <command> ...

  baseline   compute (and cache) which tests pass at the baseline commit
  discover   print the repo map / extension points the generator uses
  generate   ask an LLM for new task specs (with a validate-and-repair loop)
  validate   run the validation gauntlet on spec files
  build      validate every spec for a repo, package the accepted ones as Harbor tasks
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .config import REPORTS, SPECS, TASKS, get_profile
from .spec import TaskSpec


def _spec_paths(args) -> list[Path]:
    if args.specs:
        return [Path(s) for s in args.specs]
    return sorted((SPECS / args.repo).glob("*.json"))


def cmd_baseline(args) -> None:
    from .validate import baseline_results
    passed = baseline_results(get_profile(args.repo), refresh=True)
    print(f"{len(passed)} tests pass at baseline")


def cmd_discover(args) -> None:
    from .discover import repo_map
    print(repo_map(get_profile(args.repo)))


def cmd_generate(args) -> None:
    from .generate import generate_batch
    generate_batch(get_profile(args.repo), n=args.n, provider=args.provider, model=args.model,
                   categories=args.category, difficulty=args.difficulty, repairs=args.repairs,
                   jobs=args.jobs)


def _validate_many(paths: list[Path], repo: str, mutation: bool, jobs: int):
    from .validate import baseline_results, validate
    profile = get_profile(repo)
    baseline_results(profile)  # warm cache once, before parallel workers
    specs = [TaskSpec.load(p) for p in paths]

    def one(spec):
        rep = validate(spec, profile, mutation=mutation)
        print(rep.summary(), flush=True)
        if not rep.accepted:
            print("    ->", rep.first_failure()[:300], flush=True)
        return spec, rep

    with ThreadPoolExecutor(max_workers=jobs) as ex:
        return list(ex.map(one, specs))


def cmd_validate(args) -> None:
    results = _validate_many(_spec_paths(args), args.repo, not args.no_mutation, args.jobs)
    sys.exit(0 if all(r.accepted for _, r in results) else 1)


def cmd_build(args) -> None:
    from .package import package
    from .report import write_summary
    profile = get_profile(args.repo)
    results = _validate_many(_spec_paths(args), args.repo, not args.no_mutation, args.jobs)
    built = []
    for spec, rep in results:
        if rep.accepted:
            built.append(package(spec, rep, profile))
    out = write_summary(profile, results)
    print(f"\n{len(built)}/{len(results)} tasks accepted -> {TASKS / profile.name}")
    print(f"summary: {out}")


def cmd_selftest(args) -> None:
    """Every negative control must be rejected, and at the gate it was designed to hit."""
    neg = SPECS / f"{args.repo}-negative"
    expect = json.loads((neg / "expectations.json").read_text(encoding="utf-8"))
    results = _validate_many(sorted(neg.glob("neg-*.json")), args.repo, True, args.jobs)
    ok = True
    lines = ["| Control | Injected defect | Expected gate | Caught by | Result |", "|---|---|---|---|---|"]
    for spec, rep in results:
        caught = next((g.name for g in rep.gates if not g.passed), None)
        exp = expect[spec.id]["expected_gate"]
        good = not rep.accepted and caught == exp
        ok &= good
        lines.append(f"| {spec.id} | {expect[spec.id]['defect']} | {exp} | {caught or 'NOT CAUGHT'} "
                     f"| {'PASS' if good else 'FAIL'} |")
    out = REPORTS / args.repo / "negative_controls.md"
    out.write_text("# Negative controls (the validator must reject these)\n\n" + "\n".join(lines) + "\n",
                   encoding="utf-8")
    print("\n".join(lines))
    sys.exit(0 if ok else 1)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="factory")
    ap.add_argument("--repo", default="click")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("baseline").set_defaults(fn=cmd_baseline)
    sub.add_parser("discover").set_defaults(fn=cmd_discover)
    st = sub.add_parser("selftest")
    st.add_argument("-j", "--jobs", type=int, default=3)
    st.set_defaults(fn=cmd_selftest)

    g = sub.add_parser("generate")
    g.add_argument("-n", type=int, default=3)
    g.add_argument("--provider", choices=["anthropic", "gemini"], default="anthropic")
    g.add_argument("--model", default=None)
    g.add_argument("--category", action="append", default=None)
    g.add_argument("--difficulty", choices=["easy", "medium", "hard"], default=None)
    g.add_argument("--repairs", type=int, default=2)
    g.add_argument("-j", "--jobs", type=int, default=1)
    g.set_defaults(fn=cmd_generate)

    for name, fn in (("validate", cmd_validate), ("build", cmd_build)):
        p = sub.add_parser(name)
        p.add_argument("specs", nargs="*")
        p.add_argument("--no-mutation", action="store_true")
        p.add_argument("-j", "--jobs", type=int, default=2)
        p.set_defaults(fn=fn)

    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
