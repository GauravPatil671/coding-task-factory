"""Unit tests for backend.testing (TestGenerator)."""

import json
from pathlib import Path

import pytest

from backend.analyzer.models import ModuleRelationship, RepositoryAnalysis
from backend.discovery.models import FeatureCandidate, FeatureScore
from backend.testing.generator import TestGenerationError, TestGenerator
from backend.variation.models import SelectedTask


def test_test_generator_writes_files_and_selects_regression_tests(tmp_path: Path) -> None:
    """TestGenerator writes test_feature.py, fail_to_pass.json, and pass_to_pass.json."""
    analysis = RepositoryAnalysis(
        repo_path=Path("/tmp/click"),
        commit_hash="a" * 40,
        total_files_scanned=5,
        module_relationships=[
            ModuleRelationship(
                module_name="click.types",
                covering_test_files=["tests/test_types.py", "tests/conftest.py"],
            )
        ],
    )
    task = SelectedTask(
        task_id="task-003",
        selection_rank=3,
        candidate=FeatureCandidate(
            candidate_id="feat-bytesize-param-type",
            title="ByteSize",
            category="parameter_types",
            target_modules=["click.types"],
            problem_statement="P",
            proposed_behavior="B",
            existing_behavior_checked="C",
            acceptance_criteria=["A"],
            scores=FeatureScore(novelty=8, usefulness=8, implementation_complexity=5, testability=9),
        ),
    )

    gen = TestGenerator()
    art = gen.generate_for_task(
        selected_task=task,
        analysis=analysis,
        task_dir=tmp_path / "task-003",
        verify_locally=False,
    )
    assert art.feature_test_path.exists()
    assert json.loads(art.fail_to_pass_path.read_text(encoding="utf-8")) == [
        "tests/test_feature.py::test_bytesize_si_and_iec_units",
        "tests/test_feature.py::test_bytesize_cli_integration_and_metavar",
        "tests/test_feature.py::test_bytesize_bounds_and_invalid_inputs",
    ]
    assert json.loads(art.pass_to_pass_path.read_text(encoding="utf-8")) == ["tests/test_types.py"]


def test_test_generator_raises_for_unknown_candidate(tmp_path: Path) -> None:
    """Unknown candidate_id raises TestGenerationError."""
    analysis = RepositoryAnalysis(repo_path=Path("/tmp/click"), commit_hash="a" * 40, total_files_scanned=1)
    task = SelectedTask(
        task_id="task-999",
        selection_rank=1,
        candidate=FeatureCandidate(
            candidate_id="feat-unknown",
            title="U",
            category="other",
            problem_statement="P",
            proposed_behavior="B",
            existing_behavior_checked="C",
            acceptance_criteria=["A"],
            scores=FeatureScore(novelty=5, usefulness=5, implementation_complexity=5, testability=5),
        ),
    )
    with pytest.raises(TestGenerationError):
        TestGenerator().generate_for_task(task, analysis, tmp_path / "t", verify_locally=False)
