"""AST and token-based Python source parser for extracting structure, docstrings, and comments."""

import ast
import io
import logging
from pathlib import Path
import tokenize

from backend.analyzer.models import (
    ClassInfo,
    CommentNote,
    FunctionInfo,
    ImportInfo,
    ParameterInfo,
    SourceModuleInfo,
    TestFileInfo,
)

logger = logging.getLogger("coding_task_factory.analyzer.ast")

COMMENT_TAGS = ("TODO", "FIXME", "NOTE", "HACK", "XXX", "WARNING")


def _safe_unparse(node: ast.AST | None) -> str | None:
    """Safely convert an AST node back to source text."""
    if node is None:
        return None
    try:
        return ast.unparse(node)
    except Exception:
        return None


def _extract_parameters(args: ast.arguments) -> list[ParameterInfo]:
    """Extract parameter names, annotations, defaults, and kinds from ast.arguments."""
    params: list[ParameterInfo] = []

    # Positional-only + regular positional/keyword args share defaults from the right
    positional = list(args.posonlyargs) + list(args.args)
    num_defaults = len(args.defaults)
    default_offset = len(positional) - num_defaults

    for idx, arg in enumerate(positional):
        kind = "positional_only" if idx < len(args.posonlyargs) else "positional_or_keyword"
        default_node = args.defaults[idx - default_offset] if idx >= default_offset else None
        params.append(
            ParameterInfo(
                name=arg.arg,
                annotation=_safe_unparse(arg.annotation),
                default=_safe_unparse(default_node),
                kind=kind,
            )
        )

    if args.vararg:
        params.append(
            ParameterInfo(
                name=f"*{args.vararg.arg}",
                annotation=_safe_unparse(args.vararg.annotation),
                kind="var_positional",
            )
        )

    for kwarg, default_node in zip(args.kwonlyargs, args.kw_defaults):
        params.append(
            ParameterInfo(
                name=kwarg.arg,
                annotation=_safe_unparse(kwarg.annotation),
                default=_safe_unparse(default_node),
                kind="keyword_only",
            )
        )

    if args.kwarg:
        params.append(
            ParameterInfo(
                name=f"**{args.kwarg.arg}",
                annotation=_safe_unparse(args.kwarg.annotation),
                kind="var_keyword",
            )
        )

    return params


def _extract_function(node: ast.FunctionDef | ast.AsyncFunctionDef) -> FunctionInfo:
    """Extract FunctionInfo from a function or method AST node."""
    return FunctionInfo(
        name=node.name,
        is_async=isinstance(node, ast.AsyncFunctionDef),
        parameters=_extract_parameters(node.args),
        return_annotation=_safe_unparse(node.returns),
        decorators=[d for d in (_safe_unparse(dec) for dec in node.decorator_list) if d],
        docstring=ast.get_docstring(node),
        lineno=node.lineno,
        end_lineno=node.end_lineno,
    )


def _resolve_relative_import(
    current_module: str,
    module: str | None,
    level: int,
    is_package: bool = False,
) -> str | None:
    """Resolve a relative import (e.g. `from .utils import X`) to a dotted module name."""
    if level == 0:
        return module
    parts = current_module.split(".")
    if is_package:
        # For __init__.py, level=1 refers to the package itself (e.g., `click`)
        drop_count = level - 1
    else:
        drop_count = level

    if drop_count > len(parts):
        return module
    base_parts = parts[: len(parts) - drop_count] if drop_count > 0 else list(parts)
    if module:
        base_parts.extend(module.split("."))
    return ".".join(base_parts) if base_parts else None


def _extract_imports(
    tree: ast.Module,
    current_module: str,
    is_package: bool = False,
) -> list[ImportInfo]:
    """Extract all import statements from a module AST."""
    imports: list[ImportInfo] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(
                    ImportInfo(
                        module=alias.name,
                        names=[alias.asname or alias.name],
                        level=0,
                        is_relative=False,
                        resolved_module=alias.name,
                    )
                )
        elif isinstance(node, ast.ImportFrom):
            resolved = _resolve_relative_import(
                current_module, node.module, node.level, is_package=is_package
            )
            imports.append(
                ImportInfo(
                    module=node.module,
                    names=[alias.name for alias in node.names],
                    level=node.level,
                    is_relative=node.level > 0,
                    resolved_module=resolved,
                )
            )
    return imports


