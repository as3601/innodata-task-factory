"""Negative controls: deliberately broken specs that the gauntlet MUST reject.

Each control is derived from a valid seed by injecting one specific defect, and
records the gate that is expected to catch it.  `python -m factory selftest`
runs them and fails if any defect slips through.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from click_seeds import SEEDS  # noqa: E402

from factory.config import SPECS  # noqa: E402
from factory.spec import Edit, TestFile  # noqa: E402

by_id = {s.id: s for s in SEEDS}
CONTROLS: list[tuple[object, str, str]] = []  # (spec, expected gate, defect)


def control(base_id: str, suffix: str, gate: str, defect: str):
    s = copy.deepcopy(by_id[base_id])
    s.id = f"neg-{suffix}"
    s.origin = "negative-control"
    CONTROLS.append((s, gate, defect))
    return s


# 1. Tests too weak to distinguish right from wrong implementations.
s = control("hexcolor-param-type", "weak-tests", "G6-mutation",
            "feature tests only smoke-test the happy path")
s.test_files = [TestFile(path="tests/test_feature_hex_weak.py", content='''import click


def test_exists():
    assert click.HexColor() is not None


def test_one_value():
    assert isinstance(click.HexColor().convert("#ffffff", None, None), tuple)


def test_name():
    assert click.HexColor().name
''')]

# 2. Reference implementation silently breaks existing behaviour.
s = control("intrange-step", "regression", "G5-regression",
            "reference solution also drops the default '%Y-%m-%d' DateTime format")
s.solution_edits = list(s.solution_edits) + [Edit(
    path="src/click/types.py",
    find='            "%Y-%m-%d",\n            "%Y-%m-%dT%H:%M:%S",\n',
    replace='            "%Y-%m-%dT%H:%M:%S",\n')]

# 3. Reference implementation is wrong (ignores case), so its own tests fail.
s = control("path-allowed-extensions", "buggy-reference", "G3-pass@ref",
            "reference solution forgets to lower-case the file name")
s.solution_edits = [
    Edit(e.path, e.find, e.replace.replace("os.fsdecode(rv).lower()", "os.fsdecode(rv)")
         if e.replace else e.replace, e.content)
    for e in s.solution_edits
]

# 4. "Feature" that already exists at the baseline commit: nothing to implement.
s = control("intrange-step", "already-implemented", "G2-fail@base",
            "tests only exercise clamp behaviour that already exists")
s.test_files = [TestFile(path="tests/test_feature_clamp_exists.py", content='''import click


def test_clamp_low():
    assert click.IntRange(0, 10, clamp=True).convert("-5", None, None) == 0


def test_clamp_high():
    assert click.IntRange(0, 10, clamp=True).convert("50", None, None) == 10


def test_in_range():
    assert click.IntRange(0, 10).convert("5", None, None) == 5


def test_describe():
    assert repr(click.IntRange(0, 10)) == "<IntRange 0<=x<=10>"
''')]

# 5. Hidden tests depend on an API the instruction never mentions.
s = control("hexcolor-param-type", "unspecified-api", "G7-spec-align",
            "tests call a method that the instruction never describes")
s.solution_edits = list(s.solution_edits)
s.solution_edits[0] = Edit(s.solution_edits[0].path, s.solution_edits[0].find,
                           s.solution_edits[0].replace.replace(
                               '    def __repr__(self) -> str:\n        return "HexColor"',
                               '    def to_css(self, rgb: tuple[int, int, int]) -> str:\n'
                               '        return "#{:02x}{:02x}{:02x}".format(*rgb)\n\n'
                               '    def __repr__(self) -> str:\n        return "HexColor"'))
s.test_files = list(s.test_files) + [TestFile(path="tests/test_feature_hex_css.py", content='''import click


def test_to_css():
    assert click.HexColor().to_css((255, 0, 170)) == "#ff00aa"
''')]

# 6. Instruction leaks the hidden test file.
s = control("hexcolor-param-type", "leaky-instruction", "G0-static",
            "instruction names the hidden test file")
s.instruction += "\nYour work will be checked by tests/test_feature_hex_color.py.\n"


def main() -> None:
    out = SPECS / "click-negative"
    expectations = {}
    for spec, gate, defect in CONTROLS:
        spec.save(out / f"{spec.id}.json")
        expectations[spec.id] = {"expected_gate": gate, "defect": defect}
    (out / "expectations.json").write_text(json.dumps(expectations, indent=2), encoding="utf-8")
    print(f"wrote {len(CONTROLS)} negative controls to {out}")


if __name__ == "__main__":
    main()
