"""Deterministic reference implementations for the 5 Click feature tasks."""

from pathlib import Path


def _replace_once(file_path: Path, target: str, replacement: str) -> None:
    """Replace an exact snippet in file_path, raising ValueError if not found uniquely."""
    text = file_path.read_text(encoding="utf-8")
    count = text.count(target)
    if count != 1:
        raise ValueError(
            f"Expected exactly 1 occurrence of target in {file_path}, found {count}."
        )
    file_path.write_text(text.replace(target, replacement, 1), encoding="utf-8")


def apply_conflicts_with(workspace: Path) -> list[str]:
    """Task 1: Add Option(conflicts_with=...) validation to click.core."""
    core_py = workspace / "src" / "click" / "core.py"

    # 1. Add conflicts_with parameter and attribute to Option.__init__
    _replace_once(
        core_py,
        "        deprecated: bool | str = False,\n        **attrs: t.Any,",
        "        deprecated: bool | str = False,\n        conflicts_with: cabc.Sequence[str] | None = None,\n        **attrs: t.Any,",
    )
    _replace_once(
        core_py,
        "        self.show_envvar = show_envvar",
        "        self.show_envvar = show_envvar\n        self.conflicts_with: tuple[str, ...] = tuple(conflicts_with) if conflicts_with else ()",
    )

    # 2. Validate conflicts_with in Command.parse_args after ctx.params is populated
    _replace_once(
        core_py,
        "        for name, value in ctx.params.items():\n            if value is UNSET:\n                ctx.params[name] = None",
        "        for name, value in ctx.params.items():\n"
        "            if value is UNSET:\n"
        "                ctx.params[name] = None\n\n"
        "        self._validate_option_conflicts(ctx)",
    )

    _replace_once(
        core_py,
        "        ctx.args = args\n        ctx._opt_prefixes.update(parser._opt_prefixes)\n        return args",
        "        ctx.args = args\n        ctx._opt_prefixes.update(parser._opt_prefixes)\n        return args\n\n"
        "    def _validate_option_conflicts(self, ctx: Context) -> None:\n"
        "        \"\"\"Raise UsageError if any mutually exclusive options were both provided.\"\"\"\n"
        "        params_by_name = {p.name: p for p in self.get_params(ctx) if p.name}\n"
        "        active_sources = {\n"
        "            ParameterSource.COMMANDLINE,\n"
        "            ParameterSource.ENVIRONMENT,\n"
        "            ParameterSource.DEFAULT_MAP,\n"
        "        }\n"
        "        for param in self.get_params(ctx):\n"
        "            if not isinstance(param, Option) or not param.conflicts_with or not param.name:\n"
        "                continue\n"
        "            if ctx.get_parameter_source(param.name) not in active_sources:\n"
        "                continue\n"
        "            for other_name in param.conflicts_with:\n"
        "                if other_name == param.name:\n"
        "                    continue\n"
        "                if ctx.get_parameter_source(other_name) in active_sources:\n"
        "                    other_param = params_by_name.get(other_name)\n"
        "                    first_label = param.opts[0] if param.opts else param.name\n"
        "                    second_label = (\n"
        "                        other_param.opts[0]\n"
        "                        if other_param is not None and other_param.opts\n"
        "                        else other_name\n"
        "                    )\n"
        "                    raise UsageError(\n"
        "                        f\"Illegal usage: '{first_label}' cannot be used together with '{second_label}'.\",\n"
        "                        ctx=ctx,\n"
        "                    )",
    )
    return ["src/click/core.py"]


