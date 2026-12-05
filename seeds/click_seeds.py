"""Hand-written seed specs for click. They prove the pipeline end to end and serve
as few-shot examples for the LLM generator.  Run:  python seeds/click_seeds.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from factory.config import SPECS  # noqa: E402
from factory.spec import Edit, TaskSpec, TestFile  # noqa: E402

SEEDS: list[TaskSpec] = []

# --------------------------------------------------------------------------- #
# 1. EASY - new ParamType
# --------------------------------------------------------------------------- #
HEX_CLASS = '''class HexColor(ParamType[tuple[int, int, int]]):
    """Convert a hexadecimal color string such as ``#ff8800`` or ``#f80``
    into an ``(r, g, b)`` tuple of integers.

    .. versionadded:: 8.6
    """

    name = "hex color"

    def get_metavar(self, param: Parameter, ctx: Context) -> str:
        return "#RRGGBB"

    def convert(
        self, value: t.Any, param: Parameter | None, ctx: Context | None
    ) -> tuple[int, int, int]:
        if isinstance(value, tuple):
            if len(value) == 3 and all(
                isinstance(c, int) and not isinstance(c, bool) and 0 <= c <= 255
                for c in value
            ):
                return value
        elif isinstance(value, str):
            digits = value[1:] if value.startswith("#") else value
            if len(digits) in (3, 6) and all(
                c in "0123456789abcdefABCDEF" for c in digits
            ):
                if len(digits) == 3:
                    digits = "".join(c * 2 for c in digits)
                return (
                    int(digits[0:2], 16),
                    int(digits[2:4], 16),
                    int(digits[4:6], 16),
                )

        self.fail(
            _("{value!r} is not a valid hex color.").format(value=value), param, ctx
        )

    def __repr__(self) -> str:
        return "HexColor"


class BoolParamType(ParamType[bool]):'''

HEX_TESTS = '''import pytest

import click
from click.testing import CliRunner


def _cli(**kwargs):
    @click.command()
    @click.option("--color", type=click.HexColor(), **kwargs)
    def cli(color):
        click.echo(repr(color))

    return cli


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("#ff8800", (255, 136, 0)),
        ("ff8800", (255, 136, 0)),
        ("#FFFFFF", (255, 255, 255)),
        ("#000", (0, 0, 0)),
        ("#f0a", (255, 0, 170)),
        ("1a2B3c", (26, 43, 60)),
    ],
)
def test_valid_colors(raw, expected):
    result = CliRunner().invoke(_cli(), ["--color", raw])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == repr(expected)


@pytest.mark.parametrize(
    "raw", ["#ff88", "#gg0000", "", "#", "ff88001", "#12345", "red", "##fff", " #fff"]
)
def test_invalid_colors(raw):
    result = CliRunner().invoke(_cli(), ["--color", raw])
    assert result.exit_code == 2
    assert "is not a valid hex color" in result.output


def test_error_message_format():
    with pytest.raises(click.BadParameter, match=r"'#xyz' is not a valid hex color\\."):
        click.HexColor().convert("#xyz", None, None)


def test_tuple_passthrough():
    t = click.HexColor()
    assert t.convert((1, 2, 3), None, None) == (1, 2, 3)
    assert t.convert((0, 255, 0), None, None) == (0, 255, 0)
    for bad in [(1, 2, 300), (1, 2), (-1, 0, 0), (1.0, 2, 3), (True, 0, 0)]:
        with pytest.raises(click.BadParameter):
            t.convert(bad, None, None)


def test_other_types_rejected():
    with pytest.raises(click.BadParameter):
        click.HexColor().convert(0xFF8800, None, None)


def test_none_passthrough():
    assert click.HexColor()(None) is None


def test_metavar_in_help():
    result = CliRunner().invoke(_cli(), ["--help"])
    assert "--color #RRGGBB" in result.output


def test_info_dict_and_repr():
    t = click.HexColor()
    assert t.to_info_dict() == {"param_type": "HexColor", "name": "hex color"}
    assert repr(t) == "HexColor"


def test_default_value_is_converted():
    result = CliRunner().invoke(_cli(default="#0f0"), [])
    assert result.output.strip() == "(0, 255, 0)"
'''

SEEDS.append(TaskSpec(
    id="hexcolor-param-type",
    repo="click",
    title="Add a HexColor parameter type",
    difficulty="easy",
    category="new-param-type",
    tags=["types", "validation"],
    instruction="""# Add a `click.HexColor` parameter type

