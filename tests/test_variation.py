"""Unit tests for backend.variation (TaskVariationEngine and semantic similarity)."""

from pathlib import Path

import pytest

from backend.discovery.models import FeatureCandidate, FeatureCandidatesReport, FeatureScore
from backend.variation import TaskDiversityReport, TaskVariationEngine
from backend.variation.engine import InsufficientDistinctTasksError


def _cand(
    cid: str,
    title: str,
    category: str,
    problem: str,
    behavior: str,
    symbols: list[str],
    score: float = 8.5,
) -> FeatureCandidate:
    return FeatureCandidate(
        candidate_id=cid,
        title=title,
        category=category,
        target_modules=["click.core"],
        proposed_public_symbols=symbols,
        problem_statement=problem,
        proposed_behavior=behavior,
        existing_behavior_checked="Checked.",
        acceptance_criteria=[behavior],
        scores=FeatureScore(
            novelty=score,
            usefulness=score,
            implementation_complexity=5.0,
            testability=score,
        ),
    )


def test_variation_rejects_reworded_duplicate_with_different_title() -> None:
    """Two candidates with different titles but same behavior/symbols must be flagged as overlapping."""
    c1 = _cand(
        "c1",
        "Add ByteSize type",
        "parameter_types",
        "Users need to pass memory limits like 10MB or 2GiB.",
        "Parse human readable byte size strings into integer bytes.",
        ["ByteSize"],
        score=9.0,
    )
    c1_reworded = _cand(
        "c1-dup",
        "Completely Different Title About Storage Units",
        "storage_units",
        "Users need to pass memory limits like 10MB or 2GiB.",
        "Parse human readable byte size strings into integer bytes.",
        ["ByteSize"],
        score=8.9,
    )
    c2 = _cand(
        "c2",
        "Group aliases",
        "command_routing",
        "Commands cannot be invoked by short names.",
        "Allow Group.add_command to register command aliases.",
        ["aliases"],
        score=8.5,
    )

    report = FeatureCandidatesReport(
        repo_path=Path("/tmp/click"),
        commit_hash="a" * 40,
        total_candidates_evaluated=3,
        accepted_count=3,
        rejected_count=0,
        candidates=[c1, c1_reworded, c2],
    )

    engine = TaskVariationEngine()
    diversity = engine.select_tasks(report, count=2)
    assert [t.candidate.candidate_id for t in diversity.selected_tasks] == ["c1", "c2"]
    assert len(diversity.rejected_for_overlap) == 1
    assert diversity.rejected_for_overlap[0].candidate_id == "c1-dup"
    assert diversity.diversity_passed is True


def test_variation_raises_when_not_enough_distinct_tasks() -> None:
    """InsufficientDistinctTasksError is raised if fewer than `count` distinct tasks exist."""
    c1 = _cand("c1", "A", "cat1", "Alpha behavior", "Do alpha", ["sym_a"])
    report = FeatureCandidatesReport(
        repo_path=Path("/tmp/click"),
        commit_hash="a" * 40,
        total_candidates_evaluated=1,
        accepted_count=1,
        rejected_count=0,
        candidates=[c1],
    )
    with pytest.raises(InsufficientDistinctTasksError):
        TaskVariationEngine().select_tasks(report, count=5)


def test_variation_selects_five_diverse_categories(tmp_path: Path) -> None:
    """Engine prioritizes 5 distinct categories and saves valid task_diversity_report.json."""
    candidates = [
        _cand("c1", "T1", "cat_a", "Parse byte sizes like 10MB.", "Convert byte strings to int.", ["ByteSize"], 9.1),
        _cand("c2", "T2", "cat_a", "Parse time durations like 5m.", "Convert duration strings to timedelta.", ["Duration"], 9.0),
        _cand("c3", "T3", "cat_b", "Register command aliases on Group.", "Resolve command aliases in Group.", ["aliases"], 8.8),
        _cand("c4", "T4", "cat_c", "Mutually exclusive options.", "Raise UsageError on conflicting flags.", ["conflicts_with"], 8.7),
        _cand("c5", "T5", "cat_d", "Render Markdown help.", "Format command help as Markdown.", ["format_markdown"], 8.6),
        _cand("c6", "T6", "cat_e", "Load dotenv files in CliRunner.", "Parse .env file in CliRunner.invoke.", ["env_file"], 8.5),
    ]
    report = FeatureCandidatesReport(
        repo_path=Path("/tmp/click"),
        commit_hash="a" * 40,
        total_candidates_evaluated=6,
        accepted_count=6,
        rejected_count=0,
        candidates=candidates,
    )

    engine = TaskVariationEngine()
    diversity = engine.select_tasks(report, count=5)
    assert diversity.selected_count == 5
    assert len(diversity.unique_categories) == 5
    assert diversity.diversity_passed is True
    assert len(diversity.pairwise_comparisons) == 10

    out = tmp_path / "task_diversity_report.json"
    engine.save_report(diversity, out)
    loaded = TaskDiversityReport.model_validate_json(out.read_text(encoding="utf-8"))
    assert loaded.selected_count == 5
