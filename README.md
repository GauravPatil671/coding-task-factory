# Coding Task Factory

Automated pipeline for analyzing a Python Git repository (`pallets/click`), discovering distinct feature-development opportunities, generating reference implementations and test suites, and packaging/validating tasks in **Harbor 0.25.x** format.

## Project Status

- **Milestone 1 (Complete):** Project setup, core utilities, CLI entry point, and `RepositoryManager` for isolated commit verification and baseline testing.
- **Milestones 2–10:** Upcoming.

See [docs/milestone_1.md](docs/milestone_1.md) for Milestone 1 architecture and usage details.

## Quick Start

```bash
pip install -r requirements.txt
python -m pytest
python main.py verify-base --repo <path-to-click-repo> --ref 8.1.8
```
