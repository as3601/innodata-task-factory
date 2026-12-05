import enum

import pytest

import click
from click.testing import CliRunner


def test_default_allow_prefix_is_false():
    choice = click.Choice(["create", "delete"])
    assert choice.allow_prefix is False
    assert choice.convert("create", None, None) == "create"

    with pytest.raises(click.BadParameter) as exc_info:
        choice.convert("cr", None, None)
    assert str(exc_info.value) == "'cr' is not one of 'create', 'delete'."


def test_unique_prefix_matches():
    choice = click.Choice(["create", "delete", "describe"], allow_prefix=True)
    assert choice.allow_prefix is True
    assert choice.convert("c", None, None) == "create"
    assert choice.convert("cr", None, None) == "create"
    assert choice.convert("del", None, None) == "delete"
    assert choice.convert("des", None, None) == "describe"


def test_exact_match_takes_priority_over_prefix():
    choice = click.Choice(["runner", "run", "running"], allow_prefix=True)
    assert choice.convert("run", None, None) == "run"
    assert choice.convert("runner", None, None) == "runner"
    assert choice.convert("running", None, None) == "running"


def test_exact_match_priority_vs_ambiguous_prefix():
    choice = click.Choice(["runner", "run", "running"], allow_prefix=True)
    assert choice.convert("run", None, None) == "run"

    with pytest.raises(click.BadParameter) as exc_info:
        choice.convert("runn", None, None)
    assert str(exc_info.value) == "'runn' is ambiguous; matches 'runner', 'running'."


@pytest.mark.parametrize(
    ("choices", "value", "expected_msg"),
    [
        (
            ["create", "delete", "describe"],
            "de",
            "'de' is ambiguous; matches 'delete', 'describe'.",
        ),
        (
            ["alpha", "ab", "ac", "ad"],
            "a",
            "'a' is ambiguous; matches 'alpha', 'ab', 'ac', 'ad'.",
        ),
    ],
)
def test_ambiguous_prefix_error_message(choices, value, expected_msg):
    choice = click.Choice(choices, allow_prefix=True)
    with pytest.raises(click.BadParameter) as exc_info:
        choice.convert(value, None, None)
    assert str(exc_info.value) == expected_msg


@pytest.mark.parametrize("value", ["reate", "x", "deletes"])
def test_non_matching_and_substring_fail_with_invalid_message(value):
    choice = click.Choice(["create", "delete"], allow_prefix=True)
    with pytest.raises(click.BadParameter) as exc_info:
        choice.convert(value, None, None)
    assert str(exc_info.value) == f"{value!r} is not one of 'create', 'delete'."


def test_empty_string_does_not_prefix_match():
    single = click.Choice(["create"], allow_prefix=True)
    with pytest.raises(click.BadParameter) as exc_info:
        single.convert("", None, None)
    assert str(exc_info.value) == "'' is not 'create'."

    multi = click.Choice(["create", "delete"], allow_prefix=True)
    with pytest.raises(click.BadParameter) as exc_info:
        multi.convert("", None, None)
    assert str(exc_info.value) == "'' is not one of 'create', 'delete'."

    explicit_empty = click.Choice(["", "create"], allow_prefix=True)
    assert explicit_empty.convert("", None, None) == ""


def test_case_insensitive_prefix_matching():
    choice = click.Choice(
        ["Create", "Delete", "Describe"],
        case_sensitive=False,
        allow_prefix=True,
    )
    assert choice.convert("CR", None, None) == "Create"

    with pytest.raises(click.BadParameter) as exc_info:
        choice.convert("DE", None, None)
    assert str(exc_info.value) == "'DE' is ambiguous; matches 'delete', 'describe'."


def test_token_normalize_func_integration():
    @click.command(context_settings={"token_normalize_func": lambda s: s.replace("-", "_")})
    @click.option("--mode", type=click.Choice(["dry-run", "deploy"], allow_prefix=True))
    def cli(mode):
        click.echo(mode)

    result = CliRunner().invoke(cli, ["--mode", "dry_r"])
    assert result.exit_code == 0
    assert result.output == "dry-run\n"


def test_enum_and_int_choices():
    class Action(enum.Enum):
        CREATE = 1
        DELETE = 2
        DESCRIBE = 3

    enum_choice = click.Choice(Action, case_sensitive=False, allow_prefix=True)
    assert enum_choice.convert("cr", None, None) is Action.CREATE
    assert enum_choice.convert(Action.DELETE, None, None) is Action.DELETE

    with pytest.raises(click.BadParameter) as exc_info:
        enum_choice.convert("de", None, None)
    assert str(exc_info.value) == "'de' is ambiguous; matches 'delete', 'describe'."

    int_choice = click.Choice([10, 200, 201], allow_prefix=True)
    assert int_choice.convert("1", None, None) == 10
    assert int_choice.convert(10, None, None) == 10

    with pytest.raises(click.BadParameter) as exc_info:
        int_choice.convert("20", None, None)
    assert str(exc_info.value) == "'20' is ambiguous; matches '200', '201'."


def test_cli_invocation_and_error_formatting():
    @click.command()
    @click.option(
        "--action",
        type=click.Choice(["create", "delete", "describe"], allow_prefix=True),
    )
    def cli(action):
        click.echo(f"action={action}")

    runner = CliRunner()

    ok = runner.invoke(cli, ["--action", "cr"])
    assert ok.exit_code == 0
    assert ok.output == "action=create\n"

    ambig = runner.invoke(cli, ["--action", "de"])
    assert ambig.exit_code == 2
    assert (
        "Invalid value for '--action': 'de' is ambiguous; matches 'delete', 'describe'."
        in ambig.output
    )

    invalid = runner.invoke(cli, ["--action", "xyz"])
    assert invalid.exit_code == 2
    assert (
        "Invalid value for '--action': 'xyz' is not one of 'create', 'delete', 'describe'."
        in invalid.output
    )


def test_custom_ambiguous_choice_message_override():
    class CustomChoice(click.Choice):
        def get_ambiguous_choice_message(self, value, matches, ctx=None):
            return f"custom({value!r}, {list(matches)}, has_ctx={ctx is not None})"

    @click.command()
    @click.argument("cmd", type=CustomChoice(["delete", "describe"], allow_prefix=True))
    def cli(cmd):
        click.echo(cmd)

    result = CliRunner().invoke(cli, ["de"])
    assert result.exit_code == 2
    assert "custom('de', ['delete', 'describe'], has_ctx=True)" in result.output

    direct = CustomChoice(["delete", "describe"], allow_prefix=True)
    assert (
        direct.get_ambiguous_choice_message("de", ["delete", "describe"])
        == "custom('de', ['delete', 'describe'], has_ctx=False)"
    )


def test_unchanged_metadata_and_repr():
    choice = click.Choice(["create", "delete"], allow_prefix=True)
    assert choice.to_info_dict() == {
        "param_type": "Choice",
        "name": "choice",
        "choices": ("create", "delete"),
        "case_sensitive": True,
    }
    assert repr(choice) == "Choice(['create', 'delete'])"
