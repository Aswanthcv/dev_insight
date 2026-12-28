"""JavaScript/TypeScript parser built on Tree-sitter.

Extracts functions, classes, methods, imports/requires, calls and exports
with exact line ranges. Falls back to a conservative lexical scanner when the
Tree-sitter grammar is unavailable (the limitation is recorded on the
snapshot).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .python_parser import (
    ParseResult,
    ParsedCall,
    ParsedImport,
    ParsedInheritance,
    ParsedSymbol,
)

try:
    from tree_sitter import Language, Parser
    import tree_sitter_javascript as _ts_js

    _JS_LANGUAGE = Language(_ts_js.language())
    TREE_SITTER_AVAILABLE = True
except Exception:  # pragma: no cover - environment dependent
    _JS_LANGUAGE = None
    TREE_SITTER_AVAILABLE = False


@dataclass
class _Ctx:
    scope: list[str] = field(default_factory=list)
    classes: list[str] = field(default_factory=list)
    prefix: str = ""

    def qual(self, name: str) -> str:
        # Scope entries are already module-qualified (they double as parent
        # keys), so the prefix is only added at top level.
        if self.scope:
            parts = self.scope + [name]
        else:
            parts = ([self.prefix] if self.prefix else []) + [name]
        return ".".join(p for p in parts if p)


def _line(point) -> int:
    try:
        return point[0] + 1
    except (TypeError, IndexError):
        return getattr(point, "row", 0) + 1


def _field(node, name: str):
    getter = getattr(node, "child_by_field_name", None)
    if getter is None:
        return None
    try:
        return getter(name)
    except Exception:
        return None


def _text(node, source: bytes) -> str:
    return source[node.start_byte:node.end_byte].decode("utf-8", errors="replace")


def _module_name_for(relative_path: str) -> str:
    path = relative_path.replace("\\", "/")
    for suffix in (".tsx", ".jsx", ".ts", ".mjs", ".cjs", ".js"):
        if path.endswith(suffix):
            path = path[: -len(suffix)]
            break
    if path.endswith("/index"):
        path = path[: -len("/index")]
    return ".".join(p for p in path.split("/") if p)


def _walk(node, source: bytes, result: ParseResult, ctx: _Ctx) -> None:
    kind = node.type
    start = _line(node.start_point)
    end = _line(node.end_point)

    if kind in ("function_declaration", "generator_function_declaration"):
        name = _field(node, "name")
        if name is not None:
            _add_function(node, _text(name, source), start, end, source, result, ctx)
            return

    if kind == "class_declaration":
        name = _field(node, "name")
        if name is not None:
            _add_class(node, _text(name, source), start, end, source, result, ctx)
            return

    if kind == "method_definition":
        key = _field(node, "key")
        if key is not None:
            name = _text(key, source)
            qual = ctx.qual(name)
            result.symbols.append(
                ParsedSymbol(
                    name=name,
                    qualified_name=qual,
                    kind="method",
                    signature=f"{name}(...)",
                    start_line=start,
                    end_line=end,
                    parent=ctx.scope[-1] if ctx.scope else None,
                )
            )
            ctx.scope.append(qual)
            for child in node.children:
                _walk(child, source, result, ctx)
            ctx.scope.pop()
            return

    if kind == "lexical_declaration":
        handled = False
        for declarator in node.children:
            if declarator.type != "variable_declarator":
                continue
            name = _field(declarator, "name")
            value = _field(declarator, "value")
            if name is None or value is None:
                continue
            if value.type not in ("arrow_function", "function", "function_expression"):
                continue
            handled = True
            _add_function(
                declarator,
                _text(name, source),
                _line(declarator.start_point),
                _line(declarator.end_point),
                source,
                result,
                ctx,
            )
        if handled:
            return

    if kind == "import_statement":
        source_node = _field(node, "source")
        module = _text(source_node, source).strip("'\"") if source_node else ""
        names: list[str] = []
        for child in node.children:
            if child.type == "import_specifier":
                inner = _field(child, "name") or (child.children[0] if child.children else None)
                if inner is not None:
                    names.append(_text(inner, source))
            elif child.type == "namespace_import":
                names.append("*")
            elif child.type == "import_default_specifier":
                inner = _field(child, "name")
                if inner is not None:
                    names.append(_text(inner, source))
        if module:
            result.imports.append(
                ParsedImport(module=module, names=names or ["*"], line=start)
            )

    if kind == "call_expression":
        func = _field(node, "function")
        args = _field(node, "arguments")
        if func is not None and func.type == "identifier":
            name = _text(func, source)
            if name == "require" and args is not None:
                literals = [c for c in args.children if c.type == "string"]
                if literals:
                    module = _text(literals[0], source).strip("'\"")
                    result.imports.append(
                        ParsedImport(module=module, names=["*"], line=start)
                    )
                else:
                    result.calls.append(
                        ParsedCall(name=name, receiver=None, line=start)
                    )
            else:
                result.calls.append(ParsedCall(name=name, receiver=None, line=start))
        elif func is not None and func.type == "member_expression":
            obj = _field(func, "object")
            prop = _field(func, "property")
            if prop is not None:
                receiver = _text(obj, source) if obj is not None else None
                if receiver is not None and receiver.count(".") > 2:
                    receiver = receiver.split(".")[0]
                result.calls.append(
                    ParsedCall(name=_text(prop, source), receiver=receiver, line=start)
                )

    if kind == "extends_clause":
        for child in node.children:
            if child.type in ("identifier", "member_expression", "generic_type",
                              "call_expression"):
                result.inherits.append(
                    ParsedInheritance(base=_text(child, source), line=start)
                )

    for child in node.children:
        _walk(child, source, result, ctx)


def _add_function(node, name: str, start: int, end: int, source: bytes,
                  result: ParseResult, ctx: _Ctx) -> None:
    qual = ctx.qual(name)
    result.symbols.append(
        ParsedSymbol(
            name=name,
            qualified_name=qual,
            kind="method" if ctx.classes else "function",
            signature=f"{name}(...)",
            start_line=start,
            end_line=end,
            parent=ctx.scope[-1] if ctx.scope else None,
        )
    )
    ctx.scope.append(qual)
    for child in node.children:
        _walk(child, source, result, ctx)
    ctx.scope.pop()


def _add_class(node, name: str, start: int, end: int, source: bytes,
               result: ParseResult, ctx: _Ctx) -> None:
    qual = ctx.qual(name)
    result.symbols.append(
        ParsedSymbol(
            name=name,
            qualified_name=qual,
            kind="class",
            signature=f"class {name}",
            start_line=start,
            end_line=end,
            parent=ctx.scope[-1] if ctx.scope else None,
        )
    )
    ctx.scope.append(qual)
    ctx.classes.append(qual)
    for child in node.children:
        _walk(child, source, result, ctx)
    ctx.scope.pop()
    ctx.classes.pop()


def parse_javascript(relative_path: str, source: str) -> ParseResult:
    """Parse JavaScript/TypeScript source with Tree-sitter."""
    language = (
        "javascript"
        if relative_path.endswith((".js", ".jsx", ".mjs", ".cjs"))
        else "typescript"
    )
    result = ParseResult(language=language, module_name=_module_name_for(relative_path))

    if not TREE_SITTER_AVAILABLE:
        result.error = "Tree-sitter unavailable; lexical fallback used."
        return _lexical_fallback(relative_path, source, result)

    raw = source.encode("utf-8", errors="replace")
    parser = Parser(_JS_LANGUAGE)
    tree = parser.parse(raw)
    ctx = _Ctx(prefix=result.module_name)
    try:
        _walk(tree.root_node, raw, result, ctx)
    except Exception as exc:  # pragma: no cover - defensive
        result.error = f"Tree-sitter walk failed: {str(exc)[:200]}"
        return _lexical_fallback(relative_path, source, result)

    if tree.root_node.has_error:
        result.error = "File contains syntax errors; parsed best effort."

    line_count = source.count("\n") + (1 if source and not source.endswith("\n") else 0)
    result.symbols.insert(
        0,
        ParsedSymbol(
            name=result.module_name.rsplit(".", 1)[-1] or relative_path,
            qualified_name=result.module_name or relative_path,
            kind="module",
            start_line=1,
            end_line=max(1, line_count),
            parent=None,
        ),
    )
    return result


def _lexical_fallback(relative_path: str, source: str,
                      result: ParseResult) -> ParseResult:
    """Conservative keyword scanner used only when Tree-sitter is missing."""
    patterns = [
        (re.compile(
            r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)"
        ), "function"),
        (re.compile(r"^\s*(?:export\s+)?class\s+([A-Za-z_$][\w$]*)"), "class"),
        (re.compile(
            r"^\s*(?:export\s+)?const\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\("
        ), "function"),
    ]
    import_re = re.compile(
        r"""^\s*(?:import\s+.*?from\s+|const\s+.*?=\s*require\()['"]([^'"]+)['"]"""
    )
    for idx, line in enumerate(source.splitlines(), start=1):
        for pattern, kind in patterns:
            match = pattern.match(line)
            if match:
                name = match.group(1)
                result.symbols.append(
                    ParsedSymbol(
                        name=name,
                        qualified_name=".".join(
                            p for p in [result.module_name, name] if p
                        ),
                        kind="class" if kind == "class" else "function",
                        signature=f"{name}(...)",
                        start_line=idx,
                        end_line=idx,
                        parent=None,
                    )
                )
                break
        import_match = import_re.match(line)
        if import_match:
            result.imports.append(
                ParsedImport(
                    module=import_match.group(1), names=["*"], line=idx
                )
            )
    if not result.error:
        result.error = "Lexical fallback parser (Tree-sitter unavailable)."
    return result
