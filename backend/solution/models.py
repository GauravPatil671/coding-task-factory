"""Pydantic models for reference solution generation and verification."""

from pathlib import Path

from pydantic import BaseModel, Field


class SolutionArtifact(BaseModel):
    """Metadata and verification status for a task's generated reference solution."""

    task_id: str
    candidate_id: str
    commit_hash: str = Field(min_length=40, max_length=40)
    workspace_path: Path
    patch_path: Path
    solve_script_path: Path
    modified_files: list[str] = Field(default_factory=list)
    patch_applies_cleanly: bool
    existing_tests_passed: bool
    existing_tests_exit_code: int
    duration_seconds: float
