"""LLM-assisted feature discovery adapter using backend.core.llm.LLMClient."""

import logging

from backend.analyzer.models import RepositoryAnalysis
from backend.core.llm import LLMClient
from backend.discovery.models import FeatureCandidate, FeatureScore

logger = logging.getLogger("coding_task_factory.discovery.llm")


class OptionalLLMClient(LLMClient):
    """Generates candidate FeatureCandidate proposals from RepositoryAnalysis via LLM."""

    def generate_feature_candidates(
        self,
        analysis: RepositoryAnalysis,
        existing_symbols: set[str],
        desired_count: int = 8,
    ) -> list[FeatureCandidate]:
        """Ask the configured LLM to propose distinct, testable feature candidates."""
        if not self.is_available:
            return []

        modules_summary = [
            {
                "module": m.module_name,
                "classes": [c.name for c in m.classes[:10]],
                "functions": [f.name for f in m.functions[:10]],
            }
            for m in analysis.source_modules
        ]

        system_prompt = (
            "You are a Senior Python Engineer designing realistic, non-overlapping feature-development "
            "tasks for an open-source Python library. Never propose bug fixes, doc-only changes, "
            "formatting changes, or features whose symbols already exist."
        )
        prompt = (
            f"Repository: {analysis.dependencies.project_name or 'pallets/click'} "
            f"(commit {analysis.commit_hash})\n"
            f"Modules & symbols summary:\n{modules_summary}\n\n"
            f"Propose {desired_count} substantively different, realistic new feature candidates.\n"
            "Return ONLY a JSON array of objects, each with keys:\n"
            '  "candidate_id" (slug, e.g. "feat-my-feature"),\n'
            '  "title" (string),\n'
            '  "category" (one of: cli_parsing, command_routing, parameter_types, output_formatting, testing_utilities, error_handling, context_management),\n'
            '  "target_modules" (list of module strings from above),\n'
            '  "target_symbols" (list of existing classes/functions to extend),\n'
            '  "proposed_public_symbols" (list of NEW public class/method/param names),\n'
            '  "problem_statement" (string),\n'
            '  "proposed_behavior" (string),\n'
            '  "existing_behavior_checked" (string),\n'
            '  "acceptance_criteria" (list of 2-4 testable strings),\n'
            '  "edge_cases" (list of 2-3 strings),\n'
            '  "scores": {"novelty": 0-10, "usefulness": 0-10, "implementation_complexity": 0-10, "testability": 0-10}\n'
        )

        payload = self.generate_json(prompt, system_prompt=system_prompt)
        if not isinstance(payload, list):
            return []

        candidates: list[FeatureCandidate] = []
        for idx, item in enumerate(payload, start=1):
            if not isinstance(item, dict):
                continue
            try:
                scores_data = item.get("scores", {})
                cand = FeatureCandidate(
                    candidate_id=str(item.get("candidate_id") or f"llm-feat-{idx:03d}"),
                    title=str(item["title"]),
                    category=str(item.get("category", "cli_parsing")),
                    target_modules=list(item.get("target_modules", [])),
                    target_symbols=list(item.get("target_symbols", [])),
                    proposed_public_symbols=list(item.get("proposed_public_symbols", [])),
                    problem_statement=str(item["problem_statement"]),
                    proposed_behavior=str(item["proposed_behavior"]),
                    existing_behavior_checked=str(
                        item.get("existing_behavior_checked", "Checked against repository_analysis.json.")
                    ),
                    acceptance_criteria=list(item.get("acceptance_criteria", [])),
                    edge_cases=list(item.get("edge_cases", [])),
                    scores=FeatureScore(**scores_data)
                    if isinstance(scores_data, dict)
                    else FeatureScore(novelty=8.0, usefulness=8.0, implementation_complexity=6.0, testability=8.5),
                    source="llm",
                )
                candidates.append(cand)
            except Exception as exc:
                logger.warning("Skipping malformed LLM candidate #%d: %s", idx, exc)

        logger.info("LLM (%s) generated %d candidate(s).", self.provider, len(candidates))
        return candidates
