"""Unit tests for backend.solution (ReferenceSolutionGenerator)."""

from pathlib import Path

import pytest

from backend.discovery.models import FeatureCandidate, FeatureScore
from backend.solution.generator import ReferenceSolutionError, ReferenceSolutionGenerator
from backend.variation.models import SelectedTask


def test_solution_generator_raises_for_unknown_candidate(tmp_path: Path) -> None:
    """ReferenceSolutionGenerator raises ReferenceSolutionError for unregistered candidates."""
    task = SelectedTask(
        task_id="task-999",
        selection_rank=1,
        candidate=FeatureCandidate(
            candidate_id="feat-unknown",
            title="Unknown",
            category="other",
            problem_statement="P",
            proposed_behavior="B",
            existing_behavior_checked="C",
            acceptance_criteria=["A"],
            scores=FeatureScore(novelty=5, usefulness=5, implementation_complexity=5, testability=5),
        ),
    )
    gen = ReferenceSolutionGenerator()
    with pytest.raises(ReferenceSolutionError, match="No reference implementation"):
        gen.generate_for_task(
            selected_task=task,
            source_repo=tmp_path,
            commit_hash="a" * 40,
            workspace_root=tmp_path / "ws",
            task_dir=tmp_path / "tasks" / "task-999",
        )
