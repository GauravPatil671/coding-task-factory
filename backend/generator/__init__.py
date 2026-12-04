"""Task instruction generator package for producing self-contained instruction.md files."""

from backend.generator.instruction_generator import TaskInstructionGenerator
from backend.generator.models import ModuleContextSummary, TaskInstructionSpec

__all__ = [
    "ModuleContextSummary",
    "TaskInstructionGenerator",
    "TaskInstructionSpec",
]
