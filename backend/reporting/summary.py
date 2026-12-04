"""ReportingEngine: aggregates all pipeline reports into final_summary.md."""

from datetime import datetime, timezone
import json
from pathlib import Path

from backend.analyzer.models import RepositoryAnalysis
from backend.discovery.models import FeatureCandidatesReport
from backend.evaluator.models import ValidationReport
from backend.variation.models import TaskDiversityReport


class ReportingEngine:
    """Generates a comprehensive Markdown summary of the full factory run."""

    def generate_summary(
        self,
        analysis: RepositoryAnalysis,
        candidates: FeatureCandidatesReport,
        diversity: TaskDiversityReport,
        validation: ValidationReport,
        tasks_dir: Path,
        output_path: Path,
    ) -> Path:
        """Render final_summary.md from all pipeline stage outputs."""
        lines: list[str] = [
            "# Coding Task Factory – Final Run Summary",
            "",
            f"- **Generated At (UTC):** `{datetime.now(timezone.utc).isoformat()}`",
            f"- **Target Repository:** `{analysis.dependencies.project_name or analysis.repo_path}`",
            f"- **Verified Base Commit:** `{analysis.commit_hash}`",
            f"- **Harbor Available:** `{validation.harbor_available}` | **Docker Available:** `{validation.docker_available}`",
            "",
            "## 1. Repository Analysis",
            "",
            f"- Source Modules: **{analysis.summary_stats.get('source_modules', 0)}**",
            f"- Classes / Methods: **{analysis.summary_stats.get('classes', 0)}** / **{analysis.summary_stats.get('methods', 0)}**",
            f"- Top-Level Functions: **{analysis.summary_stats.get('top_level_functions', 0)}**",
            f"- Test Files / Test Functions: **{analysis.summary_stats.get('test_files', 0)}** / **{analysis.summary_stats.get('test_functions', 0)}**",
            "",
            "## 2. Feature Discovery & Diversity",
            "",
            f"- Candidates Evaluated: **{candidates.total_candidates_evaluated}** (Accepted: **{candidates.accepted_count}**, Rejected: **{candidates.rejected_count}**)",
            f"- Selected Tasks: **{diversity.selected_count}** across **{len(diversity.unique_categories)}** unique categories (`{', '.join(diversity.unique_categories)}`)",
            f"- Max Pairwise Similarity: **{diversity.max_pairwise_similarity:.4f}** | Mean Pairwise Similarity: **{diversity.mean_pairwise_similarity:.4f}**",
            f"- Diversity Gate Passed: **{diversity.diversity_passed}**",
            "",
            "## 3. Generated Tasks Status",
            "",
            "| Task ID | Title | Category | F2P Tests | P2P Files | Harbor NOP | Harbor ORACLE | Mutation Killed |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]

        val_map = {r.task_id: r for r in validation.results}
        for sel in diversity.selected_tasks:
            tid = sel.task_id
            tdir = tasks_dir / tid
            f2p_file = tdir / "tests" / "fail_to_pass.json"
            p2p_file = tdir / "tests" / "pass_to_pass.json"
            f2p_count = len(json.loads(f2p_file.read_text(encoding="utf-8"))) if f2p_file.exists() else 0
            p2p_count = len(json.loads(p2p_file.read_text(encoding="utf-8"))) if p2p_file.exists() else 0

            vr = val_map.get(tid)
            if vr:
                nop_str = f"{vr.nop_result.status} ({vr.nop_result.reward})"
                ora_str = f"{vr.oracle_result.status} ({vr.oracle_result.reward})"
                mut_str = str(vr.mutation_result.mutant_killed) if vr.mutation_result else "n/a"
            else:
                nop_str = "not_run"
                ora_str = "not_run"
                mut_str = "not_run"

            lines.append(
                f"| `{tid}` | {sel.candidate.title} | `{sel.candidate.category}` | "
                f"{f2p_count} | {p2p_count} | {nop_str} | {ora_str} | {mut_str} |"
            )

        lines.extend(
            [
                "",
                "## 4. Generated Artifacts",
                "",
                "- `output/reports/repository_analysis.json`",
                "- `output/reports/feature_candidates.json`",
                "- `output/reports/task_diversity_report.json`",
                "- `output/reports/validation_report.json`",
                "- `output/reports/final_summary.md`",
                "- `output/tasks/task-001` through `output/tasks/task-005`",
                "",
            ]
        )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path
