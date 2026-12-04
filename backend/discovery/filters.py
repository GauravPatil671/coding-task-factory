"""Filtering and deduplication rules for candidate feature proposals."""

import re

from backend.analyzer.models import RepositoryAnalysis
from backend.discovery.models import FeatureCandidate

PROHIBITED_PATTERNS = (
    (re.compile(r"\b(fix bug|bugfix|bug fix|patch crash|hotfix)\b", re.I), "Prohibited: bug-fix-only proposal"),
    (re.compile(r"\b(docs only|documentation only|update readme|fix typo)\b", re.I), "Prohibited: documentation-only proposal"),
    (re.compile(r"\b(format only|reformat|linting only|pep8 only)\b", re.I), "Prohibited: formatting-only proposal"),
    (re.compile(r"\b(rename only|simply rename|alias without behavior)\b", re.I), "Prohibited: renaming-only proposal"),
)

_TOKEN_RE = re.compile(r"[a-z0-9_]+")


def collect_existing_symbols(analysis: RepositoryAnalysis) -> set[str]:
    """Collect all existing class, function, method, and parameter names from RepositoryAnalysis."""
    symbols: set[str] = set()
    for mod in analysis.source_modules:
        for fn in mod.functions:
            symbols.add(fn.name)
            for param in fn.parameters:
                symbols.add(param.name.lstrip("*"))
        for cls in mod.classes:
            symbols.add(cls.name)
            for method in cls.methods:
                symbols.add(method.name)
                for param in method.parameters:
                    symbols.add(param.name.lstrip("*"))
    return symbols


def validate_candidate_against_rules(
    candidate: FeatureCandidate,
    existing_symbols: set[str],
) -> str | None:
    """Return a rejection reason if candidate violates hackathon rules or already exists."""
    combined_text = f"{candidate.title} {candidate.problem_statement} {candidate.proposed_behavior}"
    for pattern, reason in PROHIBITED_PATTERNS:
        if pattern.search(combined_text):
            return reason

    # Check if proposed new public symbols already exist in the analyzed codebase
    for sym in candidate.proposed_public_symbols:
        leaf = sym.split(".")[-1]
        if leaf in existing_symbols:
            return f"Already exists upstream: symbol '{leaf}' was found in repository analysis"

    if not candidate.acceptance_criteria:
        return "Missing objective acceptance criteria"

    return None


def _tokenize(text: str) -> set[str]:
    """Lowercase alphanumeric tokenization for overlap comparison."""
    stopwords = {"the", "a", "an", "and", "or", "to", "of", "in", "for", "with", "on", "when", "is"}
    return {t for t in _TOKEN_RE.findall(text.lower()) if t not in stopwords and len(t) > 2}


def compute_text_similarity(a: str, b: str) -> float:
    """Compute Jaccard similarity between two text strings."""
    tokens_a = _tokenize(a)
    tokens_b = _tokenize(b)
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def filter_overlapping_candidates(
    ranked_candidates: list[FeatureCandidate],
    similarity_threshold: float = 0.55,
) -> tuple[list[FeatureCandidate], list[FeatureCandidate]]:
    """Keep distinct candidates in rank order and reject overlapping duplicates."""
    accepted: list[FeatureCandidate] = []
    rejected: list[FeatureCandidate] = []

    for candidate in ranked_candidates:
        cand_text = f"{candidate.title} {candidate.problem_statement} {candidate.proposed_behavior}"
        overlap_reason: str | None = None

        for kept in accepted:
            kept_text = f"{kept.title} {kept.problem_statement} {kept.proposed_behavior}"
            sim = compute_text_similarity(cand_text, kept_text)
            if sim >= similarity_threshold:
                overlap_reason = (
                    f"Overlaps with higher-ranked candidate '{kept.candidate_id}' "
                    f"(similarity={sim:.2f})"
                )
                break

            # Also prevent two candidates from proposing the exact same public symbol
            shared_syms = set(candidate.proposed_public_symbols) & set(kept.proposed_public_symbols)
            if shared_syms:
                overlap_reason = (
                    f"Proposes same public symbol(s) {sorted(shared_syms)} as '{kept.candidate_id}'"
                )
                break

        if overlap_reason:
            rejected.append(candidate.model_copy(update={"rejected": True, "rejection_reason": overlap_reason}))
        else:
            accepted.append(candidate)

    return accepted, rejected
