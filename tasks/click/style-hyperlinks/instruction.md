# Clickable hyperlinks in `click.style`

Modern terminals support clickable links through the OSC 8 escape sequence. Add a
`link` keyword argument to `click.style` (it becomes the last parameter, after
`reset`), so that `click.secho("docs", link="https://...")` also works.

## Output format
When `link` is given, the text is wrapped in an OSC 8 hyperlink:

    ESC ] 8 ; ; <link> ESC \   <text>   ESC ] 8 ; ; ESC \

i.e. `"\x1b]8;;" + link + "\x1b\\" + text + "\x1b]8;;\x1b\\"`.
The hyperlink sits **inside** any color/style codes and **before** the final reset:

    click.style("docs", fg="red", link=URL)
    == "\x1b[31m" + "\x1b]8;;" + URL + "\x1b\\" + "docs" + "\x1b]8;;\x1b\\" + "\x1b[0m"

With `reset=False` no reset code is appended (as today). Non-string `text` is still
converted with `str()` first. Without `link`, output is unchanged.

## Validation
`link` must be a non-empty `str` containing no control characters (code points below
32, and 127). Anything else raises `ValueError("Invalid hyperlink target.")`. Other
characters, including spaces, `;` and non-ASCII, are passed through unchanged.

## Stripping
`click.unstyle()` and the automatic stripping done by `click.echo` when output is not a
terminal must also remove OSC 8 hyperlink sequences, leaving just the visible text.
Both terminators must be handled: `ESC \` and BEL (`\x07`), and the optional parameter
field (e.g. `ESC]8;id=1;URL ESC\`) may be non-empty. When color is forced
(`color=True`), the sequences are kept.

---
**Environment.** The `click` repository is checked out at `/app/click`
(version 8.5.1, commit `cf19179e8e2f`) and installed in editable mode.
Implement the feature in the library source code. Existing tests must keep passing; do not
modify or delete existing tests (any changes to `tests/` are discarded before grading).
