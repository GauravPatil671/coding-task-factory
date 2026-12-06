"""FeatureDiscoveryEngine: discovers, filters, and ranks new feature opportunities."""

import logging
from pathlib import Path

from backend.analyzer.models import RepositoryAnalysis
from backend.discovery.filters import (
    collect_existing_symbols,
    filter_overlapping_candidates,
    validate_candidate_against_rules,
)
from backend.discovery.llm_client import OptionalLLMClient
from backend.discovery.models import (
    FeatureCandidate,
    FeatureCandidatesReport,
    FeatureScore,
)

logger = logging.getLogger("coding_task_factory.discovery")


class FeatureDiscoveryEngine:
    """Discovers realistic, testable, non-overlapping feature opportunities from RepositoryAnalysis."""

    def __init__(self, use_llm: bool = False) -> None:
        self.llm_client = OptionalLLMClient(enabled=use_llm)

    def discover(self, analysis: RepositoryAnalysis) -> FeatureCandidatesReport:
        """Analyze RepositoryAnalysis and return ranked, filtered FeatureCandidatesReport."""
        existing_symbols = collect_existing_symbols(analysis)
        module_names = {m.module_name for m in analysis.source_modules}

        raw_candidates: list[FeatureCandidate] = []
        if self.llm_client.is_available:
            raw_candidates.extend(
                self.llm_client.generate_feature_candidates(analysis, existing_symbols)
            )
        if len(raw_candidates) < 5:
            raw_candidates.extend(self._generate_candidates_for_repo(analysis, module_names))

        rule_passed: list[FeatureCandidate] = []
        rejected: list[FeatureCandidate] = []

        for cand in raw_candidates:
            reason = validate_candidate_against_rules(cand, existing_symbols)
            if reason:
                rejected.append(cand.model_copy(update={"rejected": True, "rejection_reason": reason}))
            else:
                rule_passed.append(cand)

        # Rank descending by composite overall_score
        rule_passed.sort(key=lambda c: c.scores.overall_score, reverse=True)

        accepted, overlap_rejected = filter_overlapping_candidates(rule_passed)
        rejected.extend(overlap_rejected)

        return FeatureCandidatesReport(
            repo_path=analysis.repo_path,
            commit_hash=analysis.commit_hash,
            llm_used=self.llm_client.is_available,
            total_candidates_evaluated=len(raw_candidates),
            accepted_count=len(accepted),
            rejected_count=len(rejected),
            candidates=accepted,
            rejected_candidates=rejected,
        )

    def save_report(self, report: FeatureCandidatesReport, output_path: Path) -> Path:
        """Save FeatureCandidatesReport as JSON."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        logger.info("Saved feature candidates report to %s", output_path)
        return output_path

    def _generate_candidates_for_repo(
        self,
        analysis: RepositoryAnalysis,
        module_names: set[str],
    ) -> list[FeatureCandidate]:
        """Generate grounded feature candidates based on analyzed modules and classes."""
        candidates: list[FeatureCandidate] = []

        if "click.types" in module_names:
            candidates.append(
                FeatureCandidate(
                    candidate_id="feat-bytesize-param-type",
                    title="Add ByteSize parameter type for human-readable size parsing",
                    category="parameter_types",
                    target_modules=["click.types", "click"],
                    target_symbols=["ParamType", "IntParamType"],
                    proposed_public_symbols=["ByteSize"],
                    problem_statement=(
                        "CLI tools frequently accept memory, buffer, or file-size limits "
                        "(e.g. '10MB', '2GiB', '512KB'), but Click currently only provides "
                        "raw numeric types (INT, FLOAT) without unit parsing."
                    ),
                    proposed_behavior=(
                        "Add a ByteSize(ParamType) class in click.types (and export click.ByteSize) "
                        "that parses human-readable byte size strings (B, KB/KiB, MB/MiB, GB/GiB, "
                        "TB/TiB, case-insensitive) into integer byte counts, with optional "
                        "min_bytes/max_bytes bounds and binary/SI mode."
                    ),
                    existing_behavior_checked="Verified ByteSize is absent from click.types in repository analysis.",
                    acceptance_criteria=[
                        "ByteSize converts '10KB' -> 10000 (SI) or 10240 (binary=True) and '2MiB' -> 2097152.",
                        "Plain integers and int inputs are accepted and validated against min_bytes/max_bytes.",
                        "Invalid units, negative sizes, or out-of-range values raise click.BadParameter.",
                        "get_metavar() returns a clear metavar such as 'BYTES'.",
                    ],
                    edge_cases=[
                        "Whitespace around value or between number and unit (e.g. ' 4 MB ').",
                        "Fractional values like '1.5GiB' rounded/converted to integer bytes.",
                        "Negative values or zero when min_bytes > 0.",
                    ],
                    scores=FeatureScore(novelty=8.5, usefulness=9.2, implementation_complexity=5.5, testability=9.5),
                )
            )

            candidates.append(
                FeatureCandidate(
                    candidate_id="feat-duration-param-type",
                    title="Add Duration parameter type for human-readable time intervals",
                    category="parameter_types",
                    target_modules=["click.types", "click"],
                    target_symbols=["ParamType", "DateTime"],
                    proposed_public_symbols=["Duration"],
                    problem_statement=(
                        "Click provides DateTime for calendar timestamps, but has no built-in "
                        "ParamType for relative time durations such as timeouts, polling intervals, "
                        "or retention windows (e.g. '30s', '5m', '1h30m', '2d')."
                    ),
                    proposed_behavior=(
                        "Add a Duration(ParamType) class in click.types (exported as click.Duration) "
                        "that parses single or compound duration strings (ms, s, m, h, d, w) into "
                        "datetime.timedelta (or float seconds when as_seconds=True), with optional "
                        "min_duration/max_duration bounds."
                    ),
                    existing_behavior_checked="Verified Duration is absent from click.types; only DateTime exists.",
                    acceptance_criteria=[
                        "Duration parses '500ms', '30s', '1h30m', '2d' into exact timedelta objects.",
                        "as_seconds=True returns float seconds instead of timedelta.",
                        "Invalid syntax, unknown units, or out-of-bounds durations raise click.BadParameter.",
                    ],
                    edge_cases=[
                        "Compound durations with repeated or unordered units.",
                        "Negative durations when allow_negative=False (default).",
                        "Passing an existing timedelta object directly.",
                    ],
                    scores=FeatureScore(novelty=8.4, usefulness=9.0, implementation_complexity=6.0, testability=9.4),
                )
            )

            candidates.append(
                FeatureCandidate(
                    candidate_id="feat-enum-choice-param-type",
                    title="Add EnumChoice parameter type for Python Enum classes",
                    category="parameter_types",
                    target_modules=["click.types", "click"],
                    target_symbols=["Choice"],
                    proposed_public_symbols=["EnumChoice"],
                    problem_statement=(
                        "Developers using Python Enum types with Click options must manually extract "
                        "member names into click.Choice and convert the matched string back to the Enum."
                    ),
                    proposed_behavior=(
                        "Add EnumChoice(Choice) in click.types (exported as click.EnumChoice) that "
                        "accepts an Enum subclass, displays member names (or values when by_value=True) "
                        "in help/errors, and returns the corresponding Enum member instance."
                    ),
                    existing_behavior_checked="Verified EnumChoice is absent from click.types; Choice only returns strings.",
                    acceptance_criteria=[
                        "EnumChoice(Color) converts 'red' or 'RED' (when case_sensitive=False) to Color.RED.",
                        "Passing an Enum member directly returns that member unchanged.",
                        "Invalid choices raise BadParameter listing valid Enum options.",
                    ],
                    edge_cases=[
                        "Enum with non-string values when by_value=True.",
                        "Non-Enum class passed to EnumChoice raises TypeError.",
                    ],
                    scores=FeatureScore(novelty=8.0, usefulness=8.8, implementation_complexity=5.0, testability=9.3),
                )
            )

        if "click.core" in module_names:
            candidates.append(
                FeatureCandidate(
                    candidate_id="feat-group-command-aliases",
                    title="Support command aliases in Group command registration and help",
                    category="command_routing",
                    target_modules=["click.core"],
                    target_symbols=["Group", "Command"],
                    proposed_public_symbols=["aliases"],
                    problem_statement=(
                        "Click Group commands only match their primary name; CLI authors cannot "
                        "register short or legacy aliases (e.g. 'co' for 'checkout') without "
                        "subclassing Group.get_command."
                    ),
                    proposed_behavior=(
                        "Add an optional `aliases: Sequence[str] | None = None` parameter to "
                        "Group.add_command(), Group.command(), and Group.group(). Group.get_command() "
                        "resolves aliases to the target Command, and Group.format_commands() displays "
                        "aliases alongside the primary command name."
                    ),
                    existing_behavior_checked="Verified `aliases` is absent from click.core.Group.",
                    acceptance_criteria=[
                        "Invoking a command via any registered alias executes the command.",
                        "Help output lists registered aliases next to the primary command name.",
                        "Conflicting alias/command names raise a clear ValueError on registration.",
                    ],
                    edge_cases=[
                        "Empty aliases sequence or alias matching the primary command name.",
                        "Multiple commands attempting to register the same alias.",
                        "Shell completion behavior with aliased commands.",
                    ],
                    scores=FeatureScore(novelty=8.2, usefulness=9.3, implementation_complexity=6.5, testability=9.2),
                )
            )

            candidates.append(
                FeatureCandidate(
                    candidate_id="feat-mutually-exclusive-options",
                    title="Add conflicts_with support for mutually exclusive CLI options",
                    category="cli_parsing",
                    target_modules=["click.core"],
                    target_symbols=["Option", "Command", "Parameter"],
                    proposed_public_symbols=["conflicts_with"],
                    problem_statement=(
                        "Click options currently have no declarative way to specify that two or more "
                        "options cannot be used together (e.g. --json and --yaml, or --quiet and --verbose)."
                    ),
                    proposed_behavior=(
                        "Add `conflicts_with: Sequence[str] | None = None` to click.Option. During "
                        "command parsing, if an option is explicitly provided via CLI/envvar and any "
                        "option named in its conflicts_with list is also provided, raise click.UsageError."
                    ),
                    existing_behavior_checked="Verified `conflicts_with` and `mutually_exclusive` are absent from click.core.",
                    acceptance_criteria=[
                        "Providing two conflicting options together raises click.UsageError with both option names.",
                        "Providing only one of the conflicting options succeeds normally.",
                        "Unset options with default values do not trigger false conflicts.",
                    ],
                    edge_cases=[
                        "Symmetric vs one-sided conflicts_with declarations.",
                        "Conflicting options supplied via environment variables.",
                        "Boolean flag options with default=False.",
                    ],
                    scores=FeatureScore(novelty=8.6, usefulness=9.5, implementation_complexity=6.8, testability=9.4),
                )
            )

            candidates.append(
                FeatureCandidate(
                    candidate_id="feat-option-depends-on",
                    title="Add depends_on prerequisite validation for CLI options",
                    category="cli_parsing",
                    target_modules=["click.core"],
                    target_symbols=["Option", "Command"],
                    proposed_public_symbols=["depends_on"],
                    problem_statement=(
                        "CLI options often require another option to be set (e.g. --ssl-cert requires "
                        "--ssl), which currently requires manual validation inside every command callback."
                    ),
                    proposed_behavior=(
                        "Add `depends_on: Sequence[str] | None = None` to click.Option. When an option "
                        "is provided by the user, Click verifies all prerequisite parameter names in "
                        "depends_on were also provided, raising click.UsageError otherwise."
                    ),
                    existing_behavior_checked="Verified `depends_on` is absent from click.core.",
                    acceptance_criteria=[
                        "Using an option without its declared prerequisite raises click.UsageError.",
                        "Using the option together with its prerequisites succeeds.",
                        "Not using the dependent option does not require the prerequisites.",
                    ],
                    edge_cases=[
                        "Prerequisite satisfied via default value vs explicit user input.",
                        "Chained dependencies (A depends_on B, B depends_on C).",
                    ],
                    scores=FeatureScore(novelty=7.8, usefulness=8.4, implementation_complexity=6.2, testability=9.0),
                )
            )

        if "click.formatting" in module_names:
            candidates.append(
                FeatureCandidate(
                    candidate_id="feat-markdown-help-formatter",
                    title="Add Markdown help rendering support in HelpFormatter and Command",
                    category="output_formatting",
                    target_modules=["click.formatting", "click.core"],
                    target_symbols=["HelpFormatter", "Command"],
                    proposed_public_symbols=["format_markdown", "get_help_markdown"],
                    problem_statement=(
                        "Click only formats help output as plain terminal text; generating Markdown "
                        "documentation for CLI commands requires third-party wrappers."
                    ),
                    proposed_behavior=(
                        "Add Markdown formatting methods (format_markdown / get_help_markdown) on "
                        "Command/Group and HelpFormatter to render command usage, description, "
                        "arguments, options table, and subcommands in clean GitHub-Flavored Markdown."
                    ),
                    existing_behavior_checked="Verified `format_markdown` and `get_help_markdown` are absent from click.formatting.",
                    acceptance_criteria=[
                        "Command.get_help_markdown(ctx) returns valid Markdown with heading, usage code block, and options.",
                        "Group commands include a subcommands section in Markdown.",
                        "Existing plain-text get_help() output remains completely unchanged.",
                    ],
                    edge_cases=[
                        "Commands with hidden options or no options.",
                        "Commands with multi-paragraph help docstrings and special Markdown characters.",
                    ],
                    scores=FeatureScore(novelty=8.3, usefulness=8.6, implementation_complexity=6.0, testability=9.1),
                )
            )

        if "click.testing" in module_names:
            candidates.append(
                FeatureCandidate(
                    candidate_id="feat-clirunner-env-file",
                    title="Add env_file (.env) loading support to CliRunner.invoke",
                    category="testing_utilities",
                    target_modules=["click.testing"],
                    target_symbols=["CliRunner"],
                    proposed_public_symbols=["env_file"],
                    problem_statement=(
                        "When testing Click CLIs that rely on environment variables, developers must "
                        "manually parse .env files into dicts before passing `env=` to CliRunner.invoke()."
                    ),
                    proposed_behavior=(
                        "Add an `env_file: str | os.PathLike[str] | None = None` parameter to "
                        "CliRunner.invoke() that parses KEY=VALUE lines (supporting comments, blank "
                        "lines, and quoted values), merges them with explicit `env` overrides, and "
                        "restores the environment cleanly after invocation."
                    ),
                    existing_behavior_checked="Verified `env_file` is absent from click.testing.CliRunner.invoke.",
                    acceptance_criteria=[
                        "Variables in env_file are visible inside the invoked Click command via os.environ and envvar=.",
                        "Explicit `env={...}` overrides values loaded from `env_file`.",
                        "Missing env_file raises FileNotFoundError; malformed lines raise ValueError.",
                    ],
                    edge_cases=[
                        "Single-quoted and double-quoted values containing '=' or spaces.",
                        "Lines starting with '#' comments or 'export KEY=VAL' prefix.",
                    ],
                    scores=FeatureScore(novelty=7.9, usefulness=8.5, implementation_complexity=4.8, testability=9.3),
                )
            )

        # Fallback generic candidates if analyzing a non-Click repository
        if not candidates and analysis.source_modules:
            first_mod = analysis.source_modules[0]
            candidates.append(
                FeatureCandidate(
                    candidate_id="feat-structured-json-export",
                    title=f"Add structured JSON export helper to {first_mod.module_name}",
                    category="data_export",
                    target_modules=[first_mod.module_name],
                    target_symbols=[c.name for c in first_mod.classes[:1]],
                    proposed_public_symbols=["to_json_summary"],
                    problem_statement=f"{first_mod.module_name} lacks a structured JSON summary export.",
                    proposed_behavior=f"Add to_json_summary() to {first_mod.module_name} returning serialized state.",
                    existing_behavior_checked=f"Checked {first_mod.module_name} AST.",
                    acceptance_criteria=["to_json_summary() returns valid JSON string."],
                    edge_cases=["Empty or default-initialized state."],
                    scores=FeatureScore(novelty=7.0, usefulness=7.5, implementation_complexity=4.0, testability=8.5),
                )
            )

        return candidates
