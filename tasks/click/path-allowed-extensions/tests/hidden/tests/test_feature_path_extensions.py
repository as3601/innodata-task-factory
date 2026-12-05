import pathlib

import pytest

import click
from click.testing import CliRunner


def make(**kwargs):
    @click.command()
    @click.argument("p", type=click.Path(**kwargs))
    def cli(p):
        click.echo(f"ok:{p}")

    return cli


def run(cli, *args):
    return CliRunner().invoke(cli, list(args))


def test_allowed_extension_accepted():
    r = run(make(extensions=[".csv", ".txt"]), "data.csv")
    assert r.exit_code == 0, r.output
    assert "ok:data.csv" in r.output


def test_dotless_and_case_insensitive():
    cli = make(extensions=["CSV"])
    assert run(cli, "REPORT.Csv").exit_code == 0
    assert run(cli, "report.csv").exit_code == 0


def test_disallowed_extension_rejected():
    r = run(make(extensions=[".csv", ".txt"]), "image.png")
    assert r.exit_code == 2
    assert "Path 'image.png' does not have an allowed extension (.csv, .txt)." in r.output


def test_message_uses_type_name():
    r = run(make(extensions=[".csv"], dir_okay=False), "x.json")
    assert "File 'x.json' does not have an allowed extension (.csv)." in r.output


def test_multi_part_extension():
    cli = make(extensions=[".tar.gz"])
    assert run(cli, "a.tar.gz").exit_code == 0
    assert run(cli, "a.gz").exit_code == 2


def test_bare_name_matching_extension_text_is_rejected():
    assert run(make(extensions=["csv"]), "csv").exit_code == 2


def test_checked_before_existence(tmp_path):
    r = run(make(extensions=[".csv"], exists=True), str(tmp_path / "missing.txt"))
    assert r.exit_code == 2
    assert "does not have an allowed extension" in r.output


def test_existing_file_with_good_extension(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("x")
    assert run(make(extensions=[".csv"], exists=True), str(f)).exit_code == 0


def test_existing_directory_skips_check(tmp_path):
    d = tmp_path / "folder"
    d.mkdir()
    assert run(make(extensions=[".csv"]), str(d)).exit_code == 0


def test_dash_skips_check_when_allowed():
    assert run(make(extensions=[".csv"], allow_dash=True), "-").exit_code == 0


def test_dash_checked_when_not_allowed():
    assert run(make(extensions=[".csv"]), "-").exit_code == 2


def test_attribute_normalised():
    assert click.Path(extensions=["CSV", ".Txt"]).extensions == (".csv", ".txt")
    assert click.Path(extensions="json").extensions == (".json",)
    assert click.Path().extensions is None


def test_empty_extensions_rejected():
    with pytest.raises(TypeError, match="extensions must not be empty"):
        click.Path(extensions=[])


def test_info_dict_unchanged():
    assert "extensions" not in click.Path(extensions=[".csv"]).to_info_dict()


def test_path_type_still_applied():
    t = click.Path(extensions=[".csv"], path_type=pathlib.Path)
    assert t.convert("a.csv", None, None) == pathlib.Path("a.csv")


def test_bytes_value():
    assert click.Path(extensions=[".csv"]).convert(b"a.csv", None, None) == b"a.csv"
    with pytest.raises(click.BadParameter):
        click.Path(extensions=[".csv"]).convert(b"a.png", None, None)
