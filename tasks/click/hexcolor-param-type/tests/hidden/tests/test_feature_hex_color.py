import pytest

import click
from click.testing import CliRunner


def _cli(**kwargs):
    @click.command()
    @click.option("--color", type=click.HexColor(), **kwargs)
    def cli(color):
        click.echo(repr(color))

    return cli


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("#ff8800", (255, 136, 0)),
        ("ff8800", (255, 136, 0)),
        ("#FFFFFF", (255, 255, 255)),
        ("#000", (0, 0, 0)),
        ("#f0a", (255, 0, 170)),
        ("1a2B3c", (26, 43, 60)),
    ],
)
def test_valid_colors(raw, expected):
    result = CliRunner().invoke(_cli(), ["--color", raw])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == repr(expected)


@pytest.mark.parametrize(
    "raw", ["#ff88", "#gg0000", "", "#", "ff88001", "#12345", "red", "##fff", " #fff"]
)
def test_invalid_colors(raw):
    result = CliRunner().invoke(_cli(), ["--color", raw])
    assert result.exit_code == 2
    assert "is not a valid hex color" in result.output


def test_error_message_format():
    with pytest.raises(click.BadParameter, match=r"'#xyz' is not a valid hex color\."):
        click.HexColor().convert("#xyz", None, None)


def test_tuple_passthrough():
    t = click.HexColor()
    assert t.convert((1, 2, 3), None, None) == (1, 2, 3)
    assert t.convert((0, 255, 0), None, None) == (0, 255, 0)
    for bad in [(1, 2, 300), (1, 2), (-1, 0, 0), (1.0, 2, 3), (True, 0, 0)]:
        with pytest.raises(click.BadParameter):
            t.convert(bad, None, None)


def test_other_types_rejected():
    with pytest.raises(click.BadParameter):
        click.HexColor().convert(0xFF8800, None, None)


def test_none_passthrough():
    assert click.HexColor()(None) is None


def test_metavar_in_help():
    result = CliRunner().invoke(_cli(), ["--help"])
    assert "--color #RRGGBB" in result.output


def test_info_dict_and_repr():
    t = click.HexColor()
    assert t.to_info_dict() == {"param_type": "HexColor", "name": "hex color"}
    assert repr(t) == "HexColor"


def test_default_value_is_converted():
    result = CliRunner().invoke(_cli(default="#0f0"), [])
    assert result.output.strip() == "(0, 255, 0)"
