"""Specs authored interactively by Claude (claude-opus-5-5) through the same TaskSpec
interface the API generator uses. They go through the identical 8-gate gauntlet.
Run:  python seeds/click_authored.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from factory.config import SPECS  # noqa: E402
from factory.spec import Edit, TaskSpec, TestFile  # noqa: E402

ORIGIN = "llm:claude-opus-5-5 (interactive)"
SPECS_OUT: list[TaskSpec] = []

# --------------------------------------------------------------------------- #
# MEDIUM, 2 modules - terminal hyperlinks (OSC 8) in click.style + stripping
# --------------------------------------------------------------------------- #
LINK_TESTS = r'''import pytest

import click
from click.testing import CliRunner

URL = "https://click.palletsprojects.com"
OPEN = f"\x1b]8;;{URL}\x1b\\"
CLOSE = "\x1b]8;;\x1b\\"


def test_plain_link():
    assert click.style("docs", link=URL) == f"{OPEN}docs{CLOSE}\x1b[0m"


def test_link_inside_style_codes():
    assert click.style("docs", fg="red", bold=True, link=URL) == (
        f"\x1b[31m\x1b[1m{OPEN}docs{CLOSE}\x1b[0m"
    )


def test_link_without_reset():
    assert click.style("docs", link=URL, reset=False) == f"{OPEN}docs{CLOSE}"


def test_non_string_text():
    assert click.style(42, link=URL) == f"{OPEN}42{CLOSE}\x1b[0m"


def test_no_link_unchanged():
    assert click.style("a", fg="red") == "\x1b[31ma\x1b[0m"


@pytest.mark.parametrize(
    "bad", ["", "https://a.io/\nx", "https://a.io/\x1b", "x\x07", "x\x7f", "\x00", 123, b"https://a.io"]
)
def test_invalid_links_rejected(bad):
    with pytest.raises(ValueError, match="Invalid hyperlink target"):
        click.style("docs", link=bad)


def test_non_control_characters_allowed():
    for link in ["https://a.io/a b", "https://a.io/?q=1;2", "file:///tmp/ü"]:
        assert click.style("t", link=link).startswith(f"\x1b]8;;{link}\x1b\\")


def test_unstyle_removes_hyperlinks():
    assert click.unstyle(click.style("docs", fg="green", link=URL)) == "docs"
    assert click.unstyle(click.style("d", link="https://a.io/?q=1;2")) == "d"


def test_unstyle_bel_terminated_and_params():
    assert click.unstyle("\x1b]8;;http://a\x07t\x1b]8;;\x07") == "t"
    assert click.unstyle("\x1b]8;id=1;http://a\x1b\\t\x1b]8;;\x1b\\") == "t"
    assert click.unstyle("a\x1b]8;;http://x\x1b\\b\x1b]8;;\x1b\\c") == "abc"


def test_secho_strips_link_when_not_a_terminal():
    @click.command()
    def cli():
        click.secho("docs", link=URL)

    assert CliRunner().invoke(cli).output == "docs\n"


def test_link_kept_when_color_forced():
    @click.command()
    def cli():
        click.secho("docs", link=URL)

    out = CliRunner().invoke(cli, color=True).output
    assert out == f"{OPEN}docs{CLOSE}\x1b[0m\n"
'''

SPECS_OUT.append(TaskSpec(
    id="style-hyperlinks",
    repo="click",
    title="Terminal hyperlinks (OSC 8) in click.style",
    difficulty="medium",
    category="termui-utils",
    tags=["termui", "ansi", "multi-module"],
    origin=ORIGIN,
    instruction=r"""# Clickable hyperlinks in `click.style`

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
""",
    solution_edits=[
        Edit(path="src/click/termui.py",
             find="    strikethrough: bool | None = None,\n    reset: bool = True,\n) -> str:",
             replace="    strikethrough: bool | None = None,\n    reset: bool = True,\n"
                     "    link: str | None = None,\n) -> str:"),
        Edit(path="src/click/termui.py",
             find="    if not isinstance(text, str):\n        text = str(text)\n\n    bits = []\n",
             replace="""    if not isinstance(text, str):
        text = str(text)

    if link is not None:
        if (
            not isinstance(link, str)
            or not link
            or any(ord(c) < 32 or ord(c) == 127 for c in link)
        ):
            raise ValueError("Invalid hyperlink target.")

        text = f"\\033]8;;{link}\\033\\\\{text}\\033]8;;\\033\\\\"

    bits = []
