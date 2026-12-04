"""Pydantic models for task instruction generation."""

from pydantic import BaseModel, Field


class ModuleContextSummary(BaseModel):
    """Relevant module context extracted from RepositoryAnalysis."""

    module_name: str
    relative_path: str
    classes: list[str] = Field(default_factory=list)
    functions: list[str] = Field(default_factory=list)


class TaskInstructionSpec(BaseModel):
    """Complete self-contained specification rendered into instruction.md."""

    task_id: str
    title: str
    category: str
    project_name: str
    commit_hash: str
    target_files: list[str] = Field(default_factory=list)
    problem_statement: str
    background_context: str
    module_context: list[ModuleContextSummary] = Field(default_factory=list)
    detailed_requirements: list[str] = Field(default_factory=list)
    expected_behavior: str
    acceptance_criteria: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    edge_cases: list[str] = Field(default_factory=list)
    testing_requirements: str
