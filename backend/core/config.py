"""Configuration management for the Coding Task Factory."""

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class RepositoryConfig(BaseModel):
    """Settings controlling Git repository inspection and isolation."""

    default_ref: str = Field(
        default="8.1.8",
        description="Default Git tag, branch, or commit hash to check out.",
    )
    workspace_root: Path = Field(
        default=Path("output/workspaces"),
        description="Directory where isolated repository copies are created.",
    )
    baseline_log_dir: Path = Field(
        default=Path("output/logs"),
        description="Directory where baseline test logs are saved.",
    )
    report_dir: Path = Field(
        default=Path("output/reports"),
        description="Directory where structured JSON and markdown reports are saved.",
    )
    command_timeout_seconds: int = Field(
        default=300,
        ge=10,
        description="Maximum seconds to wait for a single subprocess command.",
    )


class FactorySettings(BaseSettings):
    """Top-level application settings loaded from config YAML and environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="CTF_",
        env_nested_delimiter="__",
        extra="ignore",
    )

    project_root: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parents[2],
        description="Root directory of the coding-task-factory project.",
    )
    repository: RepositoryConfig = Field(default_factory=RepositoryConfig)

    def resolve_path(self, path: Path) -> Path:
        """Resolve relative paths against project_root."""
        return path if path.is_absolute() else (self.project_root / path).resolve()


def load_settings(config_path: Path | None = None) -> FactorySettings:
    """Load FactorySettings from an optional YAML file, falling back to defaults."""
    project_root = Path(__file__).resolve().parents[2]
    target_config = config_path or (project_root / "config" / "default.yaml")

    yaml_data: dict[str, Any] = {}
    if target_config.exists():
        raw = yaml.safe_load(target_config.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            yaml_data = raw

    repo_section = yaml_data.get("repository", {})
    return FactorySettings(
        project_root=project_root,
        repository=RepositoryConfig(**repo_section) if repo_section else RepositoryConfig(),
    )