"""),
        Edit(path="src/click/_compat.py",
             find='_ansi_re = re.compile(r"\\033\\[[0-?]*[ -/]*[@-~]")',
             replace='_ansi_re = re.compile(\n    r"\\033\\[[0-?]*[ -/]*[@-~]"\n'
                     '    r"|\\033\\]8;[^\\033\\007]*;[^\\033\\007]*(?:\\033\\\\|\\007)"\n)'),
    ],
    test_files=[TestFile(path="tests/test_feature_style_links.py", content=LINK_TESTS)],
))

# --------------------------------------------------------------------------- #
# HARD, cross-cutting - command aliases for Group
# --------------------------------------------------------------------------- #
ALIAS_TESTS = r'''import pytest

import click
from click.testing import CliRunner


def make():
    @click.group()
    @click.pass_context
    def cli(ctx):
        click.echo(f"sub={ctx.invoked_subcommand}")

    @cli.command("list", aliases=["ls", "l"])
    def list_cmd():
        """List things."""
        click.echo("listing")

    @cli.command()
    def remove():
        """Remove things."""
        click.echo("removing")

    return cli


@pytest.mark.parametrize("name", ["list", "ls", "l"])
def test_invoke_by_name_or_alias(name):
    r = CliRunner().invoke(make(), [name])
    assert r.exit_code == 0, r.output
    assert "listing" in r.output


def test_invoked_subcommand_is_canonical():
    r = CliRunner().invoke(make(), ["ls"])
    assert "sub=list" in r.output


def test_subcommand_usage_uses_canonical_name():
    r = CliRunner().invoke(make(), ["ls", "--help"])
    assert "Usage: cli list [OPTIONS]" in r.output


def test_help_lists_aliases():
    out = CliRunner().invoke(make(), ["--help"]).output
    line = next(ln for ln in out.splitlines() if "list (ls, l)" in ln)
    assert "List things." in line
    remove_line = next(ln for ln in out.splitlines() if "remove" in ln)
    assert "(" not in remove_line


def test_registry():
    cli = make()
    assert cli.command_aliases == {"ls": "list", "l": "list"}
    ctx = click.Context(cli)
    assert cli.list_commands(ctx) == ["list", "remove"]
    assert cli.get_command(ctx, "ls") is cli.commands["list"]
    assert cli.get_command(ctx, "nope") is None
    assert set(cli.to_info_dict(ctx)["commands"]) == {"list", "remove"}


def test_add_command_with_aliases():
    cli = make()
    cli.add_command(click.Command("status", callback=lambda: click.echo("ok")), aliases=["st"])
    assert CliRunner().invoke(cli, ["st"]).output.endswith("ok\n")
    assert cli.command_aliases["st"] == "status"


@pytest.mark.parametrize(
    ("name", "aliases"),
    [("new", ["remove"]), ("new", ["ls"]), ("new", ["new"]), ("new", ["n", "n"])],
)
def test_alias_conflicts(name, aliases):
    cli = make()
    with pytest.raises(ValueError, match="conflicts with an existing command or alias"):
        cli.add_command(click.Command(name), aliases=aliases)
    assert name not in cli.commands
    assert "n" not in cli.command_aliases


def test_command_name_conflicting_with_alias():
    cli = make()
    with pytest.raises(ValueError, match="Command name 'ls' conflicts with an existing alias"):
        cli.add_command(click.Command("ls"))
    assert "ls" not in cli.commands


def test_string_aliases_rejected():
    cli = make()
    with pytest.raises(TypeError, match="aliases must be a sequence of strings"):
        cli.add_command(click.Command("x"), aliases="xy")
    assert "x" not in cli.commands


def test_suggestions_include_aliases():
    with pytest.raises(click.NoSuchCommand) as ei:
        make().main(["lsx"], standalone_mode=False)
    assert "ls" in ei.value.possibilities


def test_chain_mode_with_aliases():
    @click.group(chain=True)
    def cli():
        pass

    @cli.command(aliases=["x"])
    def alpha():
        click.echo("alpha")

    @cli.command()
    def beta():
        click.echo("beta")

    r = CliRunner().invoke(cli, ["x", "beta"])
    assert r.output == "alpha\nbeta\n"


def test_group_without_aliases_unchanged():
    @click.group()
    def cli():
        pass

    @cli.command()
    def a():
        """Do a."""

    assert cli.command_aliases == {}
    out = CliRunner().invoke(cli, ["--help"]).output
    assert "  a  Do a." in out
'''

SPECS_OUT.append(TaskSpec(
    id="group-command-aliases",
    repo="click",
    title="Command aliases for click.Group",
    difficulty="hard",
    category="command-group",
    tags=["core", "groups", "help", "cross-cutting"],
    origin=ORIGIN,
    instruction="""# Command aliases for `click.Group`

