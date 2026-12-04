# Coding Task Factory

Automated pipeline for analyzing a Python Git repository (`pallets/click`), discovering distinct feature-development opportunities, generating reference implementations and test suites, and packaging/validating tasks in **Harbor 0.25.x** format.

## Project Status

- **Milestone 1 (Complete):** Project setup, core utilities, CLI entry point, and `RepositoryManager` for isolated commit verification and baseline testing.
- **Milestone 2 (Complete):** AST-based `RepositoryAnalyzer` (`backend/analyzer/`) producing `repository_analysis.json` with module, class, method, dependency, and test-coverage metadata.
- **Milestones 3–10:** Upcoming.

See [docs/milestone_1.md](docs/milestone_1.md) and [docs/milestone_2.md](docs/milestone_2.md) for architecture and usage details.

## Quick Start

```bash
pip install -r requirements.txt
python -m pytest
python main.py verify-base --repo .external/click --ref 8.5.1
python main.py analyze --repo .external/click --ref 8.5.1
```
