"""Semantic, lexical, and symbol-level similarity metrics for detecting task overlap."""

from collections import Counter
import math
import re

from backend.discovery.models import FeatureCandidate
from backend.variation.models import PairwiseSimilarity

_WORD_RE = re.compile(r"[a-z0-9_]+")
_STOPWORDS = {
    "the", "a", "an", "and", "or", "to", "of", "in", "for", "with", "on",
    "when", "is", "are", "be", "that", "this", "it", "as", "by", "from",
    "click", "option", "command", "add", "support", "feature",
}


def _tokens(text: str) -> list[str]:
    return [w for w in _WORD_RE.findall(text.lower()) if w not in _STOPWORDS and len(w) > 2]


def _ngrams(tokens: list[str]) -> set[str]:
    unigrams = set(tokens)
    bigrams = {f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)}
    return unigrams | bigrams


def _jaccard(set_a: set[str], set_b: set[str]) -> float:
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


def _cosine(tokens_a: list[str], tokens_b: list[str]) -> float:
    if not tokens_a or not tokens_b:
        return 0.0
    ca = Counter(tokens_a)
    cb = Counter(tokens_b)
    dot = sum(ca[k] * cb[k] for k in ca.keys() & cb.keys())
    norm_a = math.sqrt(sum(v * v for v in ca.values()))
    norm_b = math.sqrt(sum(v * v for v in cb.values()))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def compare_candidates(
    a: FeatureCandidate,
    b: FeatureCandidate,
    task_a_id: str,
    task_b_id: str,
    similarity_threshold: float = 0.45,
) -> PairwiseSimilarity:
    """Compare two FeatureCandidates on requirements, behavior, and symbols (ignoring titles)."""
    req_a = f"{a.problem_statement} {a.proposed_behavior} {' '.join(a.acceptance_criteria)}"
    req_b = f"{b.problem_statement} {b.proposed_behavior} {' '.join(b.acceptance_criteria)}"

    tok_a = _tokens(req_a)
    tok_b = _tokens(req_b)

    lexical_sim = _jaccard(_ngrams(tok_a), _ngrams(tok_b))
    beh_a = _tokens(f"{a.proposed_behavior} {' '.join(a.acceptance_criteria)}")
    beh_b = _tokens(f"{b.proposed_behavior} {' '.join(b.acceptance_criteria)}")
    behavior_sim = _cosine(beh_a, beh_b)

    syms_a = set(a.proposed_public_symbols) | set(a.target_symbols)
    syms_b = set(b.proposed_public_symbols) | set(b.target_symbols)
    symbol_ov = _jaccard(syms_a, syms_b)

    combined = round(0.40 * lexical_sim + 0.40 * behavior_sim + 0.20 * symbol_ov, 4)
    same_cat = a.category == b.category
    is_distinct = combined < similarity_threshold and not bool(
        set(a.proposed_public_symbols) & set(b.proposed_public_symbols)
    )

    return PairwiseSimilarity(
        task_a_id=task_a_id,
        task_b_id=task_b_id,
        lexical_similarity=round(lexical_sim, 4),
        behavior_similarity=round(behavior_sim, 4),
        symbol_overlap=round(symbol_ov, 4),
        same_category=same_cat,
        combined_similarity=combined,
        is_distinct=is_distinct,
    )
