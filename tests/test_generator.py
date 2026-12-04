"""Unit tests for backend.generator.instruction_generator."""

from pathlib import Path

from backend.analyzer.models import ClassInfo, RepositoryAnalysis, SourceModuleInfo
from backend.discovery.models import FeatureCandidate, FeatureScore
from backend.generator import TaskInstructionGenerator
from backend.variation.models import SelectedTask


def test_instruction_generator_renders_all_required_sections(tmp_path: Path) -> None:
    """Generated instruction.md includes all required sections and repository context."""
    analysis = RepositoryAnalysis(
        repo_path=Path("/tmp/click"),
        commit_hash="b" * 40,
        total_files_scanned=5,
        source_roots=["src"],
        source_modules=[
            SourceModuleInfo(
                module_name="click.types",
                relative_path="src/click/types.py",
                line_count=200,
                classes=[ClassInfo(name="ParamType", lineno=10)],
            )
        ],
    )
    selected = SelectedTask(
        task_id="task-003",
        selection_rank=3,
        candidate=FeatureCandidate(
            candidate_id="feat-bytesize-param-type",
            title="Add ByteSize parameter type for human-readable size parsing",
            category="parameter_types",
            target_modules=["click.types"],
            target_symbols=["ParamType"],
            proposed_public_symbols=["ByteSize"],
            problem_statement="Need human-readable byte size parsing.",
            proposed_behavior="Add ByteSize(ParamType) to click.types.",
            existing_behavior_checked="Verified absent.",
            acceptance_criteria=["Parses '10KB' -> 10000."],
            edge_cases=["Whitespace around unit."],
            scores=FeatureScore(novelty=8.5, usefulness=9.0, implementation_complexity=5.5, testability=9.5),
        ),
    )

    gen = TaskInstructionGenerator()
    out_file = tmp_path / "task-003" / "instruction.md"
    gen.generate_for_task(selected, analysis, out_file)

    text = out_file.read_text(encoding="utf-8")
    for heading in (
        "# task-003:",
        "## 1. Problem Statement",
        "## 2. Background Context",
        "## 3. Detailed Requirements",
        "## 4. Expected Behaviour",
        "## 5. Acceptance Criteria",
        "## 6. Constraints",
        "## 7. Edge Cases",
        "## 8. Testing Requirements",
    ):
        assert heading in text
    assert "src/click/types.py" in text
    assert "b" * 40 in text
