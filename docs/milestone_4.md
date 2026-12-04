# Milestone 4: Task Diversity & Selection

## What Was Built

Milestone 4 implements the **Task Variation Engine** (`backend/variation/`), which selects **exactly five** substantively distinct feature-development tasks from `feature_candidates.json` and produces `task_diversity_report.json`.

### Key Components

1. **`backend/variation/models.py`**
   - `PairwiseSimilarity`: Records lexical similarity, behavioral cosine similarity, symbol overlap, category match, combined score, and `is_distinct` flag for every pair of selected tasks.
   - `SelectedTask`: Assigns canonical task IDs (`task-001` through `task-005`) and selection rank.
   - `TaskDiversityReport`: Full diversity audit serialized to `task_diversity_report.json`.
2. **`backend/variation/similarity.py`**
   - `compare_candidates()`: Compares requirements, proposed behaviors, acceptance criteria, and public/target symbols (ignoring superficial title differences) so reworded or renamed duplicates are caught.
3. **`backend/variation/engine.py`**
   - `TaskVariationEngine.select_tasks()`: Selects `count=5` tasks while prioritizing distinct categories and verifying that every pair passes the similarity and symbol-disjointness threshold.
   - `TaskVariationEngine.save_report()`: Writes `output/reports/task_diversity_report.json`.
