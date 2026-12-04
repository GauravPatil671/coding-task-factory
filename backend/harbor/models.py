"""Pydantic models for Harbor 0.25.x task packages."""

from pathlib import Path

from pydantic import BaseModel, Field


class HarborTaskPackage(BaseModel):
    """Represents a complete, validated Harbor 0.25.x task directory."""

    task_id: str
    task_dir: Path
    instruction_path: Path
    task_toml_path: Path
    dockerfile_path: Path
    solve_sh_path: Path
    patch_path: Path
    test_sh_path: Path
    feature_test_path: Path
    fail_to_pass_path: Path
    pass_to_pass_path: Path
    commit_hash: str = Field(min_length=40, max_length=40)
    is_complete: bool
