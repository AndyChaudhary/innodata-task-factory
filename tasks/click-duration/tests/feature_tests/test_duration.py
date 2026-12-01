import re

import click
import pytest
from click.testing import CliRunner


class TestDurationParamType:
    """Tests for the Duration parameter type."""

    def test_seconds_only(self) -> None:
        """Test parsing seconds only."""
        duration_type = click.DurationParamType()
        assert duration_type.convert("90s", None, None) == 90
        assert duration_type.convert("0s", None, None) == 0
        assert duration_type.convert("1s", None, None) == 1

    def test_minutes_only(self) -> None:
        """Test parsing minutes only."""
        duration_type = click.DurationParamType()
        assert duration_type.convert("5m", None, None) == 300
        assert duration_type.convert("1m", None, None) == 60

    def test_hours_only(self) -> None:
        """Test parsing hours only."""
        duration_type = click.DurationParamType()
        assert duration_type.convert("2h", None, None) == 7200
        assert duration_type.convert("1h", None, None) == 3600

    def test_days_only(self) -> None:
        """Test parsing days only."""
        duration_type = click.DurationParamType()
        assert duration_type.convert("1d", None, None) == 86400
        assert duration_type.convert("2d", None, None) == 172800

    def test_weeks_only(self) -> None:
        """Test parsing weeks only."""
        duration_type = click.DurationParamType()
        assert duration_type.convert("1w", None, None) == 604800
        assert duration_type.convert("2w", None, None) == 1209600

    @pytest.mark.parametrize(
        "value,expected",
        [
            ("1h30m", 5400),
            ("30m1h", 5400),
            ("2d5h", 190800),
            ("1w2d3h4m5s", 788645),
            ("1h 30m", 5400),
            (" 1h 30m ", 5400),
            ("1H30M", 5400),
            ("1H 30M", 5400),
        ],
    )
    def test_combined_units(self, value: str, expected: int) -> None:
        """Test parsing combined units in various orders and with whitespace."""
        duration_type = click.DurationParamType()
        assert duration_type.convert(value, None, None) == expected

    @pytest.mark.parametrize(
        "value,expected",
        [
            ("1.5h", 5400),
            ("0.5m", 30),
            ("1.25d", 108000),
            ("0.1s", 0),  # truncates to 0
            ("1.9s", 1),  # truncates to 1
        ],
    )
    def test_decimal_values(self, value: str, expected: int) -> None:
        """Test parsing decimal numbers."""
        duration_type = click.DurationParamType()
        assert duration_type.convert(value, None, None) == expected

    def test_integer_input_passthrough(self) -> None:
        """Test that integer input is returned as-is."""
        duration_type = click.DurationParamType()
        assert duration_type.convert(42, None, None) == 42
        assert duration_type.convert(0, None, None) == 0
        assert duration_type.convert(-10, None, None) == -10

    def test_float_input_truncated(self) -> None:
        """Test that float input is truncated to int."""
        duration_type = click.DurationParamType()
        assert duration_type.convert(42.9, None, None) == 42
        assert duration_type.convert(3.14, None, None) == 3
        assert duration_type.convert(-2.5, None, None) == -2

    @pytest.mark.parametrize(
        "invalid_value",
        [
            "",
            "   ",
            "abc",
            "5x",
            "1h2h",  # duplicate unit
            "1h30",  # missing unit
            "1.2.3h",  # invalid number
            "1h30m15",  # trailing number without unit
            "5z",  # unknown unit
            "1h 30x",  # unknown unit in combined
        ],
    )
    def test_invalid_inputs(self, invalid_value: str) -> None:
        """Test that invalid inputs raise BadParameter."""
        duration_type = click.DurationParamType()
        with pytest.raises(click.BadParameter) as exc_info:
            duration_type.convert(invalid_value, None, None)
        assert "is not a valid duration" in str(exc_info.value)

    def test_repr(self) -> None:
        """Test the repr of the Duration type."""
        duration_type = click.DurationParamType()
        assert repr(duration_type) == "DURATION"

    def test_name_attribute(self) -> None:
        """Test the name attribute."""
        duration_type = click.DurationParamType()
        assert duration_type.name == "duration"

    def test_DURATION_instance_exported(self) -> None:
        """Test that DURATION instance is available."""
        assert isinstance(click.DURATION, click.DurationParamType)
        assert click.DURATION.name == "duration"
        assert repr(click.DURATION) == "DURATION"

    def test_duration_in_click_namespace(self) -> None:
        """Test that DurationParamType and DURATION are in click.__init__."""
        assert hasattr(click, "DurationParamType")
        assert hasattr(click, "DURATION")
        assert click.DurationParamType is click.types.DurationParamType
        assert click.DURATION is click.types.DURATION

    @pytest.mark.parametrize(
        "value,expected",
        [
            ("1s", 1),
            ("1m", 60),
            ("1h", 3600),
            ("1d", 86400),
            ("1w", 604800),
        ],
    )
    def test_cli_integration(self, value: str, expected: int) -> None:
        """Test Duration type used in a real Click command."""
        @click.command()
        @click.option("--duration", type=click.DURATION, default="1s")
        def cmd(duration: int) -> None:
            click.echo(f"duration={duration}")

        runner = CliRunner()
        result = runner.invoke(cmd, ["--duration", value])
        assert result.exit_code == 0
        assert result.output.strip() == f"duration={expected}"

    def test_cli_integration_default(self) -> None:
        """Test Duration type with default value."""
        @click.command()
        @click.option("--duration", type=click.DURATION, default="5m")
        def cmd(duration: int) -> None:
            click.echo(f"duration={duration}")

        runner = CliRunner()
        result = runner.invoke(cmd, [])
        assert result.exit_code == 0
        assert result.output.strip() == "duration=300"

    def test_cli_integration_invalid(self) -> None:
        """Test Duration type rejects invalid input via CLI."""
        @click.command()
        @click.option("--duration", type=click.DURATION)
        def cmd(duration: int) -> None:
            click.echo(f"duration={duration}")

        runner = CliRunner()
        result = runner.invoke(cmd, ["--duration", "invalid"])
        assert result.exit_code != 0
        assert "is not a valid duration" in result.output

    def test_none_returns_none(self) -> None:
        """Test that None input returns None (handled by base class)."""
        duration_type = click.DurationParamType()
        # The base class __call__ returns None for None input without calling convert
        assert duration_type(None, None, None) is None

    def test_case_insensitive_units(self) -> None:
        """Test that unit suffixes are case-insensitive."""
        duration_type = click.DurationParamType()
        assert duration_type.convert("1S", None, None) == 1
        assert duration_type.convert("1M", None, None) == 60
        assert duration_type.convert("1H", None, None) == 3600
        assert duration_type.convert("1D", None, None) == 86400
        assert duration_type.convert("1W", None, None) == 604800

    def test_whitespace_handling(self) -> None:
        """Test various whitespace scenarios."""
        duration_type = click.DurationParamType()
        assert duration_type.convert(" 1h ", None, None) == 3600
        assert duration_type.convert("\t1h\n", None, None) == 3600
        assert duration_type.convert("1h\t30m", None, None) == 5400
        assert duration_type.convert(" 1h 30m ", None, None) == 5400

    def test_duplicate_units_rejected(self) -> None:
        """Test that duplicate units are rejected."""
        duration_type = click.DurationParamType()
        with pytest.raises(click.BadParameter):
            duration_type.convert("1h2h", None, None)
        with pytest.raises(click.BadParameter):
            duration_type.convert("30m30m", None, None)
        with pytest.raises(click.BadParameter):
            duration_type.convert("1s1m1s", None, None)

    def test_partial_consumption_rejected(self) -> None:
        """Test that strings with unconsumed characters are rejected."""
        duration_type = click.DurationParamType()
        with pytest.raises(click.BadParameter):
            duration_type.convert("1h30mx", None, None)
        with pytest.raises(click.BadParameter):
            duration_type.convert("1h 30m extra", None, None)

    def test_zero_duration(self) -> None:
        """Test zero duration in various forms."""
        duration_type = click.DurationParamType()
        assert duration_type.convert("0s", None, None) == 0
        assert duration_type.convert("0m", None, None) == 0
        assert duration_type.convert("0h", None, None) == 0
        assert duration_type.convert("0d", None, None) == 0
        assert duration_type.convert("0w", None, None) == 0
        assert duration_type.convert("0.0s", None, None) == 0

    def test_large_duration(self) -> None:
        """Test parsing large durations."""
        duration_type = click.DurationParamType()
        # 1 year approx = 52 weeks
        assert duration_type.convert("52w", None, None) == 52 * 604800
        # 365 days
        assert duration_type.convert("365d", None, None) == 365 * 86400

    def test_decimal_truncation_toward_zero(self) -> None:
        """Test that decimal results are truncated toward zero."""
        duration_type = click.DurationParamType()
        # 1.9s -> 1 second (truncated)
        assert duration_type.convert("1.9s", None, None) == 1
        # 0.9s -> 0 seconds (truncated)
        assert duration_type.convert("0.9s", None, None) == 0
        # Negative: -1.9s -> -1 (truncated toward zero)
        assert duration_type.convert(-1.9, None, None) == -1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
