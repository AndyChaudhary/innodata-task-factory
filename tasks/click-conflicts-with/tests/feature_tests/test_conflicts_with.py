import click
from click.testing import CliRunner
import pytest


def test_basic_mutual_exclusion():
    """Test that two mutually exclusive options raise UsageError when both provided."""
    @click.command()
    @click.option("--foo", conflicts_with=["bar"])
    @click.option("--bar")
    def cli(foo, bar):
        click.echo(f"foo={foo}, bar={bar}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--foo", "a", "--bar", "b"])
    assert result.exit_code != 0
    assert "Error: Illegal usage: --foo is mutually exclusive with --bar." in result.output


def test_no_error_when_only_one_provided():
    """Test that no error is raised when only one of the mutually exclusive options is provided."""
    @click.command()
    @click.option("--foo", conflicts_with=["bar"])
    @click.option("--bar")
    def cli(foo, bar):
        click.echo(f"foo={foo}, bar={bar}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--foo", "a"])
    assert result.exit_code == 0
    assert "foo=a, bar=None" in result.output

    result = runner.invoke(cli, ["--bar", "b"])
    assert result.exit_code == 0
    assert "foo=None, bar=b" in result.output


def test_no_error_when_neither_provided():
    """Test that no error is raised when neither mutually exclusive option is provided."""
    @click.command()
    @click.option("--foo", conflicts_with=["bar"])
    @click.option("--bar")
    def cli(foo, bar):
        click.echo(f"foo={foo}, bar={bar}")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert "foo=None, bar=None" in result.output


def test_conflict_with_flag_option():
    """Test mutual exclusion works with boolean flag options."""
    @click.command()
    @click.option("--force", is_flag=True, conflicts_with=["dry_run"])
    @click.option("--dry-run", is_flag=True)
    def cli(force, dry_run):
        click.echo(f"force={force}, dry_run={dry_run}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--force", "--dry-run"])
    assert result.exit_code != 0
    assert "Error: Illegal usage: --force is mutually exclusive with --dry-run." in result.output

    result = runner.invoke(cli, ["--force"])
    assert result.exit_code == 0
    assert "force=True, dry_run=False" in result.output

    result = runner.invoke(cli, ["--dry-run"])
    assert result.exit_code == 0
    assert "force=False, dry_run=True" in result.output


def test_conflict_with_multiple_option():
    """Test mutual exclusion works with multiple=True options."""
    @click.command()
    @click.option("--add", multiple=True, conflicts_with=["remove"])
    @click.option("--remove", multiple=True)
    def cli(add, remove):
        click.echo(f"add={list(add)}, remove={list(remove)}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--add", "a", "--remove", "b"])
    assert result.exit_code != 0
    assert "Error: Illegal usage: --add is mutually exclusive with --remove." in result.output

    result = runner.invoke(cli, ["--add", "a", "--add", "b"])
    assert result.exit_code == 0
    assert "add=['a', 'b'], remove=[]" in result.output


def test_conflict_with_count_option():
    """Test mutual exclusion works with count=True options."""
    @click.command()
    @click.option("-v", "--verbose", count=True, conflicts_with=["quiet"])
    @click.option("-q", "--quiet", count=True)
    def cli(verbose, quiet):
        click.echo(f"verbose={verbose}, quiet={quiet}")

    runner = CliRunner()
    result = runner.invoke(cli, ["-v", "-q"])
    assert result.exit_code != 0
    assert "Error: Illegal usage: -v is mutually exclusive with -q." in result.output

    result = runner.invoke(cli, ["-vvv"])
    assert result.exit_code == 0
    assert "verbose=3, quiet=0" in result.output


def test_conflict_only_on_commandline_source():
    """Test that conflicts only trigger when both options are from COMMANDLINE source."""
    @click.command()
    @click.option("--foo", default="default_foo", conflicts_with=["bar"])
    @click.option("--bar", default="default_bar")
    def cli(foo, bar):
        click.echo(f"foo={foo}, bar={bar}")

    runner = CliRunner()
    # Both using defaults - no conflict
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert "foo=default_foo, bar=default_bar" in result.output

    # One from command line, one from default - no conflict
    result = runner.invoke(cli, ["--foo", "cmd_foo"])
    assert result.exit_code == 0
    assert "foo=cmd_foo, bar=default_bar" in result.output

    result = runner.invoke(cli, ["--bar", "cmd_bar"])
    assert result.exit_code == 0
    assert "foo=default_foo, bar=cmd_bar" in result.output


