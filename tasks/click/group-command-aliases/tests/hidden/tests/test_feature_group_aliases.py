import pytest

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
