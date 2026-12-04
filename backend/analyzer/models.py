"""Pydantic data models for structured repository analysis (repository_analysis.json)."""

from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field


class ParameterInfo(BaseModel):
    """Represents a function or method parameter."""

    name: str
    annotation: str | None = None
    default: str | None = None
    kind: str = "positional_or_keyword"


class FunctionInfo(BaseModel):
    """Represents a top-level function or class method extracted via AST."""

    name: str
    is_async: bool = False
    parameters: list[ParameterInfo] = Field(default_factory=list)
    return_annotation: str | None = None
    decorators: list[str] = Field(default_factory=list)
    docstring: str | None = None
    lineno: int
    end_lineno: int | None = None


class ClassInfo(BaseModel):
    """Represents a Python class extracted via AST."""

    name: str
    bases: list[str] = Field(default_factory=list)
    decorators: list[str] = Field(default_factory=list)
    docstring: str | None = None
    methods: list[FunctionInfo] = Field(default_factory=list)
    lineno: int
    end_lineno: int | None = None


class ImportInfo(BaseModel):
    """Represents an import statement in a Python file."""

    module: str | None = None
    names: list[str] = Field(default_factory=list)
    level: int = 0
    is_relative: bool = False
    resolved_module: str | None = None


class CommentNote(BaseModel):
    """Represents a notable comment (e.g. TODO, NOTE, FIXME) extracted from source."""

    lineno: int
    tag: str
    text: str


class SourceModuleInfo(BaseModel):
    """AST and metadata summary for a single Python source module."""

    module_name: str
    relative_path: str
    line_count: int
    docstring: str | None = None
    imports: list[ImportInfo] = Field(default_factory=list)
    classes: list[ClassInfo] = Field(default_factory=list)
    functions: list[FunctionInfo] = Field(default_factory=list)
    notable_comments: list[CommentNote] = Field(default_factory=list)


class TestFileInfo(BaseModel):
    """Metadata for an existing pytest test file."""

    relative_path: str
    line_count: int
    test_functions: list[str] = Field(default_factory=list)
    test_classes: list[str] = Field(default_factory=list)
    fixtures: list[str] = Field(default_factory=list)
    imported_modules: list[str] = Field(default_factory=list)
    target_source_modules: list[str] = Field(default_factory=list)


class DependencySummary(BaseModel):
    """Package and import dependency summary for the repository."""

    project_name: str | None = None
    version: str | None = None
    requires_python: str | None = None
    runtime_dependencies: list[str] = Field(default_factory=list)
    optional_dependencies: dict[str, list[str]] = Field(default_factory=dict)
    stdlib_imports: list[str] = Field(default_factory=list)
    third_party_imports: list[str] = Field(default_factory=list)


class ModuleRelationship(BaseModel):
    """Directed internal import relationships for a source module."""

    module_name: str
    imports_internal: list[str] = Field(default_factory=list)
    imported_by: list[str] = Field(default_factory=list)
    covering_test_files: list[str] = Field(default_factory=list)


class RepositoryAnalysis(BaseModel):
    """Complete structured metadata output for a repository (repository_analysis.json)."""

    repo_path: Path
    commit_hash: str = Field(min_length=40, max_length=40)
    analyzed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    total_files_scanned: int
    source_roots: list[str] = Field(default_factory=list)
    dependencies: DependencySummary = Field(default_factory=DependencySummary)
    source_modules: list[SourceModuleInfo] = Field(default_factory=list)
    test_files: list[TestFileInfo] = Field(default_factory=list)
    module_relationships: list[ModuleRelationship] = Field(default_factory=list)
    summary_stats: dict[str, int] = Field(default_factory=dict)
