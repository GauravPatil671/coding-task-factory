"""CLI entry point for the Coding Task Factory."""

from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.panel import Panel
import typer

from backend.analyzer import RepositoryAnalysis, RepositoryAnalyzer
from backend.core.config import load_settings
from backend.core.exceptions import FactoryError
from backend.core.logging_config import setup_logging
from backend.discovery import FeatureDiscoveryEngine
from backend.evaluator import ValidationEngine
from backend.generator import TaskInstructionGenerator
from backend.harbor import HarborPackager
from backend.reporting import ReportingEngine
from backend.repository import RepositoryManager
from backend.solution import ReferenceSolutionGenerator
from backend.testing import TestGenerator
from backend.variation import TaskVariationEngine

app = typer.Typer(
    name="coding-task-factory",
    help="Automated Coding Task Factory for generating Harbor-compatible feature tasks.",
    no_args_is_help=True,
)
console = Console()


@app.command("verify-base")
def verify_base(
    repo: Path = typer.Option(..., "--repo", help="Path to local target Git repository (e.g. pallets/click)."),
    ref: Optional[str] = typer.Option(None, "--ref", help="Git tag, branch, or commit hash to verify."),
    no_venv: bool = typer.Option(False, "--no-venv", help="Skip creating an isolated virtual environment."),
) -> None:
    """Validate target Git repo, isolate the base commit, install deps, and verify baseline tests."""
    settings = load_settings()
    log_dir = settings.resolve_path(settings.repository.baseline_log_dir)
    setup_logging(log_file=log_dir / "factory.log")

    target_ref = ref or settings.repository.default_ref
    workspace_dir = settings.resolve_path(settings.repository.workspace_root) / "baseline"

    manager = RepositoryManager(command_timeout=settings.repository.command_timeout_seconds)

    try:
        status = manager.validate_repository(repo)
        console.print(
            Panel.fit(
                f"[bold]Repository:[/bold] {status.repo_path}\n"
                f"[bold]HEAD Commit:[/bold] {status.head_commit}\n"
                f"[bold]Branch:[/bold] {status.current_branch or 'DETACHED'}\n"
                f"[bold]Clean:[/bold] {status.is_clean}\n"
                f"[bold]Target Ref:[/bold] {target_ref}",
                title="Repository Inspection",
            )
        )

        report = manager.verify_baseline(
            source_repo=repo,
            ref=target_ref,
            workspace_dir=workspace_dir,
            log_dir=log_dir,
            use_venv=not no_venv,
        )

        report_json_path = log_dir / f"baseline_{report.commit_hash[:12]}.json"
        report_json_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")

        console.print(
            Panel.fit(
                f"[bold green]BASELINE VERIFICATION PASSED[/bold green]\n"
                f"[bold]Commit:[/bold] {report.commit_hash}\n"
                f"[bold]Duration:[/bold] {report.duration_seconds}s\n"
                f"[bold]Log File:[/bold] {report.log_path}\n"
                f"[bold]Report JSON:[/bold] {report_json_path}",
                title="Milestone 1 Verification",
            )
        )
    except FactoryError as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc


@app.command()
def analyze(
    repo: Path = typer.Option(..., "--repo", help="Path to local target Git repository."),
    ref: Optional[str] = typer.Option(None, "--ref", help="Git tag, branch, or commit hash to analyze."),
    out: Optional[Path] = typer.Option(None, "--out", help="Output path for repository_analysis.json."),
) -> None:
    """Analyze repository architecture, AST symbols, dependencies, and tests (Milestone 2)."""
    settings = load_settings()
    log_dir = settings.resolve_path(settings.repository.baseline_log_dir)
    setup_logging(log_file=log_dir / "factory.log")

    target_ref = ref or settings.repository.default_ref
    report_dir = settings.resolve_path(settings.repository.report_dir)
    output_path = out.resolve() if out else (report_dir / "repository_analysis.json")
    workspace_dir = settings.resolve_path(settings.repository.workspace_root) / "analysis"

    manager = RepositoryManager(command_timeout=settings.repository.command_timeout_seconds)
    analyzer = RepositoryAnalyzer()

    try:
        ws = manager.create_isolated_workspace(
            source_repo=repo,
            ref=target_ref,
            workspace_dir=workspace_dir,
            overwrite=True,
        )
        analysis = analyzer.analyze(ws.workspace_path, commit_hash=ws.commit_hash)
        saved_path = analyzer.save_analysis(analysis, output_path)

        stats = analysis.summary_stats
        console.print(
            Panel.fit(
                f"[bold green]REPOSITORY ANALYSIS COMPLETE[/bold green]\n"
                f"[bold]Commit:[/bold] {analysis.commit_hash}\n"
                f"[bold]Source Modules:[/bold] {stats.get('source_modules', 0)}\n"
                f"[bold]Classes / Methods:[/bold] {stats.get('classes', 0)} / {stats.get('methods', 0)}\n"
                f"[bold]Top-Level Functions:[/bold] {stats.get('top_level_functions', 0)}\n"
                f"[bold]Test Files / Tests:[/bold] {stats.get('test_files', 0)} / {stats.get('test_functions', 0)}\n"
                f"[bold]Output JSON:[/bold] {saved_path}",
                title="Milestone 2 Analysis",
            )
        )
    except FactoryError as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc


@app.command()
def discover(
    repo: Path = typer.Option(..., "--repo", help="Path to local target Git repository."),
    ref: Optional[str] = typer.Option(None, "--ref", help="Git tag, branch, or commit hash."),
    analysis_file: Optional[Path] = typer.Option(
        None, "--analysis", help="Optional path to an existing repository_analysis.json."
    ),
    out: Optional[Path] = typer.Option(None, "--out", help="Output path for feature_candidates.json."),
    use_llm: bool = typer.Option(False, "--use-llm", help="Enable optional LLM enrichment if API key is set."),
) -> None:
    """Discover, filter, and rank candidate feature-development opportunities (Milestone 3)."""
    settings = load_settings()
    log_dir = settings.resolve_path(settings.repository.baseline_log_dir)
    setup_logging(log_file=log_dir / "factory.log")

    target_ref = ref or settings.repository.default_ref
    report_dir = settings.resolve_path(settings.repository.report_dir)
    output_path = out.resolve() if out else (report_dir / "feature_candidates.json")

    try:
        if analysis_file and analysis_file.exists():
            analysis = RepositoryAnalysis.model_validate_json(analysis_file.read_text(encoding="utf-8"))
        else:
            default_analysis_path = report_dir / "repository_analysis.json"
            if default_analysis_path.exists():
                analysis = RepositoryAnalysis.model_validate_json(
                    default_analysis_path.read_text(encoding="utf-8")
                )
            else:
                manager = RepositoryManager(command_timeout=settings.repository.command_timeout_seconds)
                ws = manager.create_isolated_workspace(
                    source_repo=repo,
                    ref=target_ref,
                    workspace_dir=settings.resolve_path(settings.repository.workspace_root) / "analysis",
                    overwrite=True,
                )
                analysis = RepositoryAnalyzer().analyze(ws.workspace_path, commit_hash=ws.commit_hash)

        engine = FeatureDiscoveryEngine(use_llm=use_llm)
        report = engine.discover(analysis)
        saved_path = engine.save_report(report, output_path)

        top_titles = "\n".join(
            f"  {idx}. [{c.scores.overall_score:.2f}] {c.title}"
            for idx, c in enumerate(report.candidates[:5], start=1)
        )
        console.print(
            Panel.fit(
                f"[bold green]FEATURE DISCOVERY COMPLETE[/bold green]\n"
                f"[bold]Evaluated:[/bold] {report.total_candidates_evaluated} | "
                f"[bold]Accepted:[/bold] {report.accepted_count} | "
                f"[bold]Rejected:[/bold] {report.rejected_count}\n"
                f"[bold]Top Candidates:[/bold]\n{top_titles}\n"
                f"[bold]Output JSON:[/bold] {saved_path}",
                title="Milestone 3 Discovery",
            )
        )
    except FactoryError as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc


@app.command()
def generate(
    repo: Path = typer.Option(..., "--repo", help="Path to local target Git repository."),
    ref: Optional[str] = typer.Option(None, "--ref", help="Git tag, branch, or commit hash."),
    count: int = typer.Option(5, "--count", help="Number of distinct tasks to generate."),
    tasks_out: Optional[Path] = typer.Option(None, "--out", help="Directory to write Harbor task packages."),
    verify_tests: bool = typer.Option(True, "--verify/--no-verify", help="Verify baseline & solution tests locally."),
    use_llm: bool = typer.Option(False, "--use-llm", help="Enable LLM-assisted feature discovery if API key is set."),
) -> None:
    """Generate distinct Harbor 0.25.x task packages (Milestones 4-8)."""
    settings = load_settings()
    log_dir = settings.resolve_path(settings.repository.baseline_log_dir)
    setup_logging(log_file=log_dir / "factory.log")

    target_ref = ref or settings.repository.default_ref
    report_dir = settings.resolve_path(settings.repository.report_dir)
    workspace_root = settings.resolve_path(settings.repository.workspace_root)
    tasks_root = tasks_out.resolve() if tasks_out else settings.resolve_path(Path("output/tasks"))

    manager = RepositoryManager(command_timeout=settings.repository.command_timeout_seconds)

    try:
        # 1. Ensure baseline workspace + analysis + discovery exist
        baseline_ws = workspace_root / "baseline"
        if not (baseline_ws / ".venv").exists():
            manager.verify_baseline(
                source_repo=repo,
                ref=target_ref,
                workspace_dir=baseline_ws,
                log_dir=log_dir,
                use_venv=True,
            )

        commit_hash = manager.resolve_commit_hash(repo, target_ref)
        analysis = RepositoryAnalyzer().analyze(baseline_ws, commit_hash=commit_hash)
        RepositoryAnalyzer().save_analysis(analysis, report_dir / "repository_analysis.json")

        discovery_engine = FeatureDiscoveryEngine(use_llm=use_llm)
        candidates_report = discovery_engine.discover(analysis)
        discovery_engine.save_report(candidates_report, report_dir / "feature_candidates.json")

        # 2. Task Variation (Milestone 4)
        variation_engine = TaskVariationEngine()
        diversity_report = variation_engine.select_tasks(candidates_report, count=count)
        variation_engine.save_report(diversity_report, report_dir / "task_diversity_report.json")

        # 3. Instruction, Solution, Test, and Harbor Packaging (Milestones 5-8)
        inst_gen = TaskInstructionGenerator()
        sol_gen = ReferenceSolutionGenerator(command_timeout=settings.repository.command_timeout_seconds)
        test_gen = TestGenerator(command_timeout=settings.repository.command_timeout_seconds)
        packager = HarborPackager()

        packages = []
        for selected_task in diversity_report.selected_tasks:
            task_dir = tasks_root / selected_task.task_id
            inst_gen.generate_for_task(selected_task, analysis, task_dir / "instruction.md")
            sol_art = sol_gen.generate_for_task(
                selected_task=selected_task,
                source_repo=repo,
                commit_hash=commit_hash,
                workspace_root=workspace_root,
                task_dir=task_dir,
                run_existing_tests=verify_tests,
            )
            test_gen.generate_for_task(
                selected_task=selected_task,
                analysis=analysis,
                task_dir=task_dir,
                baseline_workspace=baseline_ws,
                solution_workspace=sol_art.workspace_path,
                verify_locally=verify_tests,
            )
            pkg = packager.package_task(
                selected_task=selected_task,
                task_dir=task_dir,
                commit_hash=commit_hash,
            )
            packages.append(pkg)

        console.print(
            Panel.fit(
                f"[bold green]GENERATED {len(packages)} HARBOR 0.25.x TASK PACKAGES[/bold green]\n"
                f"[bold]Commit:[/bold] {commit_hash}\n"
                f"[bold]Tasks Dir:[/bold] {tasks_root}",
                title="Milestone 8 Generation Complete",
            )
        )
    except FactoryError as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc


@app.command()
def validate(
    tasks: Path = typer.Option(..., "--tasks", help="Directory containing generated task packages."),
    mutations: bool = typer.Option(True, "--mutations/--no-mutations", help="Run mutation testing check."),
) -> None:
    """Run Harbor NOP/ORACLE validation and mutation checks (Milestone 9)."""
    settings = load_settings()
    log_dir = settings.resolve_path(settings.repository.baseline_log_dir)
    setup_logging(log_file=log_dir / "factory.log")

    report_dir = settings.resolve_path(settings.repository.report_dir)
    workspace_root = settings.resolve_path(settings.repository.workspace_root)
    eval_out_dir = settings.resolve_path(Path("output/harbor_runs"))

    engine = ValidationEngine(command_timeout=settings.repository.command_timeout_seconds)
    report = engine.validate_all(
        tasks_dir=tasks,
        eval_out_dir=eval_out_dir,
        log_dir=log_dir / "execution_logs",
        workspace_root=workspace_root,
        run_mutations=mutations,
    )
    saved_path = engine.save_report(report, report_dir / "validation_report.json")

    lines = []
    for res in report.results:
        mut_str = (
            f"killed={res.mutation_result.mutant_killed}"
            if res.mutation_result
            else "n/a"
        )
        lines.append(
            f"  {res.task_id}: nop={res.nop_result.status}(r={res.nop_result.reward}) | "
            f"oracle={res.oracle_result.status}(r={res.oracle_result.reward}) | mutation={mut_str}"
        )

    console.print(
        Panel.fit(
            f"[bold]Harbor Available:[/bold] {report.harbor_available} | "
            f"[bold]Docker Available:[/bold] {report.docker_available}\n"
            f"[bold]Passed:[/bold] {report.passed_tasks}/{report.total_tasks} | "
            f"[bold]Failed:[/bold] {report.failed_tasks} | "
            f"[bold]Execution/Env Errors:[/bold] {report.execution_errors}\n"
            + "\n".join(lines)
            + f"\n[bold]Report JSON:[/bold] {saved_path}",
            title="Milestone 9 Validation",
        )
    )
    if report.passed_tasks != report.total_tasks:
        raise typer.Exit(code=1)