Command line tools often accept colors. Add a new parameter type, `HexColor`, that
converts hexadecimal color strings into RGB tuples. It must be importable as
`click.HexColor` (exported from the top-level `click` package) and live alongside
the other built-in types in `click.types`.

## Behaviour

`click.HexColor()` is used like any other type, e.g.
`@click.option("--color", type=click.HexColor())`.

**String input**
- Accept exactly 6 hex digits (`#RRGGBB`) or exactly 3 hex digits (`#RGB`), with an
  *optional* single leading `#`. Hex digits are case-insensitive.
- In the 3-digit form each digit is doubled: `#f0a` means `#ff00aa`.
- The converted value is a tuple of three `int`s: `"#ff8800"` -> `(255, 136, 0)`.
- Anything else is invalid, including surrounding whitespace, a doubled `#`,
  the wrong number of digits, or non-hex characters.

**Tuple input** (values that are already converted, e.g. Python defaults)
- A tuple of exactly three `int`s, each between 0 and 255 inclusive, is returned
  unchanged. `bool` values and floats are not accepted as components.

**Anything else** (wrong-length tuples, out-of-range components, integers, ...) is invalid.

## Errors
Invalid values must fail through the standard `ParamType.fail` mechanism (so the CLI
exits with a usage error, exit code 2) with the message:

    {value!r} is not a valid hex color.

for example `'#xyz' is not a valid hex color.`

## Metadata
- `name` is `"hex color"`, so `to_info_dict()` returns
  `{"param_type": "HexColor", "name": "hex color"}`.
