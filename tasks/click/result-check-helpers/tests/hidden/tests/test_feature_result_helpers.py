import pytest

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
