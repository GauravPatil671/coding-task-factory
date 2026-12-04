"""Pydantic models for feature discovery and candidate ranking (feature_candidates.json)."""

from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field, computed_field


class FeatureScore(BaseModel):
    """Multi-criteria ranking scores for a candidate feature (0.0 to 10.0)."""

    novelty: float = Field(ge=0.0, le=10.0)
    usefulness: float = Field(ge=0.0, le=10.0)
    implementation_complexity: float = Field(ge=0.0, le=10.0)
    testability: float = Field(ge=0.0, le=10.0)

    @computed_field
    @property
    def overall_score(self) -> float:
        """Weighted composite score prioritizing testability, usefulness, and novelty."""
        score = (
            0.30 * self.novelty
            + 0.30 * self.usefulness
            + 0.25 * self.testability
            + 0.15 * self.implementation_complexity
        )
        return round(score, 3)


class FeatureCandidate(BaseModel):
    """A single candidate feature-development proposal."""

    candidate_id: str
    title: str
    category: str
    target_modules: list[str] = Field(default_factory=list)
    target_symbols: list[str] = Field(default_factory=list)
    proposed_public_symbols: list[str] = Field(default_factory=list)
    problem_statement: str
    proposed_behavior: str
    existing_behavior_checked: str
    acceptance_criteria: list[str] = Field(default_factory=list)
    edge_cases: list[str] = Field(default_factory=list)
    scores: FeatureScore
    rejected: bool = False
    rejection_reason: str | None = None
    source: str = "deterministic"


class FeatureCandidatesReport(BaseModel):
    """Output report saved as feature_candidates.json."""

    repo_path: Path
    commit_hash: str = Field(min_length=40, max_length=40)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    llm_used: bool = False
    total_candidates_evaluated: int
    accepted_count: int
    rejected_count: int
    candidates: list[FeatureCandidate] = Field(default_factory=list)
    rejected_candidates: list[FeatureCandidate] = Field(default_factory=list)
