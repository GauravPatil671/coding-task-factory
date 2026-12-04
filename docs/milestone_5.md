# Milestone 5: Instruction Generation

## What Was Built

Milestone 5 implements the **Task Instruction Generator** (`backend/generator/`), which transforms each selected task from `task_diversity_report.json` and `repository_analysis.json` into a complete, self-contained `instruction.md` file.

### Key Components

1. **`templates/instruction.md.j2`**
   - Jinja2 template containing Task Metadata, Problem Statement, Background Context (target files & AST symbols), Detailed Requirements, Expected Behaviour, Acceptance Criteria, Constraints, Edge Cases, and Testing Requirements.
2. **`backend/generator/models.py`**
   - `TaskInstructionSpec` and `ModuleContextSummary` Pydantic models.
3. **`backend/generator/instruction_generator.py`**
   - `TaskInstructionGenerator.build_spec()`: Enriches each `SelectedTask` with concrete file paths, classes/functions from `RepositoryAnalysis`, and detailed API specifications.
   - `TaskInstructionGenerator.generate_for_task()`: Renders and writes `instruction.md` for each task (`output/tasks/task-001/instruction.md` .. `task-005/instruction.md`).
