"""Aggregate validation evidence across a batch into reports/<repo>/summary.{md,json}."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from .config import REPORTS, RepoProfile


def write_summary(profile: RepoProfile, results) -> Path:
    rows, data = [], []
    gate_fail = Counter()
    for spec, rep in results:
        for g in rep.gates:
            if not g.passed:
                gate_fail[g.name] += 1
        ms = rep.mutation.get("score")
        rows.append(
            f"| {spec.id} | {spec.difficulty} | {spec.category} | {'ACCEPT' if rep.accepted else 'REJECT'} "
            f"| {len(rep.fail_to_pass)} | {rep.pass_to_pass_count} "
            f"| {'' if ms is None else f'{ms:.0%}'} | {rep.first_failure()[:120].replace('|', '/')} |"
        )
        data.append({"id": spec.id, "difficulty": spec.difficulty, "category": spec.category,
                     "origin": spec.origin, "accepted": rep.accepted,
                     "fail_to_pass": len(rep.fail_to_pass), "pass_to_pass": rep.pass_to_pass_count,
                     "mutation": rep.mutation, "gates": [g.__dict__ for g in rep.gates]})
    accepted = sum(r.accepted for _, r in results)
    md = f"""# Validation summary: {profile.name} @ {profile.baseline_ref} (`{profile.baseline_sha[:12]}`)

Accepted **{accepted} / {len(results)}** specs.
Rejections by first failing gate: {dict(gate_fail) or "none"}

| Task | Difficulty | Category | Verdict | F2P | P2P | Mutation | First failure |
|---|---|---|---|---|---|---|---|
""" + "\n".join(rows) + "\n"
    out = REPORTS / profile.name / "summary.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    (out.with_suffix(".json")).write_text(json.dumps(data, indent=2), encoding="utf-8")
    return out