def test_conflict_with_env_var():
    """Test that env var values don't trigger conflicts."""
    @click.command()
    @click.option("--foo", envvar="FOO", conflicts_with=["bar"])
    @click.option("--bar", envvar="BAR")
    def cli(foo, bar):
        click.echo(f"foo={foo}, bar={bar}")

    runner = CliRunner()
    # Both from env vars - no conflict
    result = runner.invoke(cli, [], env={"FOO": "env_foo", "BAR": "env_bar"})
    assert result.exit_code == 0
    assert "foo=env_foo, bar=env_bar" in result.output

    # One from command line, one from env var - no conflict
    result = runner.invoke(cli, ["--foo", "cmd_foo"], env={"BAR": "env_bar"})
    assert result.exit_code == 0
    assert "foo=cmd_foo, bar=env_bar" in result.output


def test_conflict_with_prompt():
    """Test that prompted values don't trigger conflicts."""
    @click.command()
    @click.option("--foo", prompt=True, conflicts_with=["bar"])
    @click.option("--bar", prompt=True)
    def cli(foo, bar):
        click.echo(f"foo={foo}, bar={bar}")

    runner = CliRunner()
    # Both prompted - no conflict (prompt source is PROMPT, not COMMANDLINE)
    result = runner.invoke(cli, [], input="foo_val\nbar_val\n")
    assert result.exit_code == 0
    assert "foo=foo_val, bar=bar_val" in result.output


def test_nonexistent_conflict_name_ignored():
    """Test that non-existent conflict names are ignored silently."""
    @click.command()
    @click.option("--foo", conflicts_with=["nonexistent", "bar"])
    @click.option("--bar")
    def cli(foo, bar):
        click.echo(f"foo={foo}, bar={bar}")

    runner = CliRunner()
    # Should not error about "nonexistent"
    result = runner.invoke(cli, ["--foo", "a"])
    assert result.exit_code == 0
    assert "foo=a, bar=None" in result.output

    # But should still detect real conflict
    result = runner.invoke(cli, ["--foo", "a", "--bar", "b"])
    assert result.exit_code != 0
    assert "Error: Illegal usage: --foo is mutually exclusive with --bar." in result.output


def test_multiple_conflicting_pairs():
    """Test multiple independent mutually exclusive pairs."""
    @click.command()
    @click.option("--foo", conflicts_with=["bar"])
    @click.option("--bar")
    @click.option("--baz", conflicts_with=["qux"])
    @click.option("--qux")
    def cli(foo, bar, baz, qux):
        click.echo(f"foo={foo}, bar={bar}, baz={baz}, qux={qux}")

    runner = CliRunner()
    # First pair conflict
    result = runner.invoke(cli, ["--foo", "a", "--bar", "b"])
    assert result.exit_code != 0
    assert "Error: Illegal usage: --foo is mutually exclusive with --bar." in result.output

    # Second pair conflict
    result = runner.invoke(cli, ["--baz", "c", "--qux", "d"])
    assert result.exit_code != 0
    assert "Error: Illegal usage: --baz is mutually exclusive with --qux." in result.output

    # No conflicts
    result = runner.invoke(cli, ["--foo", "a", "--baz", "c"])
    assert result.exit_code == 0
    assert "foo=a, bar=None, baz=c, qux=None" in result.output


def test_conflict_in_subcommand():
    """Test mutual exclusion works in subcommands."""
    @click.group()
    def cli():
        pass

    @cli.command()
    @click.option("--foo", conflicts_with=["bar"])
    @click.option("--bar")
    def sub(foo, bar):
        click.echo(f"foo={foo}, bar={bar}")

    runner = CliRunner()
    result = runner.invoke(cli, ["sub", "--foo", "a", "--bar", "b"])
    assert result.exit_code != 0
    assert "Error: Illegal usage: --foo is mutually exclusive with --bar." in result.output

    result = runner.invoke(cli, ["sub", "--foo", "a"])
    assert result.exit_code == 0
    assert "foo=a, bar=None" in result.output


