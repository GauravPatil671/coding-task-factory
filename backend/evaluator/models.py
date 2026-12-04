"""Pydantic models for Harbor NOP/ORACLE validation and mutation testing."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class HarborPassResult(BaseModel):
    """Result of a single Harbor pass (`nop` or `oracle`)."""

    agent: Literal["nop", "oracle"]
    status: Literal["passed", "failed", "execution_error", "environment_unavailable"]
    reward: float | None = None
    exit_code: int | None = None
    output_dir: Path
    log_path: Path | None = None
    error_message: str | None = None
    duration_seconds: float = 0.0


class MutationResult(BaseModel):
    """Result of mutating a reference solution to verify test suite sensitivity."""

    task_id: str
    mutant_description: str
    mutant_killed: bool
    exit_code: int


class TaskValidationResult(BaseModel):
    """Combined validation result for a single task package."""

    task_id: str
    nop_result: HarborPassResult
    oracle_result: HarborPassResult
    mutation_result: MutationResult | None = None
    overall_passed: bool


class ValidationReport(BaseModel):
    """Full validation report saved as validation_report.json."""

    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    harbor_available: bool
    docker_available: bool
    tasks_dir: Path
    total_tasks: int
    passed_tasks: int
    failed_tasks: int
    execution_errors: int
    results: list[TaskValidationResult] = Field(default_factory=list)