- The metavar shown in help output is `#RRGGBB` (e.g. `--color #RRGGBB`).
- `repr(click.HexColor())` is `HexColor`.
""",
    solution_edits=[
        Edit(path="src/click/types.py", find="class BoolParamType(ParamType[bool]):", replace=HEX_CLASS),
        Edit(path="src/click/__init__.py",
             find="from .types import FloatRange as FloatRange\n",
             replace="from .types import FloatRange as FloatRange\nfrom .types import HexColor as HexColor\n"),
    ],
    test_files=[TestFile(path="tests/test_feature_hex_color.py", content=HEX_TESTS)],
))

# --------------------------------------------------------------------------- #
# 2. MEDIUM - extend an existing type without breaking it
# --------------------------------------------------------------------------- #
INTRANGE_OLD = '''    name = "integer range"

    def _clamp(self, bound: int, dir: t.Literal[1, -1], open: bool) -> int:'''

INTRANGE_NEW = '''    name = "integer range"

    def __init__(
        self,
        min: int | None = None,
        max: int | None = None,
        min_open: bool = False,
        max_open: bool = False,
        clamp: bool = False,
        step: int | None = None,
    ) -> None:
        super().__init__(
            min=min, max=max, min_open=min_open, max_open=max_open, clamp=clamp
        )

        if step is not None and (
            isinstance(step, bool) or not isinstance(step, int) or step < 1
        ):
            raise TypeError("step must be a positive integer.")

        self.step = step

    def convert(
        self,
        value: t.SupportsInt | t.SupportsIndex,
        param: Parameter | None,
        ctx: Context | None,
    ) -> int:
        rv = super().convert(value, param, ctx)

        if self.step is not None:
            anchor = self.min if self.min is not None else 0

            if (rv - anchor) % self.step != 0:
                self.fail(
                    _("{value} is not a multiple of {step} counting from {anchor}.").format(
                        value=rv, step=self.step, anchor=anchor
                    ),
                    param,
                    ctx,
                )

        return rv

    def _describe_range(self) -> str:
        rv = super()._describe_range()

        if self.step is not None:
            rv = f"{rv} step {self.step}"

        return rv

    def _clamp(self, bound: int, dir: t.Literal[1, -1], open: bool) -> int:'''

INTRANGE_TESTS = '''import pytest

import click
from click.testing import CliRunner


def run(type_, *args):
    @click.command()
    @click.option("--n", type=type_)
    def cli(n):
        click.echo(f"n={n!r}")

    return CliRunner().invoke(cli, list(args))


def test_aligned_value_accepted():
    r = run(click.IntRange(0, 100, step=5), "--n", "15")
    assert r.exit_code == 0, r.output
    assert "n=15" in r.output


def test_misaligned_value_rejected():
    r = run(click.IntRange(0, 100, step=5), "--n", "17")
    assert r.exit_code == 2
    assert "17 is not a multiple of 5 counting from 0." in r.output


def test_anchor_is_min():
    t = click.IntRange(1, 20, step=3)
    assert t.convert("4", None, None) == 4
    assert t.convert(1, None, None) == 1
    with pytest.raises(click.BadParameter, match="3 is not a multiple of 3 counting from 1"):
        t.convert("3", None, None)


def test_anchor_defaults_to_zero_without_min():
    t = click.IntRange(max=10, step=4)
    assert t.convert("-4", None, None) == -4
    assert t.convert("8", None, None) == 8
    with pytest.raises(click.BadParameter):
        t.convert("6", None, None)


def test_open_min_still_anchors_on_min():
    t = click.IntRange(0, 20, min_open=True, step=5)
    assert t.convert("5", None, None) == 5
    with pytest.raises(click.BadParameter, match="not in the range"):
        t.convert("0", None, None)


def test_step_one_accepts_everything_in_range():
    t = click.IntRange(0, 10, step=1)
    assert [t.convert(str(i), None, None) for i in range(11)] == list(range(11))


@pytest.mark.parametrize("bad", [0, -2, True, 2.5, "3"])
def test_invalid_step_raises_type_error(bad):
    with pytest.raises(TypeError, match="step must be a positive integer"):
        click.IntRange(0, 10, step=bad)


def test_range_error_takes_priority():
    r = run(click.IntRange(0, 10, step=5), "--n", "15")
    assert r.exit_code == 2
    assert "not in the range" in r.output
    assert "multiple" not in r.output


def test_clamp_then_check():
    t = click.IntRange(0, 10, step=5, clamp=True)
    assert t.convert("12", None, None) == 10
    assert t.convert("-3", None, None) == 0
    with pytest.raises(click.BadParameter):
        click.IntRange(0, 9, step=5, clamp=True).convert("100", None, None)


def test_help_and_repr_mention_step():
    r = run(click.IntRange(0, 100, step=5), "--help")
    assert "0<=x<=100 step 5" in r.output
    assert repr(click.IntRange(0, 100, step=5)) == "<IntRange 0<=x<=100 step 5>"


def test_default_behaviour_unchanged():
    t = click.IntRange(0, 10)
    assert t.step is None
    assert t.convert("3", None, None) == 3
    assert repr(t) == "<IntRange 0<=x<=10>"
    assert "step" not in t.to_info_dict()


def test_float_range_unaffected():
    with pytest.raises(TypeError):
        click.FloatRange(0, 1, step=1)
'''

SEEDS.append(TaskSpec(
    id="intrange-step",
    repo="click",
    title="Add a step constraint to IntRange",
    difficulty="medium",
    category="param-type-option",
    tags=["types", "ranges", "backward-compatibility"],
    instruction="""# Support a `step` constraint on `click.IntRange`

Users want options such as "port offset in multiples of 5" or "batch size in steps of 8".
Extend `click.IntRange` with a new keyword-only-in-practice argument `step`
(added after the existing `clamp` argument):

    click.IntRange(min=None, max=None, min_open=False, max_open=False, clamp=False, step=None)

## Rules
- `step=None` (the default) keeps today's behaviour exactly.
- `step` must be a positive `int` (`>= 1`). Anything else - `0`, negatives, floats,
  strings, or `bool` - raises `TypeError("step must be a positive integer.")` from the
  constructor. The value is stored on the instance as `.step`.
- Alignment is counted from an *anchor*: `min` when `min` is given (even if `min_open`
  is true), otherwise `0`. A value is valid only if `(value - anchor) % step == 0`.
  With no `min`, negative values are aligned the same way (e.g. `-4` is valid for `step=4`).
