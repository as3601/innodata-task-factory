# Add a `click.HexColor` parameter type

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

---
**Environment.** The `click` repository is checked out at `/app/click`
(version 8.5.1, commit `cf19179e8e2f`) and installed in editable mode.
Implement the feature in the library source code. Existing tests must keep passing; do not
modify or delete existing tests (any changes to `tests/` are discarded before grading).