Users want short aliases for subcommands, e.g. `cli ls` as an alias for `cli list`.
Add first-class alias support to `click.Group`.

## API
- `Group.add_command(cmd, name=None, aliases=None)`: new optional `aliases`, a sequence
  of strings registered as alternative names for the command being added.
- `@group.command(..., aliases=[...])` accepts the same argument and passes it through
  to `add_command` (it must not be forwarded to the `Command` constructor).
- New attribute `Group.command_aliases: dict[str, str]` mapping each alias to the
  canonical command name, in registration order. It is `{}` for a group without aliases.

## Validation (all checks happen before anything is registered)
- If `aliases` is a `str`, raise `TypeError("aliases must be a sequence of strings.")`.
- An alias equal to the command's own name, to any registered command name, to any
  existing alias, or repeated within the same `aliases` list raises
  `ValueError("Alias {alias!r} conflicts with an existing command or alias.")`.
- Registering a command whose name is an existing alias raises
  `ValueError("Command name {name!r} conflicts with an existing alias.")`.
- When validation fails, neither the command nor any of its aliases is registered.

## Resolution
- `Group.get_command(ctx, name)` returns the command for a canonical name or an alias,
  otherwise `None`.
- When a command is invoked through an alias, the **canonical** name is used from then
  on: `ctx.invoked_subcommand` is the canonical name and the subcommand's usage line
  shows it (`Usage: cli list [OPTIONS]` even when run as `cli ls --help`). This also
  works for chained groups.
- For an unknown command, the "did you mean" suggestions in `click.NoSuchCommand`
  (its `possibilities`) consider aliases as well as command names.

## Unchanged
- `list_commands()` and `to_info_dict()` list canonical names only.

