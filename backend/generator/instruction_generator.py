"""TaskInstructionGenerator: builds self-contained instruction.md files from selected tasks."""

import logging
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from backend.analyzer.models import RepositoryAnalysis
from backend.generator.models import ModuleContextSummary, TaskInstructionSpec
from backend.variation.models import SelectedTask

logger = logging.getLogger("coding_task_factory.generator")

_DETAILED_SPECS: dict[str, list[str]] = {
    "feat-mutually-exclusive-options": [
        "Add an optional `conflicts_with: cabc.Sequence[str] | None = None` parameter to `click.Option.__init__()` and store it on the `Option` instance.",
        "Include `conflicts_with` in `Option.to_info_dict()` when non-empty.",
        "During `Command.parse_args()` (after all parameters are parsed into `ctx.params` and `ctx` parameter sources are recorded), validate every `Option` that has `conflicts_with` set.",
        "An option participates in a conflict check only when its `ParameterSource` in `ctx.get_parameter_source(param.name)` is NOT `ParameterSource.DEFAULT` and NOT `None` (i.e., it was explicitly supplied via `COMMANDLINE`, `ENVIRONMENT`, or `DEFAULT_MAP`).",
        "If an option and any parameter name listed in its `conflicts_with` are both explicitly provided, raise `click.UsageError` with a clear message naming both options (e.g., `'--json' cannot be used together with '--yaml'`).",
        "Validate `conflicts_with` cleanly even if declared on only one of the two conflicting options (one-sided) or on both (symmetric).",
    ],
    "feat-group-command-aliases": [
        "Add an optional `aliases: cabc.Sequence[str] | None = None` parameter to `Group.add_command()`, `Group.command()`, and `Group.group()`.",
        "Maintain an alias mapping (e.g. `self._aliases: dict[str, str]` or `command_aliases`) on `Group` mapping each alias string to its primary command name.",
        "Raise `ValueError` if an alias collides with an already-registered command name, another registered alias, or the command's own primary name.",
        "Update `Group.get_command(ctx, cmd_name)` so that if `cmd_name` is not directly in `self.commands` but exists in the alias mapping, it returns the target `Command`.",
        "Update `Group.format_commands(ctx, formatter)` so that primary commands with aliases display their aliases next to the command name (e.g. `checkout (co, chk)`), without duplicating the command as a separate row.",
    ],
    "feat-bytesize-param-type": [
        "Create a `ByteSize(ParamType)` class in `click.types` and export `ByteSize` from `click` (`click/__init__.py` and `click.types.__all__`).",
        "Support `__init__(self, binary: bool = False, min_bytes: int | None = None, max_bytes: int | None = None)` on `ByteSize`.",
        "Set `name = 'bytesize'` and implement `get_metavar(self, param, ctx)` returning `'BYTES'`.",
        "In `convert(self, value, param, ctx)`: accept `int` (not `bool`), numeric strings (e.g. `'1024'`), and strings with unit suffixes (`B`, `KB`/`K`, `MB`/`M`, `GB`/`G`, `TB`/`T`, `KiB`, `MiB`, `GiB`, `TiB`, case-insensitive, optional whitespace between number and unit).",
        "Use powers of 1024 for `KiB`/`MiB`/`GiB`/`TiB` always, and for `KB`/`MB`/`GB`/`TB` use powers of 1000 when `binary=False` (default) or powers of 1024 when `binary=True`.",
        "Support decimal/float coefficients (e.g. `'1.5KiB'` -> `1536`) converted to `int`, and raise `self.fail(...)` (`BadParameter`) on negative values, unknown units, malformed strings, or values outside `[min_bytes, max_bytes]`.",
    ],
    "feat-markdown-help-formatter": [
        "Add `get_help_markdown(self, ctx: Context) -> str` on `click.core.Command` (and inherited/extended by `Group`).",
        "Add `format_markdown_help(self, ctx: Context)` or a Markdown rendering helper on `HelpFormatter` / `Command` that produces clean GitHub-Flavored Markdown.",
        "Include: a level-1 heading `# <command_path>`, a fenced ```text usage block (`ctx.command.collect_usage_pieces(ctx)`), the command's help description, an `## Options` Markdown table (or list) with option flags, type/metavar, and help text, and a `## Commands` section for `Group` subcommands.",
        "Exclude hidden options (`option.hidden`) and hidden commands (`cmd.hidden`), matching standard Click help visibility rules.",
        "Leave existing `Command.get_help()` and `HelpFormatter.getvalue()` plain-text formatting completely unchanged.",
    ],
    "feat-clirunner-env-file": [
        "Add an optional `env_file: str | os.PathLike[str] | None = None` parameter to `CliRunner.invoke()` in `click.testing`.",
        "When `env_file` is provided, read and parse the file line-by-line (UTF-8): ignore blank lines and `#` comment lines, optionally strip a leading `export ` prefix, split on the first `=`, and strip matching surrounding single or double quotes from values.",
        "Raise `FileNotFoundError` if `env_file` does not exist, and `ValueError` if a non-empty, non-comment line lacks `=` or has an empty variable name.",
        "Merge parsed variables with `self.env` and the explicit `env` argument to `invoke()` such that explicit `env` values override `env_file` values.",
        "Ensure `CliRunner.isolation()` restores `os.environ` cleanly after invocation so `env_file` variables never leak between test runs.",
    ],
}


