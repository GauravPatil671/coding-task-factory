"""Unit tests for backend.discovery (filters, scoring, deduplication, and engine)."""

from pathlib import Path

from backend.analyzer.models import (
    ClassInfo,
    RepositoryAnalysis,
    SourceModuleInfo,
)
from backend.discovery import (
    FeatureCandidate,
    FeatureCandidatesReport,
    FeatureDiscoveryEngine,
    FeatureScore,
)
from backend.discovery.filters import (
    collect_existing_symbols,
    filter_overlapping_candidates,
    validate_candidate_against_rules,
)


def _make_sample_analysis() -> RepositoryAnalysis:
    """Create a minimal RepositoryAnalysis mimicking Click's core modules."""
    return RepositoryAnalysis(
        repo_path=Path("/tmp/click"),
        commit_hash="a" * 40,
        total_files_scanned=10,
        source_roots=["src"],
        source_modules=[
            SourceModuleInfo(
                module_name="click.core",
                relative_path="src/click/core.py",
                line_count=500,
                classes=[ClassInfo(name="Group", lineno=10), ClassInfo(name="Option", lineno=100)],
            ),
            SourceModuleInfo(
                module_name="click.types",
                relative_path="src/click/types.py",
                line_count=300,
                classes=[ClassInfo(name="ParamType", lineno=10), ClassInfo(name="Choice", lineno=80)],
            ),
            SourceModuleInfo(
                module_name="click.formatting",
                relative_path="src/click/formatting.py",
                line_count=200,
                classes=[ClassInfo(name="HelpFormatter", lineno=10)],
            ),
            SourceModuleInfo(
                module_name="click.testing",
                relative_path="src/click/testing.py",
                line_count=200,
                classes=[ClassInfo(name="CliRunner", lineno=10)],
            ),
        ],
    )


def _make_candidate(
    cid: str,
    title: str,
    problem: str = "CLI lacks feature X.",
    behavior: str = "Add feature X to click.",
    symbols: list[str] | None = None,
    score: float = 8.0,
) -> FeatureCandidate:
    return FeatureCandidate(
        candidate_id=cid,
        title=title,
        category="cli_parsing",
        target_modules=["click.core"],
        proposed_public_symbols=symbols or [cid],
        problem_statement=problem,
        proposed_behavior=behavior,
        existing_behavior_checked="Checked.",
        acceptance_criteria=["Behavior works."],
        scores=FeatureScore(
            novelty=score,
            usefulness=score,
            implementation_complexity=5.0,
            testability=score,
        ),
    )


def test_validate_candidate_rejects_prohibited_and_existing() -> None:
    """Filters must reject bugfix-only, docs-only, and already-existing symbol proposals."""
    analysis = _make_sample_analysis()
    existing = collect_existing_symbols(analysis)

    bugfix = _make_candidate("c1", "Fix bug in Option parser")
    assert "bug-fix-only" in (validate_candidate_against_rules(bugfix, existing) or "")

    docs_only = _make_candidate("c2", "Update README documentation only")
    assert "documentation-only" in (validate_candidate_against_rules(docs_only, existing) or "")

    already_exists = _make_candidate("c3", "Add Choice type", symbols=["Choice"])
    assert "Already exists upstream" in (validate_candidate_against_rules(already_exists, existing) or "")

    valid = _make_candidate("c4", "Add ByteSize type", symbols=["ByteSize"])
    assert validate_candidate_against_rules(valid, existing) is None


def test_filter_overlapping_candidates_rejects_duplicates() -> None:
    """Overlapping or symbol-colliding candidates are rejected in favor of higher-ranked ones."""
    c1 = _make_candidate(
        "c1",
        "Add ByteSize parameter type for size parsing",
        problem="Need human readable byte size parsing like 10MB.",
        behavior="Add ByteSize ParamType to parse 10MB into integer bytes.",
        symbols=["ByteSize"],
        score=9.0,
    )
    c2 = _make_candidate(
        "c2",
        "Add ByteSize parameter type for parsing sizes",
        problem="Need human readable byte size parsing like 10MB.",
        behavior="Add ByteSize ParamType to parse 10MB into integer bytes.",
        symbols=["ByteSize"],
        score=7.5,
    )
    c3 = _make_candidate(
        "c3",
        "Add Duration parameter type for time intervals",
        problem="Need human readable time duration parsing like 5m.",
        behavior="Add Duration ParamType returning timedelta.",
        symbols=["Duration"],
        score=8.5,
    )

    accepted, rejected = filter_overlapping_candidates([c1, c3, c2])
    assert [c.candidate_id for c in accepted] == ["c1", "c3"]
    assert [c.candidate_id for c in rejected] == ["c2"]
    assert rejected[0].rejected is True


def test_discovery_engine_discovers_ranks_and_saves(tmp_path: Path) -> None:
    """FeatureDiscoveryEngine discovers >= 5 distinct ranked candidates without an LLM."""
    analysis = _make_sample_analysis()
    engine = FeatureDiscoveryEngine(use_llm=False)
    report = engine.discover(analysis)

    assert report.llm_used is False
    assert report.accepted_count >= 5
    scores = [c.scores.overall_score for c in report.candidates]
    assert scores == sorted(scores, reverse=True)

    out_path = tmp_path / "feature_candidates.json"
    engine.save_report(report, out_path)
    loaded = FeatureCandidatesReport.model_validate_json(out_path.read_text(encoding="utf-8"))
    assert loaded.accepted_count == report.accepted_count