## Help output
In the group's help "Commands" section, a command with aliases is shown as its name
followed by the aliases in parentheses, comma-separated, in registration order:
`list (ls, l)  List things.`. Commands without aliases are displayed exactly as before.
""",
    solution_edits=[
        Edit(path="src/click/core.py",
             find="        #: The registered subcommands by their exported names.\n        self.commands = commands\n",
             replace="        #: The registered subcommands by their exported names.\n        self.commands = commands\n"
                     "        #: Maps alias names to the canonical names of registered subcommands.\n"
                     "        self.command_aliases: dict[str, str] = {}\n"),
        Edit(path="src/click/core.py",
             find='''    def add_command(self, cmd: Command, name: str | None = None) -> None:
        """Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.
        """
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        _check_nested_chain(self, name, cmd, register=True)
        self.commands[name] = cmd
''',
             replace='''    def add_command(
        self,
        cmd: Command,
        name: str | None = None,
        aliases: cabc.Sequence[str] | None = None,
    ) -> None:
        """Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.

        :param aliases: Alternative names the command can be invoked by.
        """
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        if isinstance(aliases, str):
            raise TypeError("aliases must be a sequence of strings.")
        if name in self.command_aliases:
            raise ValueError(
                f"Command name {name!r} conflicts with an existing alias."
            )
        seen: set[str] = set()
        for alias in aliases or ():
            if (
                alias == name
                or alias in seen
                or alias in self.commands
                or alias in self.command_aliases
            ):
                raise ValueError(
                    f"Alias {alias!r} conflicts with an existing command or alias."
                )
            seen.add(alias)
        _check_nested_chain(self, name, cmd, register=True)
        self.commands[name] = cmd
        for alias in aliases or ():
            self.command_aliases[alias] = name
'''),
        Edit(path="src/click/core.py",
             find='''        def decorator(f: t.Callable[..., t.Any]) -> Command:
            cmd: Command = command(*args, **kwargs)(f)
            self.add_command(cmd)
            return cmd
''',
             replace='''        aliases = kwargs.pop("aliases", None)

        def decorator(f: t.Callable[..., t.Any]) -> Command:
            cmd: Command = command(*args, **kwargs)(f)
            self.add_command(cmd, aliases=aliases)
            return cmd
'''),
        Edit(path="src/click/core.py",
             find='''        object if it exists or returns ``None``.
        """
        return self.commands.get(cmd_name)
