import ipaddress

import pytest

import click
from click.testing import CliRunner


def test_top_level_export():
    assert click.IPAddress is click.types.IPAddress
    assert issubclass(click.IPAddress, click.ParamType)


def test_init_defaults_and_repr():
    any_ip = click.IPAddress()
    assert any_ip.version is None
    assert any_ip.name == "ip address"
    assert repr(any_ip) == "IPAddress()"

    v4 = click.IPAddress(version=4)
    assert v4.version == 4
    assert v4.name == "ipv4 address"
    assert repr(v4) == "IPAddress(version=4)"

    v6 = click.IPAddress(version=6)
    assert v6.version == 6
    assert v6.name == "ipv6 address"
    assert repr(v6) == "IPAddress(version=6)"


@pytest.mark.parametrize("version", [0, 1, 5, -4, "4", 4.0, 6.0, True, False])
def test_init_invalid_version(version):
    with pytest.raises(ValueError) as exc_info:
        click.IPAddress(version=version)
    assert (
        str(exc_info.value)
        == f"Invalid IP version {version!r}; expected 4, 6, or None."
    )


def test_to_info_dict():
    assert click.IPAddress().to_info_dict() == {
        "param_type": "IPAddress",
        "name": "ip address",
        "version": None,
    }
    assert click.IPAddress(version=4).to_info_dict() == {
        "param_type": "IPAddress",
        "name": "ipv4 address",
        "version": 4,
    }
    assert click.IPAddress(version=6).to_info_dict() == {
        "param_type": "IPAddress",
        "name": "ipv6 address",
        "version": 6,
    }


def test_get_metavar():
    @click.command()
    @click.option("--any-ip", type=click.IPAddress())
    @click.option("--v4", type=click.IPAddress(version=4))
    @click.option("--v6", type=click.IPAddress(version=6))
    def cli(any_ip, v4, v6):
        pass

    with click.Context(cli) as ctx:
        params = {p.name: p for p in cli.get_params(ctx)}
        assert params["any_ip"].type.get_metavar(params["any_ip"], ctx) == "IP"
        assert params["v4"].type.get_metavar(params["v4"], ctx) == "IPV4"
        assert params["v6"].type.get_metavar(params["v6"], ctx) == "IPV6"

    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "--any-ip IP" in result.output
    assert "--v4 IPV4" in result.output
    assert "--v6 IPV6" in result.output


def test_call_with_none_returns_none():
    assert click.IPAddress()(None) is None
    assert click.IPAddress(version=4)(None) is None
    assert click.IPAddress(version=6)(None) is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("127.0.0.1", ipaddress.IPv4Address("127.0.0.1")),
        ("  192.168.1.10\n", ipaddress.IPv4Address("192.168.1.10")),
        ("::1", ipaddress.IPv6Address("::1")),
        ("\t2001:db8::1 ", ipaddress.IPv6Address("2001:db8::1")),
    ],
)
def test_convert_valid_strings_any_version(raw, expected):
    result = click.IPAddress().convert(raw, None, None)
    assert result == expected
    assert type(result) is type(expected)


def test_convert_valid_strings_version_constrained():
    v4 = click.IPAddress(version=4).convert(" 10.0.0.1 ", None, None)
    assert v4 == ipaddress.IPv4Address("10.0.0.1")
    assert isinstance(v4, ipaddress.IPv4Address)

    v6 = click.IPAddress(version=6).convert(" fe80::1 ", None, None)
    assert v6 == ipaddress.IPv6Address("fe80::1")
    assert isinstance(v6, ipaddress.IPv6Address)


def test_convert_existing_ip_objects():
    v4_obj = ipaddress.IPv4Address("10.0.0.1")
    v6_obj = ipaddress.IPv6Address("::1")

    assert click.IPAddress().convert(v4_obj, None, None) is v4_obj
    assert click.IPAddress().convert(v6_obj, None, None) is v6_obj
    assert click.IPAddress(version=4).convert(v4_obj, None, None) is v4_obj
    assert click.IPAddress(version=6).convert(v6_obj, None, None) is v6_obj

    with pytest.raises(click.BadParameter) as exc_info:
        click.IPAddress(version=6).convert(v4_obj, None, None)
    assert str(exc_info.value) == f"{v4_obj!r} is not a valid ipv6 address."

    with pytest.raises(click.BadParameter) as exc_info:
        click.IPAddress(version=4).convert(v6_obj, None, None)
    assert str(exc_info.value) == f"{v6_obj!r} is not a valid ipv4 address."


def test_convert_version_mismatch_strings():
    with pytest.raises(click.BadParameter) as exc_info:
        click.IPAddress(version=4).convert("::1", None, None)
    assert str(exc_info.value) == "'::1' is not a valid ipv4 address."

    with pytest.raises(click.BadParameter) as exc_info:
        click.IPAddress(version=6).convert("127.0.0.1", None, None)
    assert str(exc_info.value) == "'127.0.0.1' is not a valid ipv6 address."


@pytest.mark.parametrize(
    "value",
    [
        "",
        "   ",
        "256.0.0.1",
        "192.168.1.0/24",
        "not-an-ip",
        " 999.1.1.1 ",
        123,
        b"\x7f\x00\x00\x01",
        True,
    ],
)
@pytest.mark.parametrize(
    ("version", "expected_name"),
    [
        (None, "ip address"),
        (4, "ipv4 address"),
        (6, "ipv6 address"),
    ],
)
def test_convert_invalid_values(value, version, expected_name):
    ip_type = click.IPAddress(version=version)
    with pytest.raises(click.BadParameter) as exc_info:
        ip_type.convert(value, None, None)
    assert str(exc_info.value) == f"{value!r} is not a valid {expected_name}."


def test_cli_integration():
    @click.command()
    @click.option("--host", type=click.IPAddress(), required=True)
    @click.option("--v4", type=click.IPAddress(version=4))
    @click.argument("target", type=click.IPAddress(version=6))
    def cli(host, v4, target):
        click.echo(f"{type(host).__name__}:{host}|{v4}|{type(target).__name__}:{target}")

    runner = CliRunner()
    ok = runner.invoke(cli, ["--host", "127.0.0.1", "--v4", "10.0.0.2", "2001:db8::1"])
    assert ok.exit_code == 0
    assert ok.output == "IPv4Address:127.0.0.1|10.0.0.2|IPv6Address:2001:db8::1\n"

    bad_opt = runner.invoke(cli, ["--host", "::1", "--v4", "::1", "2001:db8::1"])
    assert bad_opt.exit_code == 2
    assert (
        "Error: Invalid value for '--v4': '::1' is not a valid ipv4 address."
        in bad_opt.output
    )

    bad_arg = runner.invoke(cli, ["--host", "127.0.0.1", "127.0.0.1"])
    assert bad_arg.exit_code == 2
    assert "'127.0.0.1' is not a valid ipv6 address." in bad_arg.output
