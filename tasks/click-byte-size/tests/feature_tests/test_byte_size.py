import pytest
from click.testing import CliRunner

import click


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("0", 0),
        ("512", 512),
        ("512b", 512),
        ("512B", 512),
        ("1k", 1024),
        ("1K", 1024),
        ("1KiB", 1024),
        ("1kb", 1000),
        ("1MB", 1000**2),
        ("2GiB", 2 * 1024**3),
        ("1.5KiB", 1536),
        ("1.5kb", 1500),
        ("1.1kb", 1100),
        (" 3 MiB ", 3 * 1024**2),
        ("2 tb", 2 * 1000**4),
    ],
)
def test_string_values(raw, expected):
    assert click.ByteSize().convert(raw, None, None) == expected


def test_int_passthrough():
    assert click.ByteSize().convert(2048, None, None) == 2048


def test_negative_int_rejected():
    with pytest.raises(click.BadParameter):
        click.ByteSize().convert(-1, None, None)


@pytest.mark.parametrize(
    "raw", ["", "abc", "1.5.2", "-1", "10 parsecs", "kb", "1,5kb"]
)
def test_invalid_strings(raw):
    with pytest.raises(click.BadParameter) as exc:
        click.ByteSize().convert(raw, None, None)
    assert "is not a valid size" in exc.value.message


def test_name():
    assert click.ByteSize().name == "byte_size"


def test_in_option():
    @click.command()
    @click.option("--limit", type=click.ByteSize(), default="1MiB")
    def cli(limit):
        click.echo(limit)

    runner = CliRunner()
    assert runner.invoke(cli, []).output.strip() == str(1024**2)
    assert runner.invoke(cli, ["--limit", "2kb"]).output.strip() == "2000"
    result = runner.invoke(cli, ["--limit", "lots"])
    assert result.exit_code == 2
    assert "is not a valid size" in result.output