''',
             replace='''        object if it exists or returns ``None``. Aliases are resolved too.
        """
        cmd = self.commands.get(cmd_name)
        if cmd is None and cmd_name in self.command_aliases:
            cmd = self.commands.get(self.command_aliases[cmd_name])
        return cmd
'''),
        Edit(path="src/click/core.py",
             find='''            commands.append((subcommand, cmd))

        # allow for 3 times the default spacing''',
             replace='''            aliases = [a for a, n in self.command_aliases.items() if n == subcommand]
            if aliases:
                subcommand = f"{subcommand} ({', '.join(aliases)})"
            commands.append((subcommand, cmd))

        # allow for 3 times the default spacing'''),
        Edit(path="src/click/core.py",
             find='''            cmd = self.get_command(ctx, cmd_name)

        # If we don't find the command we want to show an error message''',
             replace='''            cmd = self.get_command(ctx, cmd_name)

        # Continue with the canonical name when invoked through an alias.
        if (
            cmd is not None
            and cmd_name not in self.commands
            and cmd_name in self.command_aliases
        ):
            cmd_name = self.command_aliases[cmd_name]

        # If we don't find the command we want to show an error message'''),
        Edit(path="src/click/core.py",
             find="            raise NoSuchCommand(cmd_name, possibilities=self.commands, ctx=ctx)",
             replace="            raise NoSuchCommand(\n                cmd_name,\n"
                     "                possibilities=[*self.commands, *self.command_aliases],\n"
                     "                ctx=ctx,\n            )"),
    ],
    test_files=[TestFile(path="tests/test_feature_group_aliases.py", content=ALIAS_TESTS)],
))


# --------------------------------------------------------------------------- #
# EASY - CliRunner Result conveniences
# --------------------------------------------------------------------------- #
RESULT_TESTS = r'''import pytest

import click
from click.testing import CliRunner


@click.command()
@click.option("--code", type=int, default=0)
@click.option("--boom", is_flag=True)
def cli(code, boom):
    click.echo("one")
    click.echo("two", err=True)
    click.echo("three")
    if boom:
        raise RuntimeError("kaput")
    raise SystemExit(code)


def test_ok_true_on_success():
    assert CliRunner().invoke(cli).ok is True


def test_ok_false_on_nonzero_exit():
    assert CliRunner().invoke(cli, ["--code", "3"]).ok is False


def test_ok_false_on_exception():
    assert CliRunner().invoke(cli, ["--boom"]).ok is False


def test_lines():
    r = CliRunner().invoke(cli)
    assert r.output_lines == ["one", "two", "three"]
    assert r.stdout_lines == ["one", "three"]
    assert r.stderr_lines == ["two"]


def test_lines_empty():
    @click.command()
    def quiet():
        pass

    r = CliRunner().invoke(quiet)
    assert r.output_lines == [] and r.stdout_lines == [] and r.stderr_lines == []


def test_check_returncode_success_returns_self():
    r = CliRunner().invoke(cli)
    assert r.check_returncode() is r


def test_check_returncode_failure_message():
    r = CliRunner().invoke(cli, ["--code", "3"])
    with pytest.raises(AssertionError) as ei:
        r.check_returncode()
    assert str(ei.value) == "Command exited with code 3.\nOutput:\none\ntwo\nthree\n"


def test_check_returncode_reports_exception():
    r = CliRunner().invoke(cli, ["--boom"])
    with pytest.raises(AssertionError) as ei:
        r.check_returncode()
    msg = str(ei.value)
    assert msg.startswith("Command exited with code 1 (exception: RuntimeError('kaput')).\n")
    assert msg.endswith("Output:\none\ntwo\nthree\n")


def test_check_returncode_system_exit_not_reported_as_exception():
    r = CliRunner().invoke(cli, ["--code", "2"])
    with pytest.raises(AssertionError, match=r"^Command exited with code 2\.\n"):
        r.check_returncode()
'''

SPECS_OUT.append(TaskSpec(
    id="result-check-helpers",
    repo="click",
    title="Convenience helpers on click.testing.Result",
    difficulty="easy",
    category="testing-utils",
    tags=["testing", "cli-runner"],
    origin=ORIGIN,
    instruction="""# Convenience helpers on `click.testing.Result`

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
  otherwise empty. Example: `"Command exited with code 3.\\nOutput:\\none\\n"`, or
  `"Command exited with code 1 (exception: RuntimeError('kaput')).\\nOutput:\\n..."`.
""",
    solution_edits=[Edit(
        path="src/click/testing.py",
        find='''    def __repr__(self) -> str:
        exc_str = repr(self.exception) if self.exception else "okay"''',
        replace='''    @property
    def ok(self) -> bool:
        """``True`` if the command exited with code 0 and raised no exception."""
        return self.exit_code == 0 and self.exception is None

    @property
    def output_lines(self) -> list[str]:
        """:attr:`output` split into lines."""
        return self.output.splitlines()

    @property
    def stdout_lines(self) -> list[str]:
        """:attr:`stdout` split into lines."""
        return self.stdout.splitlines()

    @property
    def stderr_lines(self) -> list[str]:
        """:attr:`stderr` split into lines."""
        return self.stderr.splitlines()

    def check_returncode(self) -> Result:
        """Raise :exc:`AssertionError` if the command did not succeed,
        otherwise return this result.
        """
        if self.ok:
            return self

        detail = ""
        if self.exception is not None and not isinstance(self.exception, SystemExit):
            detail = f" (exception: {self.exception!r})"

        raise AssertionError(
            f"Command exited with code {self.exit_code}{detail}.\\nOutput:\\n{self.output}"
        )

    def __repr__(self) -> str:
        exc_str = repr(self.exception) if self.exception else "okay"''')],
    test_files=[TestFile(path="tests/test_feature_result_helpers.py", content=RESULT_TESTS)],
))


def main() -> None:
    for s in SPECS_OUT:
        out = SPECS / s.repo / f"{s.id}.json"
        s.save(out)
        print("wrote", out)


if __name__ == "__main__":
    main()
