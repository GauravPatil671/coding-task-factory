"""Pydantic models for task variation and diversity reporting (task_diversity_report.json)."""

from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field

from backend.discovery.models import FeatureCandidate


class PairwiseSimilarity(BaseModel):
    """Similarity metrics between two selected tasks."""

    task_a_id: str
    task_b_id: str
    lexical_similarity: float = Field(ge=0.0, le=1.0)
    behavior_similarity: float = Field(ge=0.0, le=1.0)
    symbol_overlap: float = Field(ge=0.0, le=1.0)
    same_category: bool
    combined_similarity: float = Field(ge=0.0, le=1.0)
    is_distinct: bool


class SelectedTask(BaseModel):
    """A candidate selected and assigned a canonical task ID (e.g. task-001)."""

    task_id: str
    selection_rank: int
    candidate: FeatureCandidate


class RejectedOverlap(BaseModel):
    """Candidate skipped during diversity selection due to overlap or category saturation."""

    candidate_id: str
    title: str
    reason: str


class TaskDiversityReport(BaseModel):
    """Output report saved as task_diversity_report.json."""

    repo_path: Path
    commit_hash: str = Field(min_length=40, max_length=40)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    requested_count: int
    selected_count: int
    unique_categories: list[str] = Field(default_factory=list)
    unique_target_modules: list[str] = Field(default_factory=list)
    max_pairwise_similarity: float = Field(ge=0.0, le=1.0)
    mean_pairwise_similarity: float = Field(ge=0.0, le=1.0)
    diversity_passed: bool
    selected_tasks: list[SelectedTask] = Field(default_factory=list)
    rejected_for_overlap: list[RejectedOverlap] = Field(default_factory=list)
    pairwise_comparisons: list[PairwiseSimilarity] = Field(default_factory=list)
