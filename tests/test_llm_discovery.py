"""Unit tests for LLMClient and AI-assisted feature discovery (mocked, offline)."""

import json
from pathlib import Path
from unittest.mock import patch

from backend.analyzer.models import ClassInfo, RepositoryAnalysis, SourceModuleInfo
from backend.core.llm import LLMClient
from backend.discovery.engine import FeatureDiscoveryEngine


def test_llm_client_detects_gemini_key_and_parses_fenced_json(monkeypatch) -> None:
    """LLMClient selects GEMINI_API_KEY and strips markdown code fences when parsing JSON."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-fake-key")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    client = LLMClient(enabled=True)
    assert client.is_available is True
    assert client.provider == "gemini"

    with patch.object(client, "generate_text", return_value='```json\n[{"ok": true}]\n```'):
        parsed = client.generate_json("test")
    assert parsed == [{"ok": True}]


def test_discovery_engine_uses_llm_candidates_and_filters_them(monkeypatch) -> None:
    """FeatureDiscoveryEngine(use_llm=True) ingests LLM candidates and applies rule filters."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-fake-key")
    analysis = RepositoryAnalysis(
        repo_path=Path("/tmp/click"),
        commit_hash="a" * 40,
        total_files_scanned=5,
        source_modules=[
            SourceModuleInfo(
                module_name="click.core",
                relative_path="src/click/core.py",
                line_count=100,
                classes=[ClassInfo(name="Command", lineno=1)],
            )
        ],
    )

    mock_payload = [
        {
            "candidate_id": "llm-feat-dry-run",
            "title": "Add global --dry-run simulation mode to Context",
            "category": "context_management",
            "target_modules": ["click.core"],
            "target_symbols": ["Context"],
            "proposed_public_symbols": ["dry_run"],
            "problem_statement": "CLI commands lack a built-in dry-run flag.",
            "proposed_behavior": "Add dry_run support to Context.",
            "existing_behavior_checked": "Checked Context.",
            "acceptance_criteria": ["ctx.dry_run is True when enabled."],
            "edge_cases": ["Nested subcommands inherit dry_run."],
            "scores": {"novelty": 8.5, "usefulness": 9.0, "implementation_complexity": 5.0, "testability": 9.0},
        },
        {
            "candidate_id": "llm-feat-existing",
            "title": "Add Command class",
            "category": "cli_parsing",
            "target_modules": ["click.core"],
            "proposed_public_symbols": ["Command"],
            "problem_statement": "Need Command.",
            "proposed_behavior": "Add Command.",
            "acceptance_criteria": ["Command works."],
            "scores": {"novelty": 5.0, "usefulness": 5.0, "implementation_complexity": 5.0, "testability": 5.0},
        },
    ]

    engine = FeatureDiscoveryEngine(use_llm=True)
    with patch.object(engine.llm_client, "generate_json", return_value=mock_payload):
        report = engine.discover(analysis)

    assert report.llm_used is True
    ids = [c.candidate_id for c in report.candidates]
    assert "llm-feat-dry-run" in ids
    # Existing symbol 'Command' must be rejected by rules
    rejected_ids = [c.candidate_id for c in report.rejected_candidates]
    assert "llm-feat-existing" in rejected_ids
