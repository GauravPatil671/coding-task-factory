"""Unit tests for backend.reporting.summary.ReportingEngine."""

from pathlib import Path

from backend.analyzer.models import RepositoryAnalysis
from backend.discovery.models import FeatureCandidate, FeatureCandidatesReport, FeatureScore
from backend.evaluator.models import HarborPassResult, MutationResult, TaskValidationResult, ValidationReport
from backend.reporting import ReportingEngine
from backend.variation.models import SelectedTask, TaskDiversityReport


def test_reporting_engine_generates_final_summary(tmp_path: Path) -> None:
    """ReportingEngine renders final_summary.md with repository, diversity, and task status."""
    sha = "c" * 40
    analysis = RepositoryAnalysis(
        repo_path=tmp_path / "click",
        commit_hash=sha,
        total_files_scanned=20,
        summary_stats={"source_modules": 17, "classes": 81, "methods": 387, "top_level_functions": 152, "test_files": 59, "test_functions": 560},
    )
    cand = FeatureCandidate(
        candidate_id="feat-1",
        title="Feature One",
        category="cli_parsing",
        problem_statement="P",
        proposed_behavior="B",
        existing_behavior_checked="C",
        acceptance_criteria=["A"],
        scores=FeatureScore(novelty=8, usefulness=9, implementation_complexity=5, testability=9),
    )
    candidates = FeatureCandidatesReport(
        repo_path=tmp_path / "click",
        commit_hash=sha,
        total_candidates_evaluated=1,
        accepted_count=1,
        rejected_count=0,
        candidates=[cand],
    )
    diversity = TaskDiversityReport(
        repo_path=tmp_path / "click",
        commit_hash=sha,
        requested_count=1,
        selected_count=1,
        unique_categories=["cli_parsing"],
        unique_target_modules=["click.core"],
        max_pairwise_similarity=0.0,
        mean_pairwise_similarity=0.0,
        diversity_passed=True,
        selected_tasks=[SelectedTask(task_id="task-001", selection_rank=1, candidate=cand)],
    )
    validation = ValidationReport(
        harbor_available=True,
        docker_available=True,
        tasks_dir=tmp_path / "tasks",
        total_tasks=1,
        passed_tasks=1,
        failed_tasks=0,
        execution_errors=0,
        results=[
            TaskValidationResult(
                task_id="task-001",
                nop_result=HarborPassResult(agent="nop", status="passed", reward=0.0, output_dir=tmp_path),
                oracle_result=HarborPassResult(agent="oracle", status="passed", reward=1.0, output_dir=tmp_path),
                mutation_result=MutationResult(task_id="task-001", mutant_description="m", mutant_killed=True, exit_code=1),
                overall_passed=True,
            )
        ],
    )

    out_md = tmp_path / "final_summary.md"
    ReportingEngine().generate_summary(
        analysis=analysis,
        candidates=candidates,
        diversity=diversity,
        validation=validation,
        tasks_dir=tmp_path / "tasks",
        output_path=out_md,
    )
    text = out_md.read_text(encoding="utf-8")
    assert "# Coding Task Factory – Final Run Summary" in text
    assert sha in text
    assert "task-001" in text
    assert "Feature One" in text