class TaskInstructionGenerator:
    """Generates self-contained instruction.md files using a Jinja2 template."""

    def __init__(self, template_dir: Path | None = None) -> None:
        default_dir = Path(__file__).resolve().parents[2] / "templates"
        self.template_dir = template_dir or default_dir
        self.env = Environment(
            loader=FileSystemLoader(str(self.template_dir)),
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def build_spec(
        self,
        selected_task: SelectedTask,
        analysis: RepositoryAnalysis,
    ) -> TaskInstructionSpec:
        """Build a TaskInstructionSpec enriched with repository AST context."""
        cand = selected_task.candidate
        mod_map = {m.module_name: m for m in analysis.source_modules}

        target_files: list[str] = []
        module_context: list[ModuleContextSummary] = []

        for mod_name in cand.target_modules:
            mod = mod_map.get(mod_name)
            if mod is not None:
                target_files.append(mod.relative_path)
                module_context.append(
                    ModuleContextSummary(
                        module_name=mod.module_name,
                        relative_path=mod.relative_path,
                        classes=[c.name for c in mod.classes[:12]],
                        functions=[f.name for f in mod.functions[:12]],
                    )
                )

        if not target_files:
            target_files = [f"{m.replace('.', '/')}.py" for m in cand.target_modules]

        detailed_reqs = _DETAILED_SPECS.get(
            cand.candidate_id,
            [
                f"Implement `{sym}` in {', '.join(cand.target_modules)}."
                for sym in cand.proposed_public_symbols
            ]
            + [cand.proposed_behavior],
        )

        project_name = analysis.dependencies.project_name or "pallets/click"
        background = (
            f"The target repository is `{project_name}` at verified commit `{analysis.commit_hash}`. "
            f"This task extends `{', '.join(cand.target_modules)}` while preserving full backwards "
            f"compatibility with existing behavior and all existing tests."
        )

        constraints = [
            f"Do not modify behavior unrelated to `{cand.title}`.",
            "Preserve backwards compatibility with all existing public APIs and signatures.",
            "All existing repository tests must continue to pass without modification.",
            "Do not add external third-party runtime dependencies or network calls.",
            "Follow the codebase's existing typing, docstring, and exception conventions.",
        ]

        testing_req = (
            "Write and run `pytest` unit tests covering: (1) all acceptance criteria for the new "
            "feature, (2) listed edge cases, and (3) invalid inputs / error handling. "
            "Verify that the full existing `pytest` suite also passes."
        )

        return TaskInstructionSpec(
            task_id=selected_task.task_id,
            title=cand.title,
            category=cand.category,
            project_name=project_name,
            commit_hash=analysis.commit_hash,
            target_files=target_files,
            problem_statement=cand.problem_statement,
            background_context=background,
            module_context=module_context,
            detailed_requirements=detailed_reqs,
            expected_behavior=cand.proposed_behavior,
            acceptance_criteria=cand.acceptance_criteria,
            constraints=constraints,
            edge_cases=cand.edge_cases,
            testing_requirements=testing_req,
        )

    def render_instruction(self, spec: TaskInstructionSpec) -> str:
        """Render a TaskInstructionSpec into Markdown using instruction.md.j2."""
        template = self.env.get_template("instruction.md.j2")
        return template.render(spec=spec)

    def generate_for_task(
        self,
        selected_task: SelectedTask,
        analysis: RepositoryAnalysis,
        output_path: Path,
    ) -> Path:
        """Build spec, render instruction.md, write to disk, and return its path."""
        spec = self.build_spec(selected_task, analysis)
        content = self.render_instruction(spec)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(content, encoding="utf-8")
        logger.info("Generated instruction.md for %s at %s", selected_task.task_id, output_path)
        return output_path
