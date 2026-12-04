# Coding Task Factory

Automated pipeline for analyzing a Python Git repository (`pallets/click`), discovering distinct feature-development opportunities, generating reference implementations and test suites, and packaging/validating tasks in **Harbor 0.25.x** format.

## Project Status

- **Milestone 1 (Complete):** Project setup, core utilities, CLI entry point, and `RepositoryManager` for isolated commit verification and baseline testing.
- **Milestone 2 (Complete):** AST-based `RepositoryAnalyzer` (`backend/analyzer/`) producing `repository_analysis.json` with module, class, method, dependency, and test-coverage metadata.
- **Milestone 3 (Complete):** `FeatureDiscoveryEngine` (`backend/discovery/`) producing ranked, filtered, non-overlapping feature candidates in `feature_candidates.json`.
- **Milestone 4 (Complete):** `TaskVariationEngine` (`backend/variation/`) selecting 5 substantively distinct tasks across unique categories and producing `task_diversity_report.json`.
- **Milestone 5 (Complete):** `TaskInstructionGenerator` (`backend/generator/`) rendering self-contained `instruction.md` files from `templates/instruction.md.j2`.
- **Milestone 6 (Complete):** `ReferenceSolutionGenerator` (`backend/solution/`) generating and verifying isolated `changes.patch` and `solve.sh` solutions for all 5 tasks.
- **Milestone 7 (Complete):** `TestGenerator` (`backend/testing/`) generating `test_feature.py`, `fail_to_pass.json`, `pass_to_pass.json`, and verifying fail-to-pass behavior on all 5 tasks.
- **Milestone 8 (Complete):** `HarborPackager` (`backend/harbor/`) generating Harbor 0.25.x task packages (`task.toml`, `Dockerfile`, `test.sh`, `solve.sh`) and `main.py generate`.
- **Milestone 9 (Complete):** `ValidationEngine` (`backend/evaluator/`) for Harbor NOP/ORACLE validation, null-reward handling, and mutation testing (`main.py validate`).
- **Milestone 10:** Upcoming.

See [docs/milestone_1.md](docs/milestone_1.md) through [docs/milestone_9.md](docs/milestone_9.md) for architecture and usage details.

## Quick Start

```bash
pip install -r requirements.txt
python -m pytest
python main.py verify-base --repo .external/click --ref 8.5.1
python main.py analyze --repo .external/click --ref 8.5.1
python main.py discover --repo .external/click --ref 8.5.1
```
