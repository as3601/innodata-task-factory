# Add `IPAddress` parameter type

Command-line tools frequently accept IPv4 or IPv6 addresses (for example `--host`, `--bind`, or allowlist arguments). Currently users must manually parse strings with the standard library `ipaddress` module or write a custom `ParamType` subclass. Add a built-in `IPAddress` parameter type in `click.types` and export it from the top-level `click` package.

## Public API
- `click.IPAddress` (re-exported from `click.types.IPAddress`): a `ParamType` subclass (`ParamType[ipaddress.IPv4Address | ipaddress.IPv6Address]`).
- `click.types.IPAddressInfoDict`: a `ParamTypeInfoDict` subclass (`TypedDict`) with field `version: t.Literal[4, 6] | None`.
- `IPAddress.__init__(self, version: t.Literal[4, 6] | None = None) -> None`:
  - `version`: optional IP version constraint (`None`, `4`, or `6`).
  - Store `self.version = version`.
  - Set `self.name` to:
    - `"ip address"` when `version is None`
    - `"ipv4 address"` when `version == 4`
    - `"ipv6 address"` when `version == 6`
  - If `version` is not `None`, `4`, or `6` (including non-`int` values such as `bool`, `float`, or `str`), raise `ValueError` with the exact message:
    `f"Invalid IP version {version!r}; expected 4, 6, or None."`
- `IPAddress.to_info_dict(self) -> IPAddressInfoDict`:
  - Return `{"version": self.version, **super().to_info_dict()}` (so `param_type` is `"IPAddress"`, `name` is `self.name`, and `version` is `self.version`).
- `IPAddress.get_metavar(self, param: Parameter, ctx: Context) -> str`:
  - Return `"IPV4"` when `version == 4`, `"IPV6"` when `version == 6`, and `"IP"` when `version is None`.
- `IPAddress.convert(self, value: t.Any, param: Parameter | None, ctx: Context | None) -> ipaddress.IPv4Address | ipaddress.IPv6Address`
- `IPAddress.__repr__(self) -> str`:
  - Return `"IPAddress()"` when `version is None`, or `f"IPAddress(version={self.version!r})"` when `version` is `4` or `6`.

## Behaviour Rules
- Calling an `IPAddress` instance with `None` returns `None` (via `ParamType.__call__`).
- `IPAddress.convert()` must work when `param` and `ctx` are `None`.
- Already-parsed address objects:
  - If `value` is an `ipaddress.IPv4Address`: return it unchanged when `version` is `None` or `4`; otherwise fail.
  - If `value` is an `ipaddress.IPv6Address`: return it unchanged when `version` is `None` or `6`; otherwise fail.
- String values:
  - Strip leading and trailing whitespace before parsing.
  - Parse with `ipaddress.ip_address(...)` when `version is None`, `ipaddress.IPv4Address(...)` when `version == 4`, and `ipaddress.IPv6Address(...)` when `version == 6`.
  - Reject CIDR network notation (e.g. `"192.168.1.0/24"`) and malformed strings.
- Non-string, non-address values (such as `int`, `bytes`, `bool`, or arbitrary objects) must be rejected and fail validation rather than being interpreted as packed integers or bytes.
- On any invalid value or version mismatch, call:
  `self.fail(_("{value!r} is not a valid {name}.").format(value=value, name=self.name), param=param, ctx=ctx)`
  using the original `value` passed to `convert`.
- Import `ipaddress` lazily inside `convert()` (and under `if typing.TYPE_CHECKING:` for type annotations) so importing `click` does not eagerly import `ipaddress`.

## Unchanged
- Existing `ParamType` classes, singleton instances (`STRING`, `INT`, `FLOAT`, `BOOL`, `UUID`, `UNPROCESSED`), and `convert_type()` must remain unchanged.

---
**Environment.** The `click` repository is checked out at `/app/click`
(version 8.5.1, commit `cf19179e8e2f`) and installed in editable mode.
Implement the feature in the library source code. Existing tests must keep passing; do not
modify or delete existing tests (any changes to `tests/` are discarded before grading).
