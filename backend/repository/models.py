"""Pydantic data models for repository inspection and baseline verification."""

from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field, field_validator


class RepoStatus(BaseModel):
    """Snapshot of a local Git repository's state."""

    repo_path: Path
    is_valid_git_repo: bool
    is_clean: bool
    head_commit: str = Field(min_length=40, max_length=40)
    current_branch: str | None = None
    dirty_files: list[str] = Field(default_factory=list)

    @field_validator("head_commit")
    @classmethod
    def validate_sha1(cls, value: str) -> str:
        """Ensure commit hash is a valid 40-character hexadecimal string."""
        if len(value) != 40 or not all(c in "0123456789abcdefABCDEF" for c in value):
            raise ValueError(f"Expected 40-character hex SHA-1 hash, got: {value!r}")
        return value.lower()


class IsolatedWorkspace(BaseModel):
    """Represents a clean, isolated working copy checked out at a fixed commit."""

    source_repo: Path
    workspace_path: Path
    commit_hash: str = Field(min_length=40, max_length=40)
    ref_name: str
    venv_python: Path | None = None


class BaselineReport(BaseModel):
    """Structured result of running the baseline test suite on the base commit."""

    source_repo: Path
    workspace_path: Path
    commit_hash: str = Field(min_length=40, max_length=40)
    ref_name: str
    passed: bool
    exit_code: int
    duration_seconds: float
    log_path: Path
    verified_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