def apply_group_aliases(workspace: Path) -> list[str]:
    """Task 2: Add command aliases support to click.core.Group."""
    core_py = workspace / "src" / "click" / "core.py"

    _replace_once(
        core_py,
        "        #: The registered subcommands by their exported names.\n        self.commands = commands",
        "        #: The registered subcommands by their exported names.\n"
        "        self.commands = commands\n"
        "        #: Mapping of command aliases to primary command names.\n"
        "        self._aliases: dict[str, str] = {}\n"
        "        self._command_aliases: dict[str, list[str]] = {}",
    )

    _replace_once(
        core_py,
        "    def add_command(self, cmd: Command, name: str | None = None) -> None:\n"
        "        \"\"\"Registers another :class:`Command` with this group.  If the name\n"
        "        is not provided, the name of the command is used.\n"
        "        \"\"\"\n"
        "        name = name or cmd.name\n"
        "        if name is None:\n"
        "            raise TypeError(\"Command has no name.\")\n"
        "        _check_nested_chain(self, name, cmd, register=True)\n"
        "        self.commands[name] = cmd",
        "    def add_command(\n"
        "        self,\n"
        "        cmd: Command,\n"
        "        name: str | None = None,\n"
        "        aliases: cabc.Sequence[str] | None = None,\n"
        "    ) -> None:\n"
        "        \"\"\"Registers another :class:`Command` with this group.  If the name\n"
        "        is not provided, the name of the command is used.\n"
        "        \"\"\"\n"
        "        name = name or cmd.name\n"
        "        if name is None:\n"
        "            raise TypeError(\"Command has no name.\")\n"
        "        if name in self._aliases:\n"
        "            raise ValueError(f\"Command name '{name}' conflicts with an existing alias.\")\n"
        "        alias_list = list(aliases) if aliases else []\n"
        "        for alias in alias_list:\n"
        "            if alias == name:\n"
        "                raise ValueError(f\"Alias '{alias}' cannot be the same as command name '{name}'.\")\n"
        "            if alias in self.commands or alias in self._aliases:\n"
        "                raise ValueError(f\"Alias '{alias}' is already registered.\")\n"
        "        _check_nested_chain(self, name, cmd, register=True)\n"
        "        self.commands[name] = cmd\n"
        "        if alias_list:\n"
        "            self._command_aliases[name] = alias_list\n"
        "            for alias in alias_list:\n"
        "                self._aliases[alias] = name",
    )

    _replace_once(
        core_py,
        "        def decorator(f: t.Callable[..., t.Any]) -> Command:\n"
        "            cmd: Command = command(*args, **kwargs)(f)\n"
        "            self.add_command(cmd)\n"
        "            return cmd",
        "        aliases = kwargs.pop(\"aliases\", None)\n\n"
        "        def decorator(f: t.Callable[..., t.Any]) -> Command:\n"
        "            cmd: Command = command(*args, **kwargs)(f)\n"
        "            self.add_command(cmd, aliases=aliases)\n"
        "            return cmd",
    )

    _replace_once(
        core_py,
        "        def decorator(f: t.Callable[..., t.Any]) -> Group:\n"
        "            cmd: Group = group(*args, **kwargs)(f)\n"
        "            self.add_command(cmd)\n"
        "            return cmd",
        "        aliases = kwargs.pop(\"aliases\", None)\n\n"
        "        def decorator(f: t.Callable[..., t.Any]) -> Group:\n"
        "            cmd: Group = group(*args, **kwargs)(f)\n"
        "            self.add_command(cmd, aliases=aliases)\n"
        "            return cmd",
    )

    _replace_once(
        core_py,
        "    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:\n"
        "        \"\"\"Given a context and a command name, this returns a :class:`Command`\n"
        "        object if it exists or returns ``None``.\n"
        "        \"\"\"\n"
        "        return self.commands.get(cmd_name)",
        "    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:\n"
        "        \"\"\"Given a context and a command name, this returns a :class:`Command`\n"
        "        object if it exists or returns ``None``.\n"
        "        \"\"\"\n"
        "        if cmd_name in self.commands:\n"
        "            return self.commands[cmd_name]\n"
        "        target_name = self._aliases.get(cmd_name)\n"
        "        if target_name is not None:\n"
        "            return self.commands.get(target_name)\n"
        "        return None",
    )

    _replace_once(
        core_py,
        "            commands.append((subcommand, cmd))",
        "            aliases = self._command_aliases.get(subcommand, [])\n"
        "            display_name = f\"{subcommand} ({', '.join(aliases)})\" if aliases else subcommand\n"
        "            commands.append((display_name, cmd))",
    )
    return ["src/click/core.py"]


