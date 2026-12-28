"""Python source parser built on the standard-library ``ast`` module.

Extracts symbols, imports, calls, inheritance and framework routes with exact
line ranges. Never executes the code being parsed.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ParsedSymbol:
    name: str
    qualified_name: str
    kind: str                 # module | class | function | method | route
    signature: str = ""
    docstring: str = ""
    start_line: int = 1
    end_line: int = 1
    parent: str | None = None  # qualified name of parent symbol


@dataclass
class ParsedImport:
    module: str                # dotted module as written ("" for relative-only)
    names: list[str] = field(default_factory=list)
    level: int = 0             # 0 = absolute, >0 = relative dots
    line: int = 1
    alias: str | None = None   # local binding (import x as y -> y)


@dataclass
class ParsedCall:
    name: str                  # called attribute/function name
    receiver: str | None = None  # local alias/object it is called on
    line: int = 1


@dataclass
class ParsedInheritance:
    base: str                  # base as written ("Store" or "models.Model")
    line: int = 1


@dataclass
class ParsedRoute:
    route: str
    line: int = 1
    target: str | None = None  # e.g. "views.task_list"
    method: str = ""


@dataclass
class ParseResult:
    language: str = "python"
    module_name: str = ""
    symbols: list[ParsedSymbol] = field(default_factory=list)
    imports: list[ParsedImport] = field(default_factory=list)
    calls: list[ParsedCall] = field(default_factory=list)
    inherits: list[ParsedInheritance] = field(default_factory=list)
    routes: list[ParsedRoute] = field(default_factory=list)
    docstring: str = ""
    framework: str = ""
    error: str = ""


def module_name_for(relative_path: str) -> str:
    """``taskline/services.py`` -> ``taskline.services`` (init-aware)."""
    path = relative_path.replace("\\", "/")
    for suffix in (".py", ".pyi"):
        if path.endswith(suffix):
            path = path[: -len(suffix)]
            break
    parts = [p for p in path.split("/") if p]
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    try:
        args = ast.unparse(node.args)
    except Exception:
        args = "..."
    returns = ""
    if node.returns is not None:
        try:
            returns = f" -> {ast.unparse(node.returns)}"
        except Exception:
            returns = ""
    prefix = "async " if isinstance(node, ast.AsyncFunctionDef) else ""
    return f"{prefix}({args}){returns}"


def _docstring(node) -> str:
    body = getattr(node, "body", None)
    if body and isinstance(body[0], ast.Expr) and isinstance(
        body[0].value, ast.Constant
    ) and isinstance(body[0].value.value, str):
        return body[0].value.value.strip()[:2000]
    return ""


def _base_text(base: ast.expr) -> str:
    if isinstance(base, ast.Name):
        return base.id
    if isinstance(base, ast.Attribute):
        return _base_text(base.value) + "." + base.attr
    if isinstance(base, ast.Subscript):
        return _base_text(base.value)
    try:
        return ast.unparse(base)
    except Exception:
        return ""


class _Collector(ast.NodeVisitor):
    def __init__(self, module_name: str, is_urls_file: bool):
        self.module_name = module_name
        self.is_urls_file = is_urls_file
        self.result = ParseResult(module_name=module_name)
        self._scope_stack: list[str] = []
        self._class_stack: list[str] = []

    # -- helpers ---------------------------------------------------------- #
    def _qual(self, name: str) -> str:
        # The scope stack already holds module-qualified names (they double as
        # parent keys), so the module prefix is only added at top level.
        if self._scope_stack:
            parts = self._scope_stack + [name]
        else:
            parts = ([self.module_name] if self.module_name else []) + [name]
        return ".".join(p for p in parts if p)

    def _enclosing(self) -> str | None:
        return self._scope_stack[-1] if self._scope_stack else None

    def _add_call(self, node: ast.Call) -> None:
        line = getattr(node, "lineno", 1)
        func = node.func
        if isinstance(func, ast.Name):
            self.result.calls.append(ParsedCall(name=func.id, receiver=None, line=line))
        elif isinstance(func, ast.Attribute):
            receiver = None
            value = func.value
            if isinstance(value, ast.Name):
                receiver = value.id
            elif isinstance(value, ast.Attribute):
                receiver = _base_text(value)
            self.result.calls.append(
                ParsedCall(name=func.attr, receiver=receiver, line=line)
            )

    def _add_route(self, node: ast.Call, framework: str) -> None:
        line = getattr(node, "lineno", 1)
        func = node.func
        fname = func.attr if isinstance(func, ast.Attribute) else (
            func.id if isinstance(func, ast.Name) else ""
        )
        if fname not in {"path", "re_path", "url", "route", "get", "post",
                         "put", "delete", "patch"}:
            return
        if not node.args:
            return
        first = node.args[0]
        if not (isinstance(first, ast.Constant) and isinstance(first.value, str)):
            return
        route = first.value
        target = None
        if len(node.args) > 1:
            try:
                target = ast.unparse(node.args[1])
            except Exception:
                target = None
        if fname in {"get", "post", "put", "delete", "patch"}:
            method = fname.upper()
        else:
            method = ""
        self.result.routes.append(
            ParsedRoute(route=route, line=line, target=target, method=method)
        )
        if framework:
            self.result.framework = framework

    # -- visitors --------------------------------------------------------- #
    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node)

    def _visit_function(self, node) -> None:
        line = getattr(node, "lineno", 1)
        end = getattr(node, "end_lineno", line) or line
        # Framework route decorators (Flask/FastAPI style).
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Call) and isinstance(
                decorator.func, ast.Attribute
            ):
                self._add_route(decorator, "Flask/FastAPI-style routes")
            elif isinstance(decorator, ast.Name) and decorator.id in {
                "route", "get", "post"
            }:
                pass
        is_method = bool(self._class_stack)
        kind = "method" if is_method else "function"
        qual = self._qual(node.name)
        self.result.symbols.append(
            ParsedSymbol(
                name=node.name,
                qualified_name=qual,
                kind=kind,
                signature=f"{node.name}{_signature(node)}",
                docstring=_docstring(node),
                start_line=line,
                end_line=end,
                parent=self._enclosing(),
            )
        )
        self._scope_stack.append(qual)
        if is_method:
            self._class_stack.append(qual)
        for child in ast.iter_child_nodes(node):
            self.visit(child)
        self._scope_stack.pop()
        if is_method and self._class_stack:
            self._class_stack.pop()

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        line = getattr(node, "lineno", 1)
        end = getattr(node, "end_lineno", line) or line
        qual = self._qual(node.name)
        try:
            bases = ", ".join(_base_text(b) for b in node.bases)
        except Exception:
            bases = ""
        for base in node.bases:
            text = _base_text(base)
            if text:
                self.result.inherits.append(
                    ParsedInheritance(base=text, line=line)
                )
        self.result.symbols.append(
            ParsedSymbol(
                name=node.name,
                qualified_name=qual,
                kind="class",
                signature=f"class {node.name}({bases})" if bases else f"class {node.name}",
                docstring=_docstring(node),
                start_line=line,
                end_line=end,
                parent=self._enclosing(),
            )
        )
        self._scope_stack.append(qual)
        self._class_stack.append(qual)
        for child in ast.iter_child_nodes(node):
            self.visit(child)
        self._scope_stack.pop()
        self._class_stack.pop()

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self.result.imports.append(
                ParsedImport(
                    module=alias.name,
                    names=[alias.asname or alias.name.split(".")[0]],
                    level=0,
                    line=node.lineno,
                    alias=alias.asname or alias.name.split(".")[0],
                )
            )

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        names = [a.name for a in node.names if a.name != "*"]
        star = any(a.name == "*" for a in node.names)
        self.result.imports.append(
            ParsedImport(
                module=node.module or "",
                names=names,
                level=node.level or 0,
                line=node.lineno,
                alias=None,
            )
        )
        if star:
            self.result.imports[-1].names = ["*"]

    def visit_Call(self, node: ast.Call) -> None:
        self._add_call(node)
        if self.is_urls_file and isinstance(node.func, ast.Name) and node.func.id in {
            "path", "re_path", "url"
        }:
            self._add_route(node, "Django")
        self.generic_visit(node)


def parse_python(relative_path: str, source: str) -> ParseResult:
    """Parse Python source into symbols, imports, calls and routes."""
    module_name = module_name_for(relative_path)
    is_urls = relative_path.replace("\\", "/").rsplit("/", 1)[-1] in {
        "urls.py", "urls.pyi", "urls.js"
    }
    result = ParseResult(module_name=module_name)
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        result.error = (
            f"SyntaxError on line {exc.lineno or '?'}: {(exc.msg or 'invalid syntax')[:200]}"
        )
        return result
    except ValueError as exc:
        result.error = f"Parse error: {str(exc)[:200]}"
        return result

    result.docstring = _docstring(tree) if isinstance(tree, ast.Module) else ""
    collector = _Collector(module_name, is_urls or "urlpatterns" in source)
    collector.visit(tree)
    result = collector.result
    result.docstring = ast.get_docstring(tree) or ""
    result.language = "python"

    # Module symbol spans the whole file.
    line_count = source.count("\n") + (1 if source and not source.endswith("\n") else 0)
    result.symbols.insert(
        0,
        ParsedSymbol(
            name=module_name.rsplit(".", 1)[-1] or module_name,
            qualified_name=module_name or relative_path,
            kind="module",
            signature="",
            docstring=result.docstring,
            start_line=1,
            end_line=max(1, line_count),
            parent=None,
        ),
    )
    if any(r.method for r in result.routes) or any(
        i.module.startswith("django") for i in result.imports
    ):
        result.framework = "Django"
    return result
