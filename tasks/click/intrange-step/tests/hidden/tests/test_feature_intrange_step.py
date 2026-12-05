import pytest

import click
from click.testing import CliRunner


def run(type_, *args):
    @click.command()
    @click.option("--n", type=type_)
    def cli(n):
        click.echo(f"n={n!r}")

    return CliRunner().invoke(cli, list(args))


def test_aligned_value_accepted():
    r = run(click.IntRange(0, 100, step=5), "--n", "15")
    assert r.exit_code == 0, r.output
    assert "n=15" in r.output


def test_misaligned_value_rejected():
    r = run(click.IntRange(0, 100, step=5), "--n", "17")
    assert r.exit_code == 2
    assert "17 is not a multiple of 5 counting from 0." in r.output


def test_anchor_is_min():
    t = click.IntRange(1, 20, step=3)
    assert t.convert("4", None, None) == 4
    assert t.convert(1, None, None) == 1
    with pytest.raises(click.BadParameter, match="3 is not a multiple of 3 counting from 1"):
        t.convert("3", None, None)


def test_anchor_defaults_to_zero_without_min():
    t = click.IntRange(max=10, step=4)
    assert t.convert("-4", None, None) == -4
    assert t.convert("8", None, None) == 8
    with pytest.raises(click.BadParameter):
        t.convert("6", None, None)


def test_open_min_still_anchors_on_min():
    t = click.IntRange(0, 20, min_open=True, step=5)
    assert t.convert("5", None, None) == 5
    with pytest.raises(click.BadParameter, match="not in the range"):
        t.convert("0", None, None)


def test_step_one_accepts_everything_in_range():
    t = click.IntRange(0, 10, step=1)
    assert [t.convert(str(i), None, None) for i in range(11)] == list(range(11))


@pytest.mark.parametrize("bad", [0, -2, True, 2.5, "3"])
def test_invalid_step_raises_type_error(bad):
    with pytest.raises(TypeError, match="step must be a positive integer"):
        click.IntRange(0, 10, step=bad)


def test_range_error_takes_priority():
    r = run(click.IntRange(0, 10, step=5), "--n", "15")
    assert r.exit_code == 2
    assert "not in the range" in r.output
    assert "multiple" not in r.output


def test_clamp_then_check():
    t = click.IntRange(0, 10, step=5, clamp=True)
    assert t.convert("12", None, None) == 10
    assert t.convert("-3", None, None) == 0
    with pytest.raises(click.BadParameter):
        click.IntRange(0, 9, step=5, clamp=True).convert("100", None, None)


def test_help_and_repr_mention_step():
    r = run(click.IntRange(0, 100, step=5), "--help")
    assert "0<=x<=100 step 5" in r.output
    assert repr(click.IntRange(0, 100, step=5)) == "<IntRange 0<=x<=100 step 5>"


def test_default_behaviour_unchanged():
    t = click.IntRange(0, 10)
    assert t.step is None
    assert t.convert("3", None, None) == 3
    assert repr(t) == "<IntRange 0<=x<=10>"
    assert "step" not in t.to_info_dict()


def test_float_range_unaffected():
    with pytest.raises(TypeError):
        click.FloatRange(0, 1, step=1)
