"""Task Variation Engine package for selecting distinct, non-overlapping tasks."""

from backend.variation.engine import TaskVariationEngine
from backend.variation.models import (
    PairwiseSimilarity,
    SelectedTask,
    TaskDiversityReport,
)

__all__ = [
    "PairwiseSimilarity",
    "SelectedTask",
    "TaskDiversityReport",
    "TaskVariationEngine",
]