- The existing range check (and clamping, when `clamp=True`) happens **first**. Only a
  value that is in range (after any clamping) is checked for alignment. So an
  out-of-range value reports the usual "not in the range" error, and a clamped value
  must still be aligned or it fails.
- A misaligned value fails through `ParamType.fail` (usage error, exit code 2) with:

      {value} is not a multiple of {step} counting from {anchor}.

  e.g. `17 is not a multiple of 5 counting from 0.`
- When `step` is set, the range description used in help text and `repr` gets a
  ` step {step}` suffix: help shows `[0<=x<=100 step 5]` and
  `repr(click.IntRange(0, 100, step=5))` is `<IntRange 0<=x<=100 step 5>`.
- `to_info_dict()` output must not change (do not add a `step` key).
- `click.FloatRange` does **not** gain a `step` argument.
""",
    solution_edits=[Edit(path="src/click/types.py", find=INTRANGE_OLD, replace=INTRANGE_NEW)],
    test_files=[TestFile(path="tests/test_feature_intrange_step.py", content=INTRANGE_TESTS)],
))

# --------------------------------------------------------------------------- #
# 3. MEDIUM - new behaviour inside an existing, heavily-tested convert()
# --------------------------------------------------------------------------- #
PATH_TESTS = '''import pathlib

import pytest

import click
from click.testing import CliRunner


def make(**kwargs):
    @click.command()
    @click.argument("p", type=click.Path(**kwargs))
    def cli(p):
        click.echo(f"ok:{p}")

    return cli


def run(cli, *args):
    return CliRunner().invoke(cli, list(args))


def test_allowed_extension_accepted():
    r = run(make(extensions=[".csv", ".txt"]), "data.csv")
    assert r.exit_code == 0, r.output
    assert "ok:data.csv" in r.output


def test_dotless_and_case_insensitive():
    cli = make(extensions=["CSV"])
    assert run(cli, "REPORT.Csv").exit_code == 0
    assert run(cli, "report.csv").exit_code == 0


def test_disallowed_extension_rejected():
    r = run(make(extensions=[".csv", ".txt"]), "image.png")
    assert r.exit_code == 2
    assert "Path 'image.png' does not have an allowed extension (.csv, .txt)." in r.output


def test_message_uses_type_name():
    r = run(make(extensions=[".csv"], dir_okay=False), "x.json")
    assert "File 'x.json' does not have an allowed extension (.csv)." in r.output


def test_multi_part_extension():
    cli = make(extensions=[".tar.gz"])
    assert run(cli, "a.tar.gz").exit_code == 0
    assert run(cli, "a.gz").exit_code == 2


def test_bare_name_matching_extension_text_is_rejected():
    assert run(make(extensions=["csv"]), "csv").exit_code == 2


def test_checked_before_existence(tmp_path):
    r = run(make(extensions=[".csv"], exists=True), str(tmp_path / "missing.txt"))
    assert r.exit_code == 2
    assert "does not have an allowed extension" in r.output


def test_existing_file_with_good_extension(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("x")
    assert run(make(extensions=[".csv"], exists=True), str(f)).exit_code == 0


def test_existing_directory_skips_check(tmp_path):
    d = tmp_path / "folder"
    d.mkdir()
    assert run(make(extensions=[".csv"]), str(d)).exit_code == 0


def test_dash_skips_check_when_allowed():
    assert run(make(extensions=[".csv"], allow_dash=True), "-").exit_code == 0


def test_dash_checked_when_not_allowed():
    assert run(make(extensions=[".csv"]), "-").exit_code == 2


def test_attribute_normalised():
    assert click.Path(extensions=["CSV", ".Txt"]).extensions == (".csv", ".txt")
    assert click.Path(extensions="json").extensions == (".json",)
    assert click.Path().extensions is None


def test_empty_extensions_rejected():
    with pytest.raises(TypeError, match="extensions must not be empty"):
        click.Path(extensions=[])


def test_info_dict_unchanged():
    assert "extensions" not in click.Path(extensions=[".csv"]).to_info_dict()


def test_path_type_still_applied():
    t = click.Path(extensions=[".csv"], path_type=pathlib.Path)
    assert t.convert("a.csv", None, None) == pathlib.Path("a.csv")


def test_bytes_value():
    assert click.Path(extensions=[".csv"]).convert(b"a.csv", None, None) == b"a.csv"
    with pytest.raises(click.BadParameter):
        click.Path(extensions=[".csv"]).convert(b"a.png", None, None)
'''

SEEDS.append(TaskSpec(
    id="path-allowed-extensions",
    repo="click",
    title="Restrict click.Path values to allowed file extensions",
    difficulty="medium",
    category="param-type-option",
    tags=["types", "filesystem", "validation"],
    instruction="""# Allowed file extensions for `click.Path`

