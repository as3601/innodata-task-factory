# Allowed file extensions for `click.Path`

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

---
**Environment.** The `click` repository is checked out at `/app/click`
(version 8.5.1, commit `cf19179e8e2f`) and installed in editable mode.
Implement the feature in the library source code. Existing tests must keep passing; do not
modify or delete existing tests (any changes to `tests/` are discarded before grading).
