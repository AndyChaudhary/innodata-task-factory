import pytest
from click.testing import CliRunner
import click


def test_add_alias_basic():
    """Basic alias registration and invocation."""
    @click.group()
    def cli():
        pass

    @cli.command()
    def hello():
        click.echo("Hello!")

    cli.add_alias("hi", "hello")

    runner = CliRunner()
    result = runner.invoke(cli, ["hi"])
    assert result.exit_code == 0
    assert result.output == "Hello!\n"


def test_add_alias_multiple():
    """Multiple aliases for the same command."""
    @click.group()
    def cli():
        pass

    @cli.command()
    def start():
        click.echo("Starting...")

    cli.add_alias("begin", "start")
    cli.add_alias("run", "start")

    runner = CliRunner()
    for alias in ["begin", "run"]:
        result = runner.invoke(cli, [alias])
        assert result.exit_code == 0
        assert result.output == "Starting...\n"


def test_alias_not_in_list_commands():
    """Aliases are not listed by list_commands."""
    @click.group()
    def cli():
        pass

    @cli.command()
    def foo():
        pass

    cli.add_alias("bar", "foo")

    ctx = click.Context(cli)
    commands = cli.list_commands(ctx)
    assert commands == ["foo"]
    assert "bar" not in commands


def test_alias_not_in_help():
    """Aliases do not appear in help output."""
    @click.group()
    def cli():
        pass

    @cli.command()
    def deploy():
        """Deploy the application."""
        pass

    cli.add_alias("ship", "deploy")

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "deploy" in result.output
    assert "ship" not in result.output


def test_add_alias_command_not_registered():
    """Adding alias for non-existent command raises ValueError."""
    @click.group()
    def cli():
        pass

    with pytest.raises(ValueError, match=r"Command 'missing' is not registered\."):
        cli.add_alias("alias", "missing")


def test_add_alias_conflicts_with_existing_command():
    """Adding alias that matches an existing command name raises ValueError."""
    @click.group()
    def cli():
        pass

    @cli.command()
    def foo():
        pass

    with pytest.raises(ValueError, match=r"Alias 'foo' is already used\."):
        cli.add_alias("foo", "foo")


def test_add_alias_conflicts_with_existing_alias():
    """Adding duplicate alias raises ValueError."""
    @click.group()
    def cli():
        pass

    @cli.command()
    def foo():
        pass

    cli.add_alias("bar", "foo")

    with pytest.raises(ValueError, match=r"Alias 'bar' is already used\."):
        cli.add_alias("bar", "foo")


def test_alias_resolution_in_get_command():
    """get_command resolves aliases correctly."""
    @click.group()
    def cli():
        pass

    @cli.command()
    def build():
        pass

    cli.add_alias("compile", "build")

    ctx = click.Context(cli)
    cmd = cli.get_command(ctx, "compile")
    assert cmd is not None
    assert cmd.name == "build"

    # Non-existent alias returns None
    assert cli.get_command(ctx, "nonexistent") is None


def test_alias_works_with_chained_commands():
    """Aliases work in chain mode."""
    @click.group(chain=True)
    def cli():
        pass

    @cli.command()
    def step1():
        click.echo("Step 1")

    @cli.command()
    def step2():
        click.echo("Step 2")

    cli.add_alias("s1", "step1")
    cli.add_alias("s2", "step2")

    runner = CliRunner()
    result = runner.invoke(cli, ["s1", "s2"])
    assert result.exit_code == 0
    assert result.output == "Step 1\nStep 2\n"


def test_alias_with_token_normalize_func():
    """Aliases work with token normalization in resolve_command."""
    @click.group()
    def cli():
        pass

    @cli.command()
    def build_image():
        click.echo("Building image")

    # Command is registered as "build-image" (hyphens replace underscores)
    cli.add_alias("bi", "build-image")

    # Test get_command directly (no token normalization applied)
    ctx = click.Context(cli)
    cmd = cli.get_command(ctx, "bi")
    assert cmd is not None
    assert cmd.name == "build-image"

    cmd = cli.get_command(ctx, "build-image")
    assert cmd is not None
    assert cmd.name == "build-image"

    # Test full invocation with default token normalization (hyphens <-> underscores)
    runner = CliRunner()
    result = runner.invoke(cli, ["bi"])
    assert result.exit_code == 0
    assert result.output == "Building image\n"

    result = runner.invoke(cli, ["build-image"])
    assert result.exit_code == 0
    assert result.output == "Building image\n"

    # Test resolve_command with custom token_normalize_func
    @click.group()
    def cli2():
        pass

    @cli2.command()
    def deploy_app():
        click.echo("Deploying app")

    cli2.add_alias("deploy", "deploy-app")

    # Context with token_normalize_func that converts underscores to hyphens
    ctx2 = click.Context(cli2, token_normalize_func=lambda x: x.replace("_", "-"))

    # Alias resolution happens before token normalization in resolve_command
    cmd_name, cmd, args = cli2.resolve_command(ctx2, ["deploy"])
    assert cmd is not None
    assert cmd.name == "deploy-app"

    # Direct command name (with hyphen) works
    cmd_name, cmd, args = cli2.resolve_command(ctx2, ["deploy-app"])
    assert cmd is not None
    assert cmd.name == "deploy-app"

    # Normalized form (underscore) works via token normalization after alias check
    cmd_name, cmd, args = cli2.resolve_command(ctx2, ["deploy_app"])
    assert cmd is not None
    assert cmd.name == "deploy-app"


def test_command_added_after_alias_takes_precedence():
    """If a command is added with the same name as an existing alias, the command wins."""
    @click.group()
    def cli():
        pass

    @cli.command()
    def original():
        click.echo("Original")

    cli.add_alias("alias", "original")

    # Now add a real command named 'alias'
    @cli.command()
    def alias():
        click.echo("Real alias command")

    # The real command should be invoked
    runner = CliRunner()
    result = runner.invoke(cli, ["alias"])
    assert result.exit_code == 0
    assert result.output == "Real alias command\n"


def test_alias_works_with_command_collection():
    """Aliases work when Group is used in CommandCollection."""
    @click.group()
    def cli():
        pass

    @click.group()
    def other():
        pass

    @other.command()
    def deploy():
        click.echo("Deploying from other")

    other.add_alias("ship", "deploy")

    collection = click.CommandCollection(name="main", sources=[other])

    runner = CliRunner()
    result = runner.invoke(collection, ["ship"])
    assert result.exit_code == 0
    assert result.output == "Deploying from other\n"