Add an `extensions` argument to `click.Path` so a CLI can require, for example, that an
input file is a `.csv`. It is added as the **last** parameter of `Path.__init__`
(after `executable`) and defaults to `None` (no restriction, today's behaviour).

## Configuration
- `extensions` may be a single string or a sequence of strings.
- Each entry is normalised to lower case with exactly one leading dot added if missing:
  `["CSV", ".Txt"]` -> `(".csv", ".txt")`; `"json"` -> `(".json",)`.
- The normalised tuple is stored as the `.extensions` attribute (`None` when unset).
- An empty sequence raises `TypeError("extensions must not be empty.")`.

## Validation (in `Path.convert`)
- A value is accepted when its file name, lower-cased, **ends with** one of the
  normalised extensions. Multi-part extensions such as `.tar.gz` therefore work, and a
  bare name like `csv` does not match `.csv`.
- The check runs **before** the existence/permission checks and also applies to paths
  that do not exist.
- It is skipped for the standard-stream dash (`-`) when that dash is accepted
  (`allow_dash=True` and files are allowed), and for paths that are existing directories.
- `bytes` values are supported (decode with `os.fsdecode` for the comparison).
- Failure goes through `ParamType.fail` (usage error, exit code 2) with:

      {Name} {filename!r} does not have an allowed extension ({extensions}).

  where `{Name}` is the type's name title-cased, exactly like the existing Path errors
  (`Path`, `File`, or `Directory`), `{filename}` is formatted with
  `click.utils.format_filename`, and `{extensions}` is the normalised extensions joined by
  `", "`. Example: `Path 'image.png' does not have an allowed extension (.csv, .txt).`

## Must not change
- `to_info_dict()` output (do not add an `extensions` key).
- `path_type` conversion still applies to accepted values.
""",
    solution_edits=[
        Edit(path="src/click/types.py",
             find="        path_type: type[_PathT_co] | None = None,\n        executable: bool = False,\n    ) -> None:\n",
             replace="        path_type: type[_PathT_co] | None = None,\n        executable: bool = False,\n"
                     "        extensions: str | cabc.Sequence[str] | None = None,\n    ) -> None:\n"),
        Edit(path="src/click/types.py",
             find="        self.type: type[_PathT_co] | None = path_type\n",
             replace="""        self.type: type[_PathT_co] | None = path_type
        self.extensions: tuple[str, ...] | None = None

        if extensions is not None:
            if isinstance(extensions, str):
                extensions = (extensions,)

            normalized = tuple(
                ext.lower() if ext.startswith(".") else f".{ext.lower()}"
                for ext in extensions
            )

            if not normalized:
                raise TypeError("extensions must not be empty.")

            self.extensions = normalized
"""),
        Edit(path="src/click/types.py",
             find="        if not is_dash:\n            if self.resolve_path:\n",
             replace="""        if not is_dash:
            if self.extensions is not None and not os.path.isdir(rv):
                if not os.fsdecode(rv).lower().endswith(self.extensions):
                    self.fail(
                        _(
                            "{name} {filename!r} does not have an allowed"
                            " extension ({extensions})."
                        ).format(
                            name=self.name.title(),
                            filename=format_filename(value),
                            extensions=", ".join(self.extensions),
                        ),
                        param,
                        ctx,
                    )

            if self.resolve_path:
"""),
    ],
    test_files=[TestFile(path="tests/test_feature_path_extensions.py", content=PATH_TESTS)],
))


def main() -> None:
    for s in SEEDS:
        out = SPECS / s.repo / f"{s.id}.json"
        s.save(out)
        print("wrote", out)


if __name__ == "__main__":
    main()
