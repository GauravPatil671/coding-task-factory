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
from backend.repository import RepositoryManager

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
    count: int = typer.Option(5, "--count", help="Number of distinct tasks to generate."),
) -> None:
    """Generate distinct Harbor-compatible tasks (Milestones 4-8)."""
    console.print("[yellow]generate[/yellow] will be implemented in Milestones 4-8.")
    raise typer.Exit(code=0)


@app.command()
def validate(
    tasks: Path = typer.Option(..., "--tasks", help="Directory containing generated task packages."),
) -> None:
    """Run NOP and ORACLE validation via Harbor and Docker (Milestone 9)."""
    console.print("[yellow]validate[/yellow] will be implemented in Milestone 9.")
    raise typer.Exit(code=0)


@app.command("run-all")
def run_all(
    repo: Path = typer.Option(..., "--repo", help="Path to local target Git repository."),
    count: int = typer.Option(5, "--count", help="Number of distinct tasks to generate."),
) -> None:
    """Execute the full end-to-end Coding Task Factory pipeline (Milestones 2-10)."""
    console.print("[yellow]run-all[/yellow] will be implemented as milestones are completed.")
    raise typer.Exit(code=0)


if __name__ == "__main__":
    app()
