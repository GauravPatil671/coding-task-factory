"""TaskVariationEngine: selects exactly N distinct tasks and builds a diversity report."""

import logging
from pathlib import Path

from backend.core.exceptions import FactoryError
from backend.discovery.models import FeatureCandidate, FeatureCandidatesReport
from backend.variation.models import (
    PairwiseSimilarity,
    RejectedOverlap,
    SelectedTask,
    TaskDiversityReport,
)
from backend.variation.similarity import compare_candidates

logger = logging.getLogger("coding_task_factory.variation")


class InsufficientDistinctTasksError(FactoryError):
    """Raised when fewer than the requested number of distinct tasks can be selected."""


class TaskVariationEngine:
    """Selects substantively different tasks and verifies pairwise diversity."""

    def __init__(self, similarity_threshold: float = 0.45) -> None:
        self.similarity_threshold = similarity_threshold

    def select_tasks(
        self,
        discovery_report: FeatureCandidatesReport,
        count: int = 5,
    ) -> TaskDiversityReport:
        """Select `count` distinct tasks, prioritizing category and scope diversity."""
        pool = [c for c in discovery_report.candidates if not c.rejected]
        if len(pool) < count:
            raise InsufficientDistinctTasksError(
                f"Need {count} distinct candidates, but only {len(pool)} accepted candidates exist."
            )

        selected: list[FeatureCandidate] = []
        rejected: list[RejectedOverlap] = []
        used_categories: set[str] = set()

        # Pass 1: Pick highest-ranked distinct candidate per unique category first
        remaining: list[FeatureCandidate] = []
        for cand in pool:
            if len(selected) >= count:
                break
            if cand.category in used_categories:
                remaining.append(cand)
                continue
            conflict = self._find_conflict(cand, selected)
            if conflict:
                rejected.append(RejectedOverlap(candidate_id=cand.candidate_id, title=cand.title, reason=conflict))
                continue
            selected.append(cand)
            used_categories.add(cand.category)

        # Pass 2: If fewer than `count` unique categories exist, fill from remaining distinct candidates
        for cand in remaining:
            if len(selected) >= count:
                break
            conflict = self._find_conflict(cand, selected)
            if conflict:
                rejected.append(RejectedOverlap(candidate_id=cand.candidate_id, title=cand.title, reason=conflict))
                continue
            selected.append(cand)

        if len(selected) < count:
            raise InsufficientDistinctTasksError(
                f"Could only select {len(selected)}/{count} distinct tasks after overlap filtering."
            )

        selected_tasks = [
            SelectedTask(
                task_id=f"task-{idx:03d}",
                selection_rank=idx,
                candidate=cand,
            )
            for idx, cand in enumerate(selected, start=1)
        ]

        comparisons: list[PairwiseSimilarity] = []
        for i in range(len(selected_tasks)):
            for j in range(i + 1, len(selected_tasks)):
                ta = selected_tasks[i]
                tb = selected_tasks[j]
                comparisons.append(
                    compare_candidates(
                        ta.candidate,
                        tb.candidate,
                        ta.task_id,
                        tb.task_id,
                        similarity_threshold=self.similarity_threshold,
                    )
                )

        max_sim = max((c.combined_similarity for c in comparisons), default=0.0)
        mean_sim = round(
            sum(c.combined_similarity for c in comparisons) / len(comparisons), 4
        ) if comparisons else 0.0
        diversity_passed = all(c.is_distinct for c in comparisons)

        unique_categories = sorted({t.candidate.category for t in selected_tasks})
        unique_modules = sorted({m for t in selected_tasks for m in t.candidate.target_modules})

        return TaskDiversityReport(
            repo_path=discovery_report.repo_path,
            commit_hash=discovery_report.commit_hash,
            requested_count=count,
            selected_count=len(selected_tasks),
            unique_categories=unique_categories,
            unique_target_modules=unique_modules,
            max_pairwise_similarity=max_sim,
            mean_pairwise_similarity=mean_sim,
            diversity_passed=diversity_passed,
            selected_tasks=selected_tasks,
            rejected_for_overlap=rejected,
            pairwise_comparisons=comparisons,
        )

    def save_report(self, report: TaskDiversityReport, output_path: Path) -> Path:
        """Save TaskDiversityReport as JSON."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        logger.info("Saved task diversity report to %s", output_path)
        return output_path

    def _find_conflict(
        self,
        candidate: FeatureCandidate,
        selected: list[FeatureCandidate],
    ) -> str | None:
        """Return a conflict reason if candidate overlaps any already-selected task."""
        for idx, kept in enumerate(selected, start=1):
            sim = compare_candidates(
                candidate,
                kept,
                candidate.candidate_id,
                f"task-{idx:03d}",
                similarity_threshold=self.similarity_threshold,
            )
            if not sim.is_distinct:
                return (
                    f"Too similar to {sim.task_b_id} "
                    f"(combined_similarity={sim.combined_similarity:.2f}, "
                    f"symbol_overlap={sim.symbol_overlap:.2f})"
                )
        return None
