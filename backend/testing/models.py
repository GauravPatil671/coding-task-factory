"""Pydantic models for test generation and fail-to-pass / pass-to-pass verification."""

from pathlib import Path

from pydantic import BaseModel


class TestGenerationArtifact(BaseModel):
    """Metadata and local verification status for a task's generated test suite."""

    task_id: str
    candidate_id: str
    feature_test_path: Path
    fail_to_pass_path: Path
    pass_to_pass_path: Path
    fail_to_pass_tests: list[str]
    pass_to_pass_tests: list[str]
    base_fails_feature_tests: bool
    base_passes_regression_tests: bool
    solution_passes_all_tests: bool