def test_multiple_occurrences_count_as_provided():
    """Test that multiple occurrences of a multiple option count as provided."""
    @click.command()
    @click.option("--add", multiple=True, conflicts_with=["remove"])
    @click.option("--remove", multiple=True)
    def cli(add, remove):
        click.echo(f"add={list(add)}, remove={list(remove)}")

    runner = CliRunner()
    # Multiple --add and one --remove should conflict
    result = runner.invoke(cli, ["--add", "a", "--add", "b", "--remove", "c"])
    assert result.exit_code != 0
    assert "Error: Illegal usage: --add is mutually exclusive with --remove." in result.output


def test_count_option_with_count_greater_than_zero():
    """Test that count option with count > 0 from command line counts as provided."""
    @click.command()
    @click.option("-v", "--verbose", count=True, conflicts_with=["quiet"])
    @click.option("-q", "--quiet", count=True)
    def cli(verbose, quiet):
        click.echo(f"verbose={verbose}, quiet={quiet}")

    runner = CliRunner()
    # -v -v -q should conflict (verbose=2, quiet=1)
    result = runner.invoke(cli, ["-v", "-v", "-q"])
    assert result.exit_code != 0
    assert "Error: Illegal usage: -v is mutually exclusive with -q." in result.output

    # -v -v should not conflict (quiet=0 from default)
    result = runner.invoke(cli, ["-v", "-v"])
    assert result.exit_code == 0
    assert "verbose=2, quiet=0" in result.output


def test_error_message_uses_primary_display_name():
    """Test that error message uses the primary display name (first opt)."""
    @click.command()
    @click.option("-f", "--foo", conflicts_with=["bar"])
    @click.option("-b", "--bar")
    def cli(foo, bar):
        click.echo(f"foo={foo}, bar={bar}")

    runner = CliRunner()
    result = runner.invoke(cli, ["-f", "a", "-b", "b"])
    assert result.exit_code != 0
    # Should use the first opt (-f) not the long form (--foo)
    assert "Error: Illegal usage: -f is mutually exclusive with -b." in result.output


def test_conflict_with_short_and_long_options():
    """Test conflict detection works regardless of short/long form used."""
    @click.command()
    @click.option("-f", "--foo", conflicts_with=["bar"])
    @click.option("-b", "--bar")
    def cli(foo, bar):
        click.echo(f"foo={foo}, bar={bar}")

    runner = CliRunner()
    # Short vs long
    result = runner.invoke(cli, ["-f", "a", "--bar", "b"])
    assert result.exit_code != 0
    assert "Error: Illegal usage: -f is mutually exclusive with -b." in result.output

    # Long vs short
    result = runner.invoke(cli, ["--foo", "a", "-b", "b"])
    assert result.exit_code != 0
    assert "Error: Illegal usage: -f is mutually exclusive with -b." in result.output

    # Short vs short
    result = runner.invoke(cli, ["-f", "a", "-b", "b"])
    assert result.exit_code != 0
    assert "Error: Illegal usage: -f is mutually exclusive with -b." in result.output


def test_no_conflict_when_secondary_option_used():
    """Test that secondary options (like --no-foo) work correctly."""
    @click.command()
    @click.option("--foo/--no-foo", default=True, conflicts_with=["bar"])
    @click.option("--bar")
    def cli(foo, bar):
        click.echo(f"foo={foo}, bar={bar}")

    runner = CliRunner()
    # --no-foo is the secondary option for the same parameter, not a conflict
    result = runner.invoke(cli, ["--no-foo", "--bar", "b"])
    assert result.exit_code == 0
    assert "foo=False, bar=b" in result.output

    # But explicit --foo conflicts with --bar
    result = runner.invoke(cli, ["--foo", "--bar", "b"])
    assert result.exit_code != 0
    assert "Error: Illegal usage: --foo is mutually exclusive with --bar." in result.output


def test_conflict_detection_order_independent():
    """Test that conflict is detected regardless of which option is processed first."""
    @click.command()
    @click.option("--foo", conflicts_with=["bar"])
    @click.option("--bar", conflicts_with=["foo"])
    def cli(foo, bar):
        click.echo(f"foo={foo}, bar={bar}")

    runner = CliRunner()
    # Both declare conflicts - should only raise one error
    result = runner.invoke(cli, ["--foo", "a", "--bar", "b"])
    assert result.exit_code != 0
    assert result.output.count("Error: Illegal usage") == 1

    # Reverse order on command line
    result = runner.invoke(cli, ["--bar", "b", "--foo", "a"])
    assert result.exit_code != 0
    assert result.output.count("Error: Illegal usage") == 1