def apply_bytesize_param_type(workspace: Path) -> list[str]:
    """Task 3: Add ByteSize(ParamType) to click.types and export in click.__init__."""
    types_py = workspace / "src" / "click" / "types.py"
    init_py = workspace / "src" / "click" / "__init__.py"

    bytesize_code = (
        "\n\nclass ByteSize(ParamType[int]):\n"
        '    """Converts human-readable byte size strings (e.g. ``10MB``, ``2GiB``) to integer bytes."""\n\n'
        '    name = "bytesize"\n'
        "    _SI_UNITS: t.ClassVar[dict[str, int]] = {\n"
        '        "b": 1,\n'
        '        "k": 1000,\n'
        '        "kb": 1000,\n'
        '        "m": 1000**2,\n'
        '        "mb": 1000**2,\n'
        '        "g": 1000**3,\n'
        '        "gb": 1000**3,\n'
        '        "t": 1000**4,\n'
        '        "tb": 1000**4,\n'
        "    }\n"
        "    _IEC_UNITS: t.ClassVar[dict[str, int]] = {\n"
        '        "b": 1,\n'
        '        "k": 1024,\n'
        '        "kb": 1024,\n'
        '        "kib": 1024,\n'
        '        "m": 1024**2,\n'
        '        "mb": 1024**2,\n'
        '        "mib": 1024**2,\n'
        '        "g": 1024**3,\n'
        '        "gb": 1024**3,\n'
        '        "gib": 1024**3,\n'
        '        "t": 1024**4,\n'
        '        "tb": 1024**4,\n'
        '        "tib": 1024**4,\n'
        "    }\n\n"
        "    def __init__(\n"
        "        self,\n"
        "        binary: bool = False,\n"
        "        min_bytes: int | None = None,\n"
        "        max_bytes: int | None = None,\n"
        "    ) -> None:\n"
        "        self.binary = binary\n"
        "        self.min_bytes = min_bytes\n"
        "        self.max_bytes = max_bytes\n\n"
        "    def get_metavar(self, param: Parameter, ctx: Context) -> str:\n"
        '        return "BYTES"\n\n'
        "    def convert(\n"
        "        self, value: t.Any, param: Parameter | None, ctx: Context | None\n"
        "    ) -> int:\n"
        "        import re\n\n"
        "        if isinstance(value, bool):\n"
        '            self.fail(f"{value!r} is not a valid byte size.", param, ctx)\n'
        "        if isinstance(value, int):\n"
        "            result = value\n"
        "        elif isinstance(value, str):\n"
        "            stripped = value.strip()\n"
        '            match = re.fullmatch(r"([+-]?\\d+(?:\\.\\d+)?)\\s*([a-zA-Z]*)", stripped)\n'
        "            if not match:\n"
        '                self.fail(f"{value!r} is not a valid byte size.", param, ctx)\n'
        "            num_str, unit = match.groups()\n"
        "            unit_key = unit.lower()\n"
        "            if not unit_key:\n"
        "                multiplier = 1\n"
        '            elif unit_key.endswith("ib") or self.binary:\n'
        "                multiplier = self._IEC_UNITS.get(unit_key, 0)\n"
        "            else:\n"
        "                multiplier = self._SI_UNITS.get(unit_key, 0)\n"
        "            if multiplier == 0:\n"
        '                self.fail(f"Unknown byte size unit {unit!r} in {value!r}.", param, ctx)\n'
        "            result = int(round(float(num_str) * multiplier))\n"
        "        else:\n"
        '            self.fail(f"{value!r} is not a valid byte size.", param, ctx)\n\n'
        "        if result < 0:\n"
        '            self.fail(f"Byte size {result} must not be negative.", param, ctx)\n'
        "        if self.min_bytes is not None and result < self.min_bytes:\n"
        '            self.fail(f"Byte size {result} is smaller than minimum {self.min_bytes}.", param, ctx)\n'
        "        if self.max_bytes is not None and result > self.max_bytes:\n"
        '            self.fail(f"Byte size {result} is larger than maximum {self.max_bytes}.", param, ctx)\n'
        "        return result\n"
    )

    types_text = types_py.read_text(encoding="utf-8")
    types_py.write_text(types_text + bytesize_code, encoding="utf-8")

    _replace_once(
        init_py,
        "from .types import BOOL as BOOL",
        "from .types import BOOL as BOOL\nfrom .types import ByteSize as ByteSize",
    )
    return ["src/click/types.py", "src/click/__init__.py"]


