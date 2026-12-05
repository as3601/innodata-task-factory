# Convenience helpers on `click.testing.Result`

Tests written with `CliRunner` repeat the same boilerplate (`assert result.exit_code == 0,
result.output`, `result.output.splitlines()`). Add these members to
`click.testing.Result`:

## `ok` (property, `bool`)
`True` when `exit_code == 0` **and** `exception is None`, otherwise `False`.

## `output_lines`, `stdout_lines`, `stderr_lines` (properties, `list[str]`)
`self.output.splitlines()`, `self.stdout.splitlines()` and `self.stderr.splitlines()`
respectively. They are `[]` when there was no output.

## `check_returncode()` (method)
Modelled on `subprocess.CompletedProcess.check_returncode`:
- If `ok` is true, return the result itself (so calls can be chained).
- Otherwise raise `AssertionError` with exactly this message:

      Command exited with code {exit_code}{detail}.
      Output:
      {output}

  where `{output}` is `self.output` as-is, and `{detail}` is
  ` (exception: {exception!r})` when `exception` is set and is **not** a `SystemExit`,
  otherwise empty. Example: `"Command exited with code 3.\nOutput:\none\n"`, or
  `"Command exited with code 1 (exception: RuntimeError('kaput')).\nOutput:\n..."`.

---
**Environment.** The `click` repository is checked out at `/app/click`
(version 8.5.1, commit `cf19179e8e2f`) and installed in editable mode.
Implement the feature in the library source code. Existing tests must keep passing; do not
modify or delete existing tests (any changes to `tests/` are discarded before grading).
