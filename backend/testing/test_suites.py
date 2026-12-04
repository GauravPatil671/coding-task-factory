"""Behavior-focused pytest test suites (happy path, edge cases, invalid inputs) per task."""


TEST_SUITES: dict[str, tuple[str, list[str]]] = {
    "feat-mutually-exclusive-options": (
        '''"""Feature tests for Option(conflicts_with=...) mutually exclusive options."""

import click
from click.testing import CliRunner


def test_conflicting_options_raise_usage_error():
    @click.command()
    @click.option("--json", "as_json", is_flag=True, conflicts_with=["as_yaml"])
    @click.option("--yaml", "as_yaml", is_flag=True)
    def cmd(as_json, as_yaml):
        click.echo(f"json={as_json},yaml={as_yaml}")

    runner = CliRunner()
    res = runner.invoke(cmd, ["--json", "--yaml"])
    assert res.exit_code == 2
    assert "--json" in res.output
    assert "--yaml" in res.output


def test_single_conflicting_option_succeeds():
    @click.command()
    @click.option("--json", "as_json", is_flag=True, conflicts_with=["as_yaml"])
    @click.option("--yaml", "as_yaml", is_flag=True)
    def cmd(as_json, as_yaml):
        click.echo(f"json={as_json},yaml={as_yaml}")

    runner = CliRunner()
    res_json = runner.invoke(cmd, ["--json"])
    assert res_json.exit_code == 0
    assert "json=True,yaml=False" in res_json.output

    res_yaml = runner.invoke(cmd, ["--yaml"])
    assert res_yaml.exit_code == 0
    assert "json=False,yaml=True" in res_yaml.output


def test_default_values_do_not_trigger_false_conflict():
    @click.command()
    @click.option("--fast", is_flag=True, default=False, conflicts_with=["slow"])
    @click.option("--slow", is_flag=True, default=False)
    def cmd(fast, slow):
        click.echo(f"fast={fast},slow={slow}")

    runner = CliRunner()
    res = runner.invoke(cmd, [])
    assert res.exit_code == 0
    assert "fast=False,slow=False" in res.output


def test_conflict_triggered_via_envvar():
    @click.command()
    @click.option("--alpha", envvar="APP_ALPHA", conflicts_with=["beta"])
    @click.option("--beta", envvar="APP_BETA")
    def cmd(alpha, beta):
        click.echo(f"{alpha}:{beta}")

    runner = CliRunner()
    res = runner.invoke(cmd, ["--beta", "b"], env={"APP_ALPHA": "a"})
    assert res.exit_code == 2
    assert "--alpha" in res.output
''',
        [
            "test_conflicting_options_raise_usage_error",
            "test_single_conflicting_option_succeeds",
            "test_default_values_do_not_trigger_false_conflict",
            "test_conflict_triggered_via_envvar",
        ],
    ),
    "feat-group-command-aliases": (
        '''"""Feature tests for Group command aliases."""

import pytest
import click
from click.testing import CliRunner


def test_invoke_command_via_alias():
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["co", "chk"])
    def checkout():
        click.echo("checked out")

    runner = CliRunner()
    for name in ("checkout", "co", "chk"):
        res = runner.invoke(cli, [name])
        assert res.exit_code == 0
        assert "checked out" in res.output


def test_group_help_displays_aliases():
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["st"])
    def status():
        """Show working tree status."""

    runner = CliRunner()
    res = runner.invoke(cli, ["--help"])
    assert res.exit_code == 0
    assert "status (st)" in res.output


def test_add_command_and_nested_group_aliases():
    @click.group()
    def cli():
        pass

    @cli.group(aliases=["cfg"])
    def config():
        pass

    @config.command(aliases=["ls"])
    def list_items():
        click.echo("items")

    runner = CliRunner()
    res = runner.invoke(cli, ["cfg", "ls"])
    assert res.exit_code == 0
    assert "items" in res.output


def test_alias_collision_raises_value_error():
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["b"])
    def build():
        pass

    with pytest.raises(ValueError):
        @cli.command(aliases=["b"])
        def bundle():
            pass

    with pytest.raises(ValueError):
        @cli.command(aliases=["same"])
        def same():
            pass
''',
        [
            "test_invoke_command_via_alias",
            "test_group_help_displays_aliases",
            "test_add_command_and_nested_group_aliases",
            "test_alias_collision_raises_value_error",
        ],
    ),
    "feat-bytesize-param-type": (
        '''"""Feature tests for click.ByteSize parameter type."""

import click
from click.testing import CliRunner


def test_bytesize_si_and_iec_units():
    si_type = click.ByteSize()
    assert si_type.convert("10KB", None, None) == 10_000
    assert si_type.convert("2MB", None, None) == 2_000_000
    assert si_type.convert("2MiB", None, None) == 2 * 1024 * 1024
    assert si_type.convert(" 1.5 KiB ", None, None) == 1536

    bin_type = click.ByteSize(binary=True)
    assert bin_type.convert("10KB", None, None) == 10_240


def test_bytesize_cli_integration_and_metavar():
    @click.command()
    @click.option("--limit", type=click.ByteSize())
    def cmd(limit):
        click.echo(f"limit={limit}")

    runner = CliRunner()
    res = runner.invoke(cmd, ["--limit", "512B"])
    assert res.exit_code == 0
    assert "limit=512" in res.output

    help_res = runner.invoke(cmd, ["--help"])
    assert "BYTES" in help_res.output


def test_bytesize_bounds_and_invalid_inputs():
    @click.command()
    @click.option("--size", type=click.ByteSize(min_bytes=1024, max_bytes=4096))
    def cmd(size):
        click.echo(size)

    runner = CliRunner()
    assert runner.invoke(cmd, ["--size", "512B"]).exit_code == 2
    assert runner.invoke(cmd, ["--size", "10KB"]).exit_code == 2
    assert runner.invoke(cmd, ["--size", "-5MB"]).exit_code == 2
    assert runner.invoke(cmd, ["--size", "10XB"]).exit_code == 2
    assert runner.invoke(cmd, ["--size", "not-a-size"]).exit_code == 2
    assert runner.invoke(cmd, ["--size", "2KiB"]).exit_code == 0
''',
        [
            "test_bytesize_si_and_iec_units",
            "test_bytesize_cli_integration_and_metavar",
            "test_bytesize_bounds_and_invalid_inputs",
        ],
    ),
    "feat-markdown-help-formatter": (
        '''"""Feature tests for Command.get_help_markdown()."""

import click


def test_command_get_help_markdown_renders_sections():
    @click.command(help="Deploy the application.")
    @click.option("--env", default="prod", help="Target environment.")
    @click.option("--secret", hidden=True, help="Hidden option.")
    def deploy(env, secret):
        pass

    with click.Context(deploy, info_name="deploy") as ctx:
        md = deploy.get_help_markdown(ctx)

    assert "# deploy" in md
    assert "```text" in md
    assert "Deploy the application." in md
    assert "## Options" in md
    assert "--env" in md
    assert "--secret" not in md


def test_group_get_help_markdown_includes_commands_and_preserves_plain_help():
    @click.group(help="Root CLI.")
    def cli():
        pass

    @cli.command(help="Run tests.")
    def test():
        pass

    @cli.command(hidden=True)
    def internal():
        pass

    with click.Context(cli, info_name="cli") as ctx:
        md = cli.get_help_markdown(ctx)
        plain = cli.get_help(ctx)

    assert "## Commands" in md
    assert "`test`" in md
    assert "internal" not in md
    assert "Usage: cli" in plain
    assert "# cli" not in plain
''',
        [
            "test_command_get_help_markdown_renders_sections",
            "test_group_get_help_markdown_includes_commands_and_preserves_plain_help",
        ],
    ),
    "feat-clirunner-env-file": (
        '''"""Feature tests for CliRunner.invoke(..., env_file=...)."""

import os
import pytest
import click
from click.testing import CliRunner


def test_clirunner_loads_env_file_and_respects_overrides(tmp_path):
    env_path = tmp_path / ".env"
    env_path.write_text(
        "# Comment line\\n"
        "\\n"
        "APP_TOKEN=abc123\\n"
        'export APP_GREETING="hello world"\\n'
        "APP_OVERRIDE=from_file\\n",
        encoding="utf-8",
    )

    @click.command()
    @click.option("--token", envvar="APP_TOKEN")
    @click.option("--greeting", envvar="APP_GREETING")
    @click.option("--override", envvar="APP_OVERRIDE")
    def cmd(token, greeting, override):
        click.echo(f"{token}|{greeting}|{override}")

    runner = CliRunner()
    res = runner.invoke(cmd, env_file=env_path, env={"APP_OVERRIDE": "from_env"})
    assert res.exit_code == 0
    assert "abc123|hello world|from_env" in res.output
    assert "APP_TOKEN" not in os.environ


def test_clirunner_env_file_missing_and_malformed(tmp_path):
    @click.command()
    def cmd():
        click.echo("ok")

    runner = CliRunner()
    with pytest.raises(FileNotFoundError):
        runner.invoke(cmd, env_file=tmp_path / "does_not_exist.env")

    bad_env = tmp_path / "bad.env"
    bad_env.write_text("INVALID_LINE_NO_EQUALS\\n", encoding="utf-8")
    with pytest.raises(ValueError):
        runner.invoke(cmd, env_file=bad_env)
''',
        [
            "test_clirunner_loads_env_file_and_respects_overrides",
            "test_clirunner_env_file_missing_and_malformed",
        ],
    ),
}
