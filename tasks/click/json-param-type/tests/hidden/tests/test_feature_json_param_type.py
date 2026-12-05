import pytest
import click
from click.testing import CliRunner


def test_json_singleton_properties():
    assert click.JSON.name == "json"
    assert click.JSON.expected_type is None
    assert repr(click.JSON) == "JSON"
    info = click.JSON.to_info_dict()
    assert info["param_type"] == "JSON"
    assert info["name"] == "json"
    assert info["expected_type"] is None


def test_json_param_type_class_properties():
    ty_plain = click.JSONParamType()
    assert ty_plain.name == "json"
    assert ty_plain.expected_type is None
    assert repr(ty_plain) == "JSON"
    assert ty_plain.to_info_dict() == {
        "param_type": "JSON",
        "name": "json",
        "expected_type": None,
    }

    ty_dict = click.JSONParamType(dict)
    assert ty_dict.expected_type is dict
    assert repr(ty_dict) == "JSON(dict)"
    assert ty_dict.to_info_dict() == {
        "param_type": "JSON",
        "name": "json",
        "expected_type": "dict",
    }

    ty_tuple = click.JSONParamType((dict, list))
    assert ty_tuple.expected_type == (dict, list)
    assert repr(ty_tuple) == "JSON(dict, list)"
    assert ty_tuple.to_info_dict() == {
        "param_type": "JSON",
        "name": "json",
        "expected_type": "dict, list",
    }

    ty_list = click.JSONParamType([dict, list])
    assert ty_list.expected_type == (dict, list)
    assert repr(ty_list) == "JSON(dict, list)"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('{"a": 1, "b": "two"}', {"a": 1, "b": "two"}),
        ('[1, "two", true, null]', [1, "two", True, None]),
        ('"hello world"', "hello world"),
        ("42", 42),
        ("3.14", 3.14),
        ("true", True),
        ("false", False),
        ("null", None),
    ],
)
def test_json_convert_valid_strings(raw, expected):
    assert click.JSON.convert(raw, None, None) == expected


def test_json_convert_bytes():
    assert click.JSON.convert(b'{"status": "ok"}', None, None) == {"status": "ok"}


def test_json_convert_non_string_passthrough():
    assert click.JSON.convert({"key": "value"}, None, None) == {"key": "value"}
    assert click.JSON.convert([1, 2, 3], None, None) == [1, 2, 3]
    assert click.JSON.convert(100, None, None) == 100
    assert click.JSON.convert(True, None, None) is True


def test_json_convert_invalid_json_fails():
    with pytest.raises(click.BadParameter) as exc_info:
        click.JSON.convert("invalid", None, None)
    assert "'invalid' is not valid JSON:" in str(exc_info.value)

    with pytest.raises(click.BadParameter) as exc_info:
        click.JSON.convert("{unquoted: 1}", None, None)
    assert "'{unquoted: 1}' is not valid JSON:" in str(exc_info.value)

    with pytest.raises(click.BadParameter) as exc_info:
        click.JSON.convert(b"\xff\xff", None, None)
    assert "is not valid JSON:" in str(exc_info.value)


def test_json_expected_type_single():
    ty = click.JSONParamType(expected_type=dict)
    assert ty.convert('{"a": 1}', None, None) == {"a": 1}
    assert ty.convert({"a": 1}, None, None) == {"a": 1}

    with pytest.raises(click.BadParameter) as exc_info:
        ty.convert("[1, 2]", None, None)
    assert str(exc_info.value) == "JSON value '[1, 2]' is of type list, but expected dict."

    with pytest.raises(click.BadParameter) as exc_info:
        ty.convert("42", None, None)
    assert str(exc_info.value) == "JSON value '42' is of type int, but expected dict."

    with pytest.raises(click.BadParameter) as exc_info:
        ty.convert("null", None, None)
    assert str(exc_info.value) == "JSON value 'null' is of type NoneType, but expected dict."

    with pytest.raises(click.BadParameter) as exc_info:
        ty.convert([1, 2], None, None)
    assert str(exc_info.value) == "JSON value [1, 2] is of type list, but expected dict."


def test_json_expected_type_tuple():
    ty = click.JSONParamType(expected_type=(dict, list))
    assert ty.convert('{"a": 1}', None, None) == {"a": 1}
    assert ty.convert("[1, 2]", None, None) == [1, 2]

    with pytest.raises(click.BadParameter) as exc_info:
        ty.convert('"hello"', None, None)
    assert str(exc_info.value) == """JSON value '"hello"' is of type str, but expected dict, list."""

    with pytest.raises(click.BadParameter) as exc_info:
        ty.convert("true", None, None)
    assert str(exc_info.value) == "JSON value 'true' is of type bool, but expected dict, list."


def test_convert_type_integration():
    from click.types import convert_type

    assert convert_type(click.JSON) is click.JSON
    assert convert_type(click.JSONParamType) is click.JSON
    custom_inst = click.JSONParamType(dict)
    assert convert_type(custom_inst) is custom_inst


def test_cli_runner_with_json_singleton():
    @click.command()
    @click.option("--payload", type=click.JSON)
    def cli(payload):
        click.echo(f"type={type(payload).__name__} keys={list(payload.keys())}")

    runner = CliRunner()
    res = runner.invoke(cli, ["--payload", '{"hello": "world"}'])
    assert res.exit_code == 0
    assert res.output == "type=dict keys=['hello']\n"

    res_err = runner.invoke(cli, ["--payload", "bad json"])
    assert res_err.exit_code == 2
    assert "is not valid JSON:" in res_err.output

    res_help = runner.invoke(cli, ["--help"])
    assert res_help.exit_code == 0
    assert "--payload JSON" in res_help.output


def test_cli_runner_with_json_param_type_class():
    @click.command()
    @click.option("--payload", type=click.JSONParamType)
    def cli(payload):
        click.echo(payload[0])

    runner = CliRunner()
    res = runner.invoke(cli, ["--payload", '["alpha", "beta"]'])
    assert res.exit_code == 0
    assert res.output == "alpha\n"


def test_cli_runner_with_expected_type_and_default():
    @click.command()
    @click.option(
        "--config",
        type=click.JSONParamType(expected_type=dict),
        default={"debug": False},
    )
    def cli(config):
        click.echo(f"debug={config['debug']}")

    runner = CliRunner()
    res_default = runner.invoke(cli, [])
    assert res_default.exit_code == 0
    assert res_default.output == "debug=False\n"

    res_override = runner.invoke(cli, ["--config", '{"debug": true}'])
    assert res_override.exit_code == 0
    assert res_override.output == "debug=True\n"

    res_invalid_type = runner.invoke(cli, ["--config", '[1, 2]'])
    assert res_invalid_type.exit_code == 2
    assert "JSON value '[1, 2]' is of type list, but expected dict." in res_invalid_type.output


def test_json_call_protocol():
    assert click.JSON(None) is None
    assert click.JSON('{"x": 42}') == {"x": 42}