def _extract_notable_comments(source_text: str, max_notes: int = 50) -> list[CommentNote]:
    """Extract tagged comments (TODO, FIXME, NOTE, etc.) using Python's tokenize module."""
    notes: list[CommentNote] = []
    try:
        tokens = tokenize.generate_tokens(io.StringIO(source_text).readline)
        for tok_type, tok_string, start, _, _ in tokens:
            if tok_type == tokenize.COMMENT:
                cleaned = tok_string.lstrip("#").strip()
                upper = cleaned.upper()
                for tag in COMMENT_TAGS:
                    if upper.startswith(tag) or f"{tag}:" in upper:
                        notes.append(CommentNote(lineno=start[0], tag=tag, text=cleaned[:200]))
                        break
            if len(notes) >= max_notes:
                break
    except (tokenize.TokenError, IndentationError):
        pass
    return notes


def parse_source_module(file_path: Path, relative_path: str, module_name: str) -> SourceModuleInfo:
    """Parse a Python source file and return structured SourceModuleInfo."""
    source_text = file_path.read_text(encoding="utf-8", errors="replace")
    line_count = len(source_text.splitlines())

    try:
        tree = ast.parse(source_text, filename=str(file_path))
    except SyntaxError as exc:
        logger.warning("SyntaxError parsing %s: %s", relative_path, exc)
        return SourceModuleInfo(
            module_name=module_name,
            relative_path=relative_path,
            line_count=line_count,
        )

    classes: list[ClassInfo] = []
    functions: list[FunctionInfo] = []

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = [
                _extract_function(item)
                for item in node.body
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            classes.append(
                ClassInfo(
                    name=node.name,
                    bases=[b for b in (_safe_unparse(base) for base in node.bases) if b],
                    decorators=[d for d in (_safe_unparse(dec) for dec in node.decorator_list) if d],
                    docstring=ast.get_docstring(node),
                    methods=methods,
                    lineno=node.lineno,
                    end_lineno=node.end_lineno,
                )
            )
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(_extract_function(node))

    is_package = file_path.name == "__init__.py"
    return SourceModuleInfo(
        module_name=module_name,
        relative_path=relative_path,
        line_count=line_count,
        docstring=ast.get_docstring(tree),
        imports=_extract_imports(tree, module_name, is_package=is_package),
        classes=classes,
        functions=functions,
        notable_comments=_extract_notable_comments(source_text),
    )


def parse_test_file(file_path: Path, relative_path: str) -> TestFileInfo:
    """Parse a pytest test file to extract test functions, classes, fixtures, and imports."""
    source_text = file_path.read_text(encoding="utf-8", errors="replace")
    line_count = len(source_text.splitlines())

    try:
        tree = ast.parse(source_text, filename=str(file_path))
    except SyntaxError as exc:
        logger.warning("SyntaxError parsing test file %s: %s", relative_path, exc)
        return TestFileInfo(relative_path=relative_path, line_count=line_count)

    test_functions: list[str] = []
    test_classes: list[str] = []
    fixtures: list[str] = []

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            dec_texts = [_safe_unparse(d) or "" for d in node.decorator_list]
            if any("fixture" in d for d in dec_texts):
                fixtures.append(node.name)
            elif node.name.startswith("test_"):
                test_functions.append(node.name)
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            test_classes.append(node.name)
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_"):
                    test_functions.append(f"{node.name}.{item.name}")

    imports = _extract_imports(tree, relative_path.replace("/", ".").removesuffix(".py"))
    imported_modules = sorted({imp.resolved_module for imp in imports if imp.resolved_module})

    return TestFileInfo(
        relative_path=relative_path,
        line_count=line_count,
        test_functions=test_functions,
        test_classes=test_classes,
        fixtures=fixtures,
        imported_modules=imported_modules,
    )
