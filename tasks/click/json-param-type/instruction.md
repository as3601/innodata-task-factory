# Add `JSON` Parameter Type

Command line interfaces frequently accept JSON payloads for structured configuration, API parameters, or nested data (e.g. `--payload '{"key": "value"}'`). Currently, developers often use `type=json.loads`, but this has several downsides:
1. If a Python default value such as `default={"a": 1}` or `default=[]` is provided, Click passes default values through the type converter, causing `json.loads` to raise a `TypeError`.
2. Invalid JSON produces generic or unhelpful usage errors without indicating that JSON was expected.
3. The parameter's metavar in help text defaults to `LOADS` instead of `JSON`.
4. There is no built-in mechanism to validate that the decoded JSON matches expected top-level types (such as requiring a JSON object/`dict` or array/`list`).

Add a `JSONParamType` class and a `JSON` singleton to `click` and `click.types`.

## Public API

- `click.types.JSONInfoDict`: A `TypedDict` subclass of `ParamTypeInfoDict` with the following field:
  - `expected_type: str | None`
- `click.types.JSONParamType(ParamType[t.Any])` (also exported from `click.JSONParamType`):
  - `name: str = "json"`
  - `__init__(self, expected_type: type[t.Any] | cabc.Sequence[type[t.Any]] | None = None) -> None`: Initialize the parameter type. If `expected_type` is passed as a sequence (such as a list), convert it to a `tuple`. Store it on `self.expected_type` as `type[t.Any] | tuple[type[t.Any], ...] | None`.
  - `expected_type: type[t.Any] | tuple[type[t.Any], ...] | None`: The configured expected type constraint.
  - `convert(self, value: t.Any, param: Parameter | None, ctx: Context | None) -> t.Any`: Convert `value` to a Python object via `json.loads` and validate against `expected_type`.
  - `to_info_dict(self) -> JSONInfoDict`: Returns the dictionary information including `param_type` (`"JSON"`), `name` (`"json"`), and `expected_type` (formatted type name string or `None`).
  - `__repr__(self) -> str`: Returns `"JSON"` when `expected_type is None`, or `f"JSON({expected})"` (e.g. `"JSON(dict)"` or `"JSON(dict, list)"`) when `expected_type` is set.
- `click.types.JSON` (also exported from `click.JSON`):
  - A pre-instantiated singleton: `JSON: t.Final[JSONParamType] = JSONParamType()`.
- `click.types.convert_type`:
  - When passed `click.JSONParamType` (the class itself), return the `click.JSON` singleton.

## Behaviour Rules

1. **Value Parsing**:
   - If `value` is an instance of `str` or `bytes`, decode it with `json.loads(value)`.
   - If `value` is not `str` or `bytes` (e.g. a Python `dict`, `list`, `int`, etc., passed as a default or programmatically), do not pass it to `json.loads`; use the value directly.
   - If `json.loads` raises `json.JSONDecodeError` or `UnicodeDecodeError`, fail by calling `self.fail(_("{value!r} is not valid JSON: {error}").format(value=value, error=e), param, ctx)`.
2. **Type Validation**:
   - If `self.expected_type` is not `None`:
     - Check whether the parsed value is an instance of `self.expected_type` (`isinstance(rv, self.expected_type)`).
     - If it is not, fail by calling `self.fail(_("JSON value {value!r} is of type {actual_type}, but expected {expected}.").format(value=value, actual_type=type(rv).__name__, expected=expected), param, ctx)`.
     - Here `actual_type` is `type(rv).__name__` (e.g. `"list"`, `"int"`, `"NoneType"`).
     - `expected` is the `__name__` of the single type (e.g. `"dict"`), or the comma-separated `__name__`s of the tuple of types in order (e.g. `"dict, list"`).
   - If `self.expected_type` is `None`, any valid JSON value (object, list, string, number, boolean, null) is accepted.
3. **Formatting & Metadata**:
   - `to_info_dict()` returns `{"param_type": "JSON", "name": "json", "expected_type": expected}` where `expected` is `None`, a single type name string (e.g. `"dict"`), or comma-separated type names (e.g. `"dict, list"`).
   - `__repr__()` returns `"JSON"` if `expected_type` is `None`, or `"JSON(dict)"`, `"JSON(dict, list)"`, etc.
   - Because `name = "json"`, Click's default metavar for parameters using this type is `JSON`.

## Unchanged

- Existing parameter types (`INT`, `FLOAT`, `STRING`, `BOOL`, `UUID`, `Path`, `File`, `Choice`, etc.) and their behaviors remain unchanged.

---
**Environment.** The `click` repository is checked out at `/app/click`
(version 8.5.1, commit `cf19179e8e2f`) and installed in editable mode.
Implement the feature in the library source code. Existing tests must keep passing; do not
modify or delete existing tests (any changes to `tests/` are discarded before grading).
