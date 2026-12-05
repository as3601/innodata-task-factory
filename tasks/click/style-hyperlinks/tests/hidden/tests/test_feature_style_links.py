import pytest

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