def apply_markdown_help(workspace: Path) -> list[str]:
    """Task 4: Add Command.get_help_markdown(ctx) in click.core."""
    core_py = workspace / "src" / "click" / "core.py"

    _replace_once(
        core_py,
        "    def get_help(self, ctx: Context) -> str:\n"
        '        """Formats the help into a string and returns it.\n\n'
        "        Calls :meth:`format_help` internally.\n"
        '        """\n'
        "        formatter = ctx.make_formatter()\n"
        "        self.format_help(ctx, formatter)\n"
        '        return formatter.getvalue().rstrip("\\n")',
        "    def get_help(self, ctx: Context) -> str:\n"
        '        """Formats the help into a string and returns it.\n\n'
        "        Calls :meth:`format_help` internally.\n"
        '        """\n'
        "        formatter = ctx.make_formatter()\n"
        "        self.format_help(ctx, formatter)\n"
        '        return formatter.getvalue().rstrip("\\n")\n\n'
        "    def get_help_markdown(self, ctx: Context) -> str:\n"
        '        """Format the command help as GitHub-Flavored Markdown."""\n'
        "        lines: list[str] = []\n"
        '        title = ctx.command_path or self.name or "command"\n'
        '        lines.append(f"# {title}")\n'
        '        lines.append("")\n\n'
        "        usage_pieces = self.collect_usage_pieces(ctx)\n"
        '        usage = f"{title} {\' \'.join(usage_pieces)}".strip()\n'
        '        lines.extend(["## Usage", "", "```text", usage, "```", ""])\n\n'
        "        if self.help:\n"
        '            help_body = inspect.cleandoc(self.help).partition("\\f")[0].strip()\n'
        "            if help_body:\n"
        "                lines.extend([help_body, \"\"])\n\n"
        "        opts = []\n"
        "        for param in self.get_params(ctx):\n"
        "            if isinstance(param, Argument) or getattr(param, \"hidden\", False):\n"
        "                continue\n"
        "            rec = param.get_help_record(ctx)\n"
        "            if rec is not None:\n"
        "                opts.append(rec)\n"
        "        if opts:\n"
        '            lines.extend(["## Options", "", "| Option | Description |", "| --- | --- |"])\n'
        "            for opt_names, opt_help in opts:\n"
        '                escaped_names = opt_names.replace("|", "\\\\|")\n'
        '                escaped_help = opt_help.replace("|", "\\\\|").replace("\\n", " ")\n'
        '                lines.append(f"| `{escaped_names}` | {escaped_help} |")\n'
        '            lines.append("")\n\n'
        "        if isinstance(self, Group):\n"
        "            subcommands = []\n"
        "            for sub_name in self.list_commands(ctx):\n"
        "                sub_cmd = self.get_command(ctx, sub_name)\n"
        "                if sub_cmd is not None and not sub_cmd.hidden:\n"
        "                    subcommands.append((sub_name, sub_cmd.get_short_help_str()))\n"
        "            if subcommands:\n"
        '                lines.extend(["## Commands", "", "| Command | Description |", "| --- | --- |"])\n'
        "                for sub_name, sub_help in subcommands:\n"
        '                    lines.append(f"| `{sub_name}` | {sub_help} |")\n'
        '                lines.append("")\n\n'
        '        return "\\n".join(lines).rstrip() + "\\n"',
    )
    return ["src/click/core.py"]


