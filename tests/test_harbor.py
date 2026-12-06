"""Unit tests for backend.harbor.packager."""

from pathlib import Path
import tomllib

import pytest

from backend.discovery.models import FeatureCandidate, FeatureScore
from backend.harbor.packager import HarborPackager, HarborPackagingError
from backend.variation.models import SelectedTask


def _sample_task() -> SelectedTask:
    return SelectedTask(
        task_id="task-001",
        selection_rank=1,
        candidate=FeatureCandidate(
            candidate_id="feat-mutually-exclusive-options",
            title="Mutually exclusive options",
            category="cli_parsing",
            problem_statement="P",
            proposed_behavior="B",
            existing_behavior_checked="C",
            acceptance_criteria=["A"],
            scores=FeatureScore(novelty=8, usefulness=9, implementation_complexity=6, testability=9),
        ),
    )


def test_harbor_packager_creates_valid_package(tmp_path: Path) -> None:
    """HarborPackager writes valid task.toml, Dockerfile, test.sh, and verifies completeness."""
    task_dir = tmp_path / "task-001"
    (task_dir / "solution").mkdir(parents=True)
    (task_dir / "tests").mkdir(parents=True)
    (task_dir / "instruction.md").write_text("# task-001", encoding="utf-8")
    (task_dir / "solution" / "solve.sh").write_text("#!/bin/bash\n", encoding="utf-8")
    (task_dir / "solution" / "changes.patch").write_text("diff --git", encoding="utf-8")
    (task_dir / "tests" / "test_feature.py").write_text("def test_x(): pass\n", encoding="utf-8")
    (task_dir / "tests" / "fail_to_pass.json").write_text("[]", encoding="utf-8")
    (task_dir / "tests" / "pass_to_pass.json").write_text("[]", encoding="utf-8")

    pkg = HarborPackager().package_task(_sample_task(), task_dir, commit_hash="a" * 40)
    assert pkg.is_complete is True
    parsed_toml = tomllib.loads(pkg.task_toml_path.read_text(encoding="utf-8"))
    assert parsed_toml["version"] == "1.0"
    assert parsed_toml["metadata"]["category"] == "cli_parsing"
    assert parsed_toml["metadata"]["base_commit"] == "a" * 40
    assert parsed_toml["metadata"]["license"] == "BSD-3-Clause"
    assert "git checkout --detach " + "a" * 40 in pkg.dockerfile_path.read_text(encoding="utf-8")
    assert b"\r\n" not in pkg.test_sh_path.read_bytes()


def test_harbor_packager_raises_if_missing_files(tmp_path: Path) -> None:
    """HarborPackager raises HarborPackagingError when required files are absent."""
    with pytest.raises(HarborPackagingError, match="missing required Harbor files"):
        HarborPackager().package_task(_sample_task(), tmp_path / "empty_task", commit_hash="a" * 40)
