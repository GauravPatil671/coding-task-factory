# Milestone 3: Feature Discovery Engine

## What Was Built

Milestone 3 implements the **Feature Discovery Engine** (`backend/discovery/`), which inspects `repository_analysis.json` to discover, filter, rank, and deduplicate realistic feature-development candidates into `feature_candidates.json`.

### Key Components

1. **`backend/discovery/models.py`**
   - `FeatureScore`: Multi-criteria scoring (`novelty`, `usefulness`, `implementation_complexity`, `testability`) with a weighted `overall_score`.
   - `FeatureCandidate`: Structured candidate description with target modules/symbols, problem statement, proposed behavior, acceptance criteria, edge cases, and rejection metadata.
   - `FeatureCandidatesReport`: Final ranked report serialized to `feature_candidates.json`.
2. **`backend/discovery/filters.py`**
   - `collect_existing_symbols()`: Reads all classes, functions, methods, and parameters from `RepositoryAnalysis`.
   - `validate_candidate_against_rules()`: Rejects bug-fix-only, documentation-only, formatting-only, and rename-only proposals, as well as any feature whose proposed symbols already exist in the analyzed repository.
   - `filter_overlapping_candidates()`: Compares candidates using token Jaccard similarity and symbol overlap to prevent duplicate/overlapping tasks.
3. **`backend/discovery/llm_client.py`**
   - `OptionalLLMClient`: Optional environment-variable-based LLM hook (`GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`) that is disabled by default so the pipeline runs 100% deterministically without external credentials.
4. **`backend/discovery/engine.py`**
   - `FeatureDiscoveryEngine`: Generates grounded Click feature candidates, validates them against existing symbols and rules, ranks them by `overall_score`, deduplicates overlaps, and saves `feature_candidates.json`.
5. **`main.py` (`discover` command)**
   - Runs `FeatureDiscoveryEngine` on `repository_analysis.json` (or analyzes the repo automatically if not yet run) and outputs `output/reports/feature_candidates.json`.

## Usage

```bash
python main.py discover --repo .external/click --ref 8.5.1
```
