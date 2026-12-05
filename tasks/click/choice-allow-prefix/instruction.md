# Add `allow_prefix` option to `click.Choice`

Many CLI tools allow users to abbreviate enumerated option or argument values to any unambiguous prefix (for example, passing `--action cr` instead of `--action create`, while rejecting `--action de` when both `delete` and `describe` are valid choices). Add opt-in unique prefix matching to `click.Choice`.

## Public API
- `Choice.__init__(self, choices: cabc.Iterable[_ValueT_co], case_sensitive: bool = True, allow_prefix: bool = False) -> None`: add the `allow_prefix` parameter, defaulting to `False`.
- `Choice.allow_prefix: bool`: store the configured flag as an instance attribute.
- `Choice.get_ambiguous_choice_message(self, value: t.Any, matches: cabc.Sequence[str], ctx: Context | None = None) -> str`: return the formatted error message when a prefix matches multiple choices.

## Behaviour Rules
- When `allow_prefix` is `False` (the default), `Choice.convert()` behaves identically to before and only accepts exact normalized matches.
- When `allow_prefix` is `True`:
  1. Normalize the incoming `value` and all choices via `self.normalize_choice(..., ctx=ctx)` (so both `case_sensitive=False` and `ctx.token_normalize_func` apply to prefix matching).
  2. **Exact match takes priority**: if any choice's normalized string equals the normalized input, immediately return that original choice—even if it is also a prefix of another choice (e.g. `Choice(["run", "runner"], allow_prefix=True)` given `"run"` returns `"run"`).
  3. **Empty input**: an empty normalized input (`""`) must **not** prefix-match choices; it only succeeds if `""` is itself an exact choice, and otherwise fails with `get_invalid_choice_message()`.
  4. **Prefix matching**: if no exact match is found and the normalized input is non-empty, find all choices (in declaration order) whose normalized string starts with (`startswith`) the normalized input:
     - If **exactly one** choice matches, return that original choice (preserving the original value type, such as `str`, `int`, or `enum.Enum`).
     - If **more than one** choice matches, call `self.fail(self.get_ambiguous_choice_message(value=value, matches=..., ctx=ctx), param=param, ctx=ctx)` where `matches` is the sequence of matching normalized choice strings in declaration order.
     - If **no** choice matches (including substring-only or suffix-only matches), call `self.fail(self.get_invalid_choice_message(value=value, ctx=ctx), param=param, ctx=ctx)`.
- `Choice.get_ambiguous_choice_message(self, value, matches, ctx=None)` formats `matches` with `", ".join(map(repr, matches))` and returns:
  `"{value!r} is ambiguous; matches {matches}."` (localized via `gettext`, e.g. `'de' is ambiguous; matches 'delete', 'describe'.`).
- `Choice.convert()` must continue to work when `param` and `ctx` are `None`.

## Unchanged
- `Choice.to_info_dict()`, `Choice.get_metavar()`, `Choice.get_missing_message()`, `Choice.shell_complete()`, and `Choice.__repr__()` must remain unchanged for backward compatibility.

---
**Environment.** The `click` repository is checked out at `/app/click`
(version 8.5.1, commit `cf19179e8e2f`) and installed in editable mode.
Implement the feature in the library source code. Existing tests must keep passing; do not
modify or delete existing tests (any changes to `tests/` are discarded before grading).
