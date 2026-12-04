# Coding Task Factory

Automated, reproducible Python pipeline for analyzing `pallets/click`, discovering five substantively distinct feature-development tasks, generating isolated reference implementations and behavior-focused `pytest` suites, and packaging/validating them for **Harbor 0.25.x**.

## Milestones (All 10 Complete)

1. **Project Setup & Repository Manager** ([docs/milestone_1.md](docs/milestone_1.md))
2. **AST Repository Analyzer** ([docs/milestone_2.md](docs/milestone_2.md))
3. **Feature Discovery Engine** ([docs/milestone_3.md](docs/milestone_3.md))
4. **Task Diversity & Selection** ([docs/milestone_4.md](docs/milestone_4.md))
5. **Instruction Generation** ([docs/milestone_5.md](docs/milestone_5.md))
6. **Reference Solution Generation** ([docs/milestone_6.md](docs/milestone_6.md))
7. **Test Generation & Fail-to-Pass Verification** ([docs/milestone_7.md](docs/milestone_7.md))
8. **Harbor 0.25.x Packaging** ([docs/milestone_8.md](docs/milestone_8.md))
9. **Docker & Harbor Validation Engine + Mutation Testing** ([docs/milestone_9.md](docs/milestone_9.md))
10. **Reporting & Technical Architecture** ([docs/architecture.md](docs/architecture.md))

## Quick Start

```bash
pip install -r requirements.txt

# Run the factory's own unit test suite
python -m pytest

# Verify Click baseline commit
python main.py verify-base --repo .external/click --ref 8.5.1

# Run individual stages or full pipeline
python main.py analyze --repo .external/click --ref 8.5.1
python main.py discover --repo .external/click --ref 8.5.1
python main.py generate --repo .external/click --ref 8.5.1 --count 5
python main.py validate --tasks output/tasks
python main.py run-all --repo .external/click --ref 8.5.1 --count 5
```