@app.command("run-all")
def run_all(
    repo: Path = typer.Option(..., "--repo", help="Path to local target Git repository."),
    ref: Optional[str] = typer.Option(None, "--ref", help="Git tag, branch, or commit hash."),
    count: int = typer.Option(5, "--count", help="Number of distinct tasks to generate."),
    tasks_out: Optional[Path] = typer.Option(None, "--out", help="Directory to write Harbor task packages."),
    verify_tests: bool = typer.Option(True, "--verify/--no-verify", help="Verify baseline & solution tests locally."),
    mutations: bool = typer.Option(True, "--mutations/--no-mutations", help="Run mutation testing check."),
    use_llm: bool = typer.Option(False, "--use-llm", help="Enable LLM-assisted feature discovery if API key is set."),
) -> None:
    """Execute the complete end-to-end Coding Task Factory pipeline (Milestones 1-10)."""
    settings = load_settings()
    log_dir = settings.resolve_path(settings.repository.baseline_log_dir)
    setup_logging(log_file=log_dir / "factory.log")

    target_ref = ref or settings.repository.default_ref
    report_dir = settings.resolve_path(settings.repository.report_dir)
    workspace_root = settings.resolve_path(settings.repository.workspace_root)
    tasks_root = tasks_out.resolve() if tasks_out else settings.resolve_path(Path("output/tasks"))

    manager = RepositoryManager(command_timeout=settings.repository.command_timeout_seconds)

    try:
        # 1. Baseline verification
        baseline_ws = workspace_root / "baseline"
        if not (baseline_ws / ".venv").exists():
            manager.verify_baseline(
                source_repo=repo,
                ref=target_ref,
                workspace_dir=baseline_ws,
                log_dir=log_dir,
                use_venv=True,
            )
        commit_hash = manager.resolve_commit_hash(repo, target_ref)

        # 2. Repository analysis
        analyzer = RepositoryAnalyzer()
        analysis = analyzer.analyze(baseline_ws, commit_hash=commit_hash)
        analyzer.save_analysis(analysis, report_dir / "repository_analysis.json")

        # 3. Feature discovery
        discovery_engine = FeatureDiscoveryEngine(use_llm=use_llm)
        candidates_report = discovery_engine.discover(analysis)
        discovery_engine.save_report(candidates_report, report_dir / "feature_candidates.json")

        # 4. Task variation & diversity selection
        variation_engine = TaskVariationEngine()
        diversity_report = variation_engine.select_tasks(candidates_report, count=count)
        variation_engine.save_report(diversity_report, report_dir / "task_diversity_report.json")

        # 5-8. Instruction, Solution, Test, and Harbor Packaging
        inst_gen = TaskInstructionGenerator()
        sol_gen = ReferenceSolutionGenerator(command_timeout=settings.repository.command_timeout_seconds)
        test_gen = TestGenerator(command_timeout=settings.repository.command_timeout_seconds)
        packager = HarborPackager()

        for selected_task in diversity_report.selected_tasks:
            task_dir = tasks_root / selected_task.task_id
            inst_gen.generate_for_task(selected_task, analysis, task_dir / "instruction.md")
            sol_art = sol_gen.generate_for_task(
                selected_task=selected_task,
                source_repo=repo,
                commit_hash=commit_hash,
                workspace_root=workspace_root,
                task_dir=task_dir,
                run_existing_tests=verify_tests,
            )
            test_gen.generate_for_task(
                selected_task=selected_task,
                analysis=analysis,
                task_dir=task_dir,
                baseline_workspace=baseline_ws,
                solution_workspace=sol_art.workspace_path,
                verify_locally=verify_tests,
            )
            packager.package_task(selected_task=selected_task, task_dir=task_dir, commit_hash=commit_hash)

        # 9. Validation
        val_engine = ValidationEngine(command_timeout=settings.repository.command_timeout_seconds)
        validation_report = val_engine.validate_all(
            tasks_dir=tasks_root,
            eval_out_dir=settings.resolve_path(Path("output/harbor_runs")),
            log_dir=log_dir / "execution_logs",
            workspace_root=workspace_root,
            run_mutations=mutations,
        )
        val_engine.save_report(validation_report, report_dir / "validation_report.json")

        # 10. Final summary report
        summary_path = ReportingEngine().generate_summary(
            analysis=analysis,
            candidates=candidates_report,
            diversity=diversity_report,
            validation=validation_report,
            tasks_dir=tasks_root,
            output_path=report_dir / "final_summary.md",
        )

        console.print(
            Panel.fit(
                f"[bold green]RUN-ALL PIPELINE COMPLETE[/bold green]\n"
                f"[bold]Commit:[/bold] {commit_hash}\n"
                f"[bold]Tasks Generated:[/bold] {diversity_report.selected_count}\n"
                f"[bold]Harbor Passed:[/bold] {validation_report.passed_tasks}/{validation_report.total_tasks}\n"
                f"[bold]Summary:[/bold] {summary_path}",
                title="Coding Task Factory",
            )
        )
    except FactoryError as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc


if __name__ == "__main__":
    app()