def apply_clirunner_env_file(workspace: Path) -> list[str]:
    """Task 5: Add env_file support to CliRunner.invoke in click.testing."""
    testing_py = workspace / "src" / "click" / "testing.py"

    _replace_once(
        testing_py,
        "    def invoke(\n"
        "        self,\n"
        "        cli: Command,\n"
        "        args: str | cabc.Sequence[str] | None = None,\n"
        "        input: str | bytes | t.IO[t.Any] | None = None,\n"
        "        env: cabc.Mapping[str, str | None] | None = None,\n"
        "        catch_exceptions: bool | None = None,\n"
        "        color: bool = False,\n"
        "        **extra: t.Any,\n"
        "    ) -> Result:",
        "    @staticmethod\n"
        "    def _parse_env_file(env_file: str | os.PathLike[str]) -> dict[str, str]:\n"
        '        """Parse a .env file into a dictionary of environment variables."""\n'
        "        path = os.fspath(env_file)\n"
        '        with open(path, encoding="utf-8") as fh:\n'
        "            raw_lines = fh.read().splitlines()\n"
        "        parsed: dict[str, str] = {}\n"
        "        for lineno, raw_line in enumerate(raw_lines, start=1):\n"
        "            line = raw_line.strip()\n"
        '            if not line or line.startswith("#"):\n'
        "                continue\n"
        '            if line.startswith("export "):\n'
        '                line = line[len("export "):].strip()\n'
        '            if "=" not in line:\n'
        '                raise ValueError(f"Invalid env_file line {lineno}: missing \'=\'")\n'
        '            key, value = line.split("=", 1)\n'
        "            key = key.strip()\n"
        "            if not key:\n"
        '                raise ValueError(f"Invalid env_file line {lineno}: empty key")\n'
        "            value = value.strip()\n"
        '            if len(value) >= 2 and value[0] == value[-1] and value[0] in (\'"\', "\'"):\n'
        "                value = value[1:-1]\n"
        "            parsed[key] = value\n"
        "        return parsed\n\n"
        "    def invoke(\n"
        "        self,\n"
        "        cli: Command,\n"
        "        args: str | cabc.Sequence[str] | None = None,\n"
        "        input: str | bytes | t.IO[t.Any] | None = None,\n"
        "        env: cabc.Mapping[str, str | None] | None = None,\n"
        "        catch_exceptions: bool | None = None,\n"
        "        color: bool = False,\n"
        "        env_file: str | os.PathLike[str] | None = None,\n"
        "        **extra: t.Any,\n"
        "    ) -> Result:",
    )

    _replace_once(
        testing_py,
        "        with self.isolation(input=input, env=env, color=color) as outstreams:",
        "        merged_env: dict[str, str | None] | None = None\n"
        "        if env_file is not None:\n"
        "            merged_env = dict(self._parse_env_file(env_file))\n"
        "            if env:\n"
        "                merged_env.update(env)\n"
        "        else:\n"
        "            merged_env = dict(env) if env is not None else None\n\n"
        "        with self.isolation(input=input, env=merged_env, color=color) as outstreams:",
    )
    return ["src/click/testing.py"]


IMPLEMENTATIONS = {
    "feat-mutually-exclusive-options": apply_conflicts_with,
    "feat-group-command-aliases": apply_group_aliases,
    "feat-bytesize-param-type": apply_bytesize_param_type,
    "feat-markdown-help-formatter": apply_markdown_help,
    "feat-clirunner-env-file": apply_clirunner_env_file,
}
