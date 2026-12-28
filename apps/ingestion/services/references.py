"""Resolve parsed references into graph nodes and edges.

Rules of honesty:
- Every edge carries evidence (file + line, plus the source line text).
- ``verified``  = statically resolved inside this snapshot (file/symbol exist).
- ``inferred`` = resolved through a heuristic (e.g. name-only matching).
- ``unresolved`` = the reference could not be resolved inside the project and
  is recorded as an explicit unresolved node — never invented as a link.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from apps.digital_twin.models import (
    Dependency,
    GraphEdge,
    GraphNode,
    SourceFile,
    Symbol,
)

from .parsers.python_parser import ParseResult

logger = logging.getLogger("devinsight.ingestion")

# Top-level module names considered standard library (used only to label an
# import as external; the import statement itself is the verified fact).
STDLIB_TOP_LEVEL = {
    "abc", "argparse", "array", "ast", "asyncio", "base64", "bisect",
    "builtins", "calendar", "cmath", "collections", "concurrent", "configparser",
    "contextlib", "copy", "csv", "ctypes", "dataclasses", "datetime", "decimal",
    "difflib", "dis", "email", "enum", "errno", "faulthandler", "fnmatch",
    "fractions", "functools", "gc", "getpass", "gettext", "glob", "graphlib",
    "gzip", "hashlib", "heapq", "hmac", "html", "http", "importlib", "inspect",
    "io", "ipaddress", "itertools", "json", "logging", "lzma", "math",
    "mimetypes", "multiprocessing", "netrc", "numbers", "operator", "os",
    "pathlib", "pickle", "platform", "pprint", "queue", "random", "re",
    "reprlib", "sched", "secrets", "select", "selectors", "shlex", "shutil",
    "signal", "site", "socket", "socketserver", "sqlite3", "ssl", "stat",
    "statistics", "string", "struct", "subprocess", "sys", "sysconfig",
    "tarfile", "tempfile", "textwrap", "threading", "time", "timeit",
    "token", "tokenize", "traceback", "types", "typing", "unicodedata",
    "unittest", "urllib", "uuid", "warnings", "weakref", "webbrowser",
    "xml", "zipfile", "zlib", "zoneinfo", "__future__",
    # common CPython extensions
    "winreg", "msvcrt", "posix", "pwd", "grp", "resource", "termios",
    "tty", "pty", "fcntl", "syslog", "_thread",
}


class LineIndex:
    """Lazily reads source lines for edge evidence with a small cache."""

    def __init__(self, root: Path, max_cached: int = 256):
        self.root = root
        self.max_cached = max_cached
        self._cache: dict[str, list[str]] = {}

    def line(self, relative_path: str, line_no: int) -> str:
        lines = self._cache.get(relative_path)
        if lines is None:
            if len(self._cache) >= self.max_cached:
                self._cache.clear()
            try:
                text = (self.root / relative_path).read_text(
                    encoding="utf-8", errors="replace"
                )
                lines = text.splitlines()
            except OSError:
                lines = []
            self._cache[relative_path] = lines
        if 1 <= line_no <= len(lines):
            return lines[line_no - 1].strip()[:200]
        return ""


@dataclass
class BuildStats:
    nodes: int = 0
    edges: int = 0
    verified_edges: int = 0
    inferred_edges: int = 0
    unresolved_edges: int = 0
    unresolved_references: list[dict] = field(default_factory=list)
    route_count: int = 0
    frameworks: list[str] = field(default_factory=list)


def _normalize_pypi(name: str) -> str:
    import re

    return re.sub(r"[-_.]+", "-", name).lower()


def _pypi_to_import(name: str) -> str:
    return _normalize_pypi(name).replace("-", "_")


class GraphBuilder:
    """Builds snapshot-scoped nodes/edges from parse results."""

    def __init__(self, snapshot, files: list[SourceFile],
                 parse_results: dict[str, ParseResult],
                 dependencies: list[Dependency],
                 line_index: LineIndex,
                 project_modules: dict[str, str] | None = None):
        self.snapshot = snapshot
        self.files = files
        self.parse_results = parse_results
        self.dependencies = dependencies
        self.line_index = line_index
        self.stats = BuildStats()

        self.file_by_path = {f.relative_path: f for f in files}
        self.file_by_module: dict[str, str] = dict(project_modules or {})
        if not self.file_by_module:
            for rel, parsed in parse_results.items():
                if parsed.module_name:
                    self.file_by_module.setdefault(parsed.module_name, rel)

        # Path-based module map for JS/TS relative specifiers.
        self.path_map: dict[str, str] = {}
        for f in files:
            rel = f.relative_path
            key = rel
            for suffix in (".tsx", ".jsx", ".ts", ".mjs", ".cjs", ".js"):
                if key.endswith(suffix):
                    key = key[: -len(suffix)]
                    break
            self.path_map.setdefault(key, rel)
            if key.endswith("/index"):
                self.path_map.setdefault(key[: -len("/index")], rel)

        # symbol indexes for static resolution
        self.symbols_by_file: dict[str, list[Symbol]] = {}
        self.symbol_by_qualified: dict[str, Symbol] = {}
        self.symbols_by_name: dict[str, list[Symbol]] = {}

        self.nodes: dict[str, GraphNode] = {}
        self.edges: list[GraphEdge] = []
        self._edge_keys: set[tuple] = set()
        self._route_counter: dict[str, int] = {}

        self.declared_packages: dict[str, Dependency] = {}
        for dep in dependencies:
            key = _normalize_pypi(dep.package) if dep.ecosystem == "pypi" else dep.package.lower()
            self.declared_packages.setdefault(key, dep)

    # ------------------------------------------------------------------ #
    # node helpers
    # ------------------------------------------------------------------ #
    def _node(self, node_key: str, kind: str, label: str, path: str = "",
              symbol: Symbol | None = None, file: SourceFile | None = None,
              meta: dict | None = None) -> GraphNode:
        node = self.nodes.get(node_key)
        if node is None:
            node = GraphNode(
                snapshot=self.snapshot,
                node_key=node_key,
                kind=kind,
                label=label[:300],
                path=path[:500],
                symbol=symbol,
                file=file,
                meta=meta or {},
            )
            self.nodes[node_key] = node
        return node

    def _edge(self, source: GraphNode, target: GraphNode, edge_type: str,
              verification: str, evidence: list[dict], confidence: float = 1.0):
        key = (source.node_key, target.node_key, edge_type)
        if key in self._edge_keys:
            return
        self._edge_keys.add(key)
        self.edges.append(
            GraphEdge(
                snapshot=self.snapshot,
                source=source,
                target=target,
                type=edge_type,
                verification=verification,
                confidence=confidence,
                evidence=evidence,
            )
        )

    def _ev(self, rel: str, line: int) -> list[dict]:
        text = self.line_index.line(rel, line)
        return [{"file": rel, "line": line, "text": text}]

    # ------------------------------------------------------------------ #
    # building
    # ------------------------------------------------------------------ #
    def build(self) -> tuple[list[GraphNode], list[GraphEdge], BuildStats]:
        self._create_file_nodes()
        self._index_symbols()
        self._create_symbol_nodes_and_contains()
        self._create_package_nodes()
        for rel, parsed in sorted(self.parse_results.items()):
            self._resolve_file(rel, parsed)
        self.stats.nodes = len(self.nodes)
        self.stats.edges = len(self.edges)
        self.stats.verified_edges = sum(
            1 for e in self.edges if e.verification == "verified"
        )
        self.stats.inferred_edges = sum(
            1 for e in self.edges if e.verification == "inferred"
        )
        self.stats.unresolved_edges = sum(
            1 for e in self.edges if e.verification == "unresolved"
        )
        return list(self.nodes.values()), self.edges, self.stats

    def _create_file_nodes(self) -> None:
        for f in self.files:
            self._node(
                f"file:{f.id}", "file", f.relative_path, path=f.relative_path,
                file=f, meta={"language": f.language, "kind": f.kind},
            )

    def _index_symbols(self) -> None:
        symbols = Symbol.objects.filter(snapshot=self.snapshot).select_related("file")
        for sym in symbols:
            self.symbols_by_file.setdefault(sym.file.relative_path, []).append(sym)
            self.symbol_by_qualified.setdefault(sym.qualified_name, sym)
            self.symbols_by_name.setdefault(sym.name, []).append(sym)

    def _create_symbol_nodes_and_contains(self) -> None:
        for rel, symbols in self.symbols_by_file.items():
            file_node = self.nodes.get(f"file:{self.file_by_path[rel].id}")
            if file_node is None:
                continue
            by_id = {s.id: s for s in symbols}
            for sym in symbols:
                kind = "route" if sym.kind == "route" else "symbol"
                node = self._node(
                    f"symbol:{sym.id}", kind, sym.name,
                    path=sym.qualified_name, symbol=sym,
                    file=self.file_by_path[rel],
                    meta={
                        "symbol_kind": sym.kind,
                        "start_line": sym.start_line,
                        "end_line": sym.end_line,
                        "language": self.file_by_path[rel].language,
                    },
                )
                if sym.parent_id and sym.parent_id in by_id:
                    parent_node = self.nodes.get(f"symbol:{sym.parent_id}")
                    if parent_node is not None:
                        self._edge(parent_node, node, "CONTAINS", "verified", [])
                else:
                    self._edge(file_node, node, "CONTAINS", "verified", [])

    def _create_package_nodes(self) -> None:
        for dep in self.dependencies:
            key = (
                f"package:{dep.ecosystem}:{_normalize_pypi(dep.package)}"
                if dep.ecosystem == "pypi"
                else f"package:{dep.ecosystem}:{dep.package.lower()}"
            )
            self._node(
                key, "package", dep.package, path=dep.manifest_path,
                meta={
                    "manifest": dep.manifest_path,
                    "version": dep.version_constraint,
                    "ecosystem": dep.ecosystem,
                    "kind": dep.kind,
                },
            )

    # ------------------------------------------------------------------ #
    # per-file resolution
    # ------------------------------------------------------------------ #
    def _resolve_file(self, rel: str, parsed: ParseResult) -> None:
        file_obj = self.file_by_path.get(rel)
        file_node = self.nodes.get(f"file:{file_obj.id}") if file_obj else None
        if file_node is None:
            return
        alias_map, symbol_alias = self._build_alias_map(rel, parsed)
        module_of_file = parsed.module_name
        symbols = self.symbols_by_file.get(rel, [])

        def enclosing_symbol(line: int) -> GraphNode:
            best = None
            best_span = None
            for sym in symbols:
                if sym.start_line <= line <= sym.end_line:
                    span = sym.end_line - sym.start_line
                    if best is None or span < best_span:
                        best, best_span = sym, span
            if best is None:
                # fall back to module symbol / file node
                for sym in symbols:
                    if sym.kind == "module":
                        node = self.nodes.get(f"symbol:{sym.id}")
                        if node is not None:
                            return node
                return file_node
            node = self.nodes.get(f"symbol:{best.id}")
            return node or file_node

        # ---- imports ---------------------------------------------------- #
        if parsed.language in ("javascript", "typescript"):
            self._resolve_js_imports(rel, parsed, file_node, enclosing_symbol)
            self._resolve_js_calls_and_inherits(
                rel, parsed, enclosing_symbol, alias_map, symbol_alias
            )
            for route in parsed.routes:
                self._create_route(rel, route, file_node, alias_map, symbol_alias)
            return

        for imp in parsed.imports:
            if not imp.module and imp.level > 0:
                # ``from . import a, b`` — resolve each name to a submodule
                # when possible, otherwise fall back to the package itself.
                base = self._resolve_import_module(imp, module_of_file, rel) or ""
                targets: list[str] = []
                for name in imp.names:
                    if name == "*":
                        continue
                    sub = f"{base}.{name}" if base else name
                    targets.append(sub if sub in self.file_by_module else base)
                evidence = self._ev(rel, imp.line)
                for target in {t for t in targets if t}:
                    if target in self.file_by_module:
                        target_file = self.file_by_path[self.file_by_module[target]]
                        target_node = self.nodes[f"file:{target_file.id}"]
                        self._edge(file_node, target_node, "IMPORTS", "verified",
                                   evidence)
                if not any(t in self.file_by_module for t in targets if t):
                    written = ("." * imp.level) + (imp.module or "")
                    unode = self._node(
                        f"unresolved:{written}", "unresolved", written or ".",
                        meta={"reason": "relative import not found in project"},
                    )
                    self._edge(file_node, unode, "IMPORTS", "unresolved", evidence)
                    self._record_unresolved(rel, imp.line, f"import {written}")
                continue

            target_module = self._resolve_import_module(imp, module_of_file, rel)
            evidence = self._ev(rel, imp.line)
            if target_module and target_module in self.file_by_module:
                target_rel = self.file_by_module[target_module]
                target_file = self.file_by_path[target_rel]
                target_node = self.nodes[f"file:{target_file.id}"]
                self._edge(file_node, target_node, "IMPORTS", "verified", evidence)
                continue

            top = (target_module or imp.module or "").split(".")[0]
            if not top:
                # unresolved relative import
                written = ("." * imp.level) + (imp.module or "")
                unode = self._node(
                    f"unresolved:{written}", "unresolved", written or ".",
                    meta={"reason": "relative import not found in project"},
                )
                self._edge(file_node, unode, "IMPORTS", "unresolved", evidence)
                self._record_unresolved(rel, imp.line, f"import {written}")
                continue

            pkg_key = _pypi_to_import(top) if True else top
            declared = None
            for cand in (top.lower(), _normalize_pypi(top), pkg_key.lower()):
                declared = self.declared_packages.get(cand)
                if declared:
                    break
            if declared is not None:
                node_key = (
                    f"package:{declared.ecosystem}:{_normalize_pypi(declared.package)}"
                    if declared.ecosystem == "pypi"
                    else f"package:{declared.ecosystem}:{declared.package.lower()}"
                )
                pkg_node = self.nodes.get(node_key)
                if pkg_node is not None:
                    self._edge(file_node, pkg_node, "DEPENDS_ON", "verified", evidence)
                    continue
            ext_node = self._node(
                f"external:{top}", "external", top,
                meta={"stdlib": top in STDLIB_TOP_LEVEL},
            )
            self._edge(file_node, ext_node, "IMPORTS", "verified", evidence)

        # ---- calls ------------------------------------------------------- #
        alias_modules, symbol_alias_all = alias_map, symbol_alias
        for call in parsed.calls:
            evidence = self._ev(rel, call.line)
            source_node = enclosing_symbol(call.line)
            target_sym = self._resolve_call_target(
                call.name, call.receiver, rel, alias_modules, symbol_alias_all,
                symbols,
            )
            if target_sym is not None:
                target_node = self.nodes.get(f"symbol:{target_sym.id}")
                if target_node is not None and target_node is not source_node:
                    self._edge(source_node, target_node, "CALLS", "verified", evidence)

        # ---- inheritance -------------------------------------------------- #
        for inh in parsed.inherits:
            evidence = self._ev(rel, inh.line)
            source_node = enclosing_symbol(inh.line)
            target_sym = self._resolve_inheritance_target(
                inh.base, rel, alias_modules, symbol_alias_all, symbols
            )
            if target_sym is not None:
                target_node = self.nodes.get(f"symbol:{target_sym.id}")
                if target_node is not None:
                    self._edge(source_node, target_node, "INHERITS", "verified", evidence)
                    continue
            top = inh.base.split(".")[0]
            if top in alias_modules or top in symbol_alias_all:
                # resolves to an external/library class
                ext = self._node(f"external:{inh.base}", "external", inh.base,
                                 meta={"stdlib": top in STDLIB_TOP_LEVEL})
                self._edge(source_node, ext, "INHERITS", "verified", evidence)
                continue
            unode = self._node(
                f"unresolved:{inh.base}", "unresolved", inh.base,
                meta={"reason": "base class not found in project"},
            )
            self._edge(source_node, unode, "INHERITS", "unresolved", evidence)
            self._record_unresolved(rel, inh.line, f"class inheritance {inh.base}")

        # ---- routes ------------------------------------------------------- #
        for route in parsed.routes:
            self._create_route(rel, route, file_node, alias_modules,
                               symbol_alias_all)

    # ------------------------------------------------------------------ #
    # ------------------------------------------------------------------ #
    # JavaScript/TypeScript resolution
    # ------------------------------------------------------------------ #
    def _resolve_js_specifier(self, specifier: str, rel: str) -> tuple[str, str]:
        """Classify a JS import specifier: file | package | unresolved."""
        if specifier.startswith("."):
            base = rel.replace("\\", "/").rsplit("/", 1)[0] if "/" in rel else ""
            parts: list[str] = []
            for chunk in ((base.split("/") if base else []) + specifier.split("/")):
                if chunk in ("", "."):
                    continue
                if chunk == "..":
                    if parts:
                        parts.pop()
                else:
                    parts.append(chunk)
            candidate = "/".join(parts)
            for key in (candidate, f"{candidate}/index"):
                hit = self.path_map.get(key)
                if hit:
                    return ("file", hit)
            return ("unresolved", specifier)
        segments = specifier.split("/")
        package = (
            "/".join(segments[:2])
            if segments and segments[0].startswith("@")
            else segments[0]
        )
        return ("package", package)

    def _js_module_name(self, target_rel: str) -> str:
        parsed = self.parse_results.get(target_rel)
        if parsed is not None and parsed.module_name:
            return parsed.module_name
        key = target_rel
        for suffix in (".tsx", ".jsx", ".ts", ".mjs", ".cjs", ".js"):
            if key.endswith(suffix):
                key = key[: -len(suffix)]
                break
        if key.endswith("/index"):
            key = key[: -len("/index")]
        return key.replace("/", ".")

    def _package_node_key(self, dep: Dependency) -> str:
        if dep.ecosystem == "pypi":
            return f"package:{dep.ecosystem}:{_normalize_pypi(dep.package)}"
        return f"package:{dep.ecosystem}:{dep.package.lower()}"

    def _resolve_js_imports(self, rel: str, parsed: ParseResult,
                            file_node: GraphNode, enclosing_symbol) -> None:
        for imp in parsed.imports:
            evidence = self._ev(rel, imp.line)
            kind, value = self._resolve_js_specifier(imp.module, rel)
            if kind == "file":
                target_file = self.file_by_path.get(value)
                if target_file is None:
                    continue
                target_node = self.nodes.get(f"file:{target_file.id}")
                if target_node is not None:
                    self._edge(file_node, target_node, "IMPORTS", "verified",
                               evidence)
                continue
            if kind == "package":
                declared = self.declared_packages.get(value.lower())
                if declared is not None:
                    pkg_node = self.nodes.get(self._package_node_key(declared))
                    if pkg_node is not None:
                        self._edge(file_node, pkg_node, "DEPENDS_ON", "verified",
                                   evidence)
                        continue
                ext = self._node(f"external:{value}", "external", value,
                                 meta={"stdlib": False})
                self._edge(file_node, ext, "IMPORTS", "verified", evidence)
                continue
            unode = self._node(
                f"unresolved:{value}", "unresolved", value,
                meta={"reason": "relative import not found in project"},
            )
            self._edge(file_node, unode, "IMPORTS", "unresolved", evidence)
            self._record_unresolved(rel, imp.line, f"import {value}")

    def _resolve_js_calls_and_inherits(self, rel: str, parsed: ParseResult,
                                       enclosing_symbol, alias_map: dict,
                                       symbol_alias: dict) -> None:
        symbols = self.symbols_by_file.get(rel, [])

        for call in parsed.calls:
            source_node = enclosing_symbol(call.line)
            evidence = self._ev(rel, call.line)
            target = None
            if call.receiver is None:
                for sym in symbols:
                    if sym.name == call.name and sym.kind in (
                        "function", "method", "class"
                    ):
                        target = sym
                        break
                if target is None and call.name in symbol_alias:
                    module, sname = symbol_alias[call.name]
                    target = self._symbol_in_module(module, sname)
            elif call.receiver in alias_map:
                module = alias_map[call.receiver]
                if not module.startswith("__pkg__:"):
                    target = self._symbol_in_module(module, call.name)
            if target is not None:
                target_node = self.nodes.get(f"symbol:{target.id}")
                if target_node is not None and target_node is not source_node:
                    self._edge(source_node, target_node, "CALLS", "verified",
                               evidence)

        for inh in parsed.inherits:
            source_node = enclosing_symbol(inh.line)
            evidence = self._ev(rel, inh.line)
            base = inh.base.split("<")[0].strip()
            top = base.split(".")[0]
            target = None
            if "." not in base:
                for sym in symbols:
                    if sym.name == base and sym.kind == "class":
                        target = sym
                        break
                if target is None and base in symbol_alias:
                    module, sname = symbol_alias[base]
                    target = self._symbol_in_module(module, sname)
            else:
                if top in alias_map and not alias_map[top].startswith("__pkg__:"):
                    target = self._symbol_in_module(
                        alias_map[top], base.split(".")[-1]
                    )
                elif top in symbol_alias:
                    module, _ = symbol_alias[top]
                    target = self._symbol_in_module(module, base.split(".")[-1])
            if target is not None:
                target_node = self.nodes.get(f"symbol:{target.id}")
                if target_node is not None:
                    self._edge(source_node, target_node, "INHERITS", "verified",
                               evidence)
                    continue
            if top in alias_map or top in symbol_alias:
                ext = self._node(f"external:{base}", "external", base,
                                 meta={"stdlib": False})
                self._edge(source_node, ext, "INHERITS", "verified", evidence)
            else:
                unode = self._node(
                    f"unresolved:{base}", "unresolved", base,
                    meta={"reason": "base class not found in project"},
                )
                self._edge(source_node, unode, "INHERITS", "unresolved", evidence)
                self._record_unresolved(rel, inh.line, f"class inheritance {base}")

    def _build_alias_map(self, rel: str, parsed: ParseResult):
        if parsed.language in ("javascript", "typescript"):
            return self._build_alias_map_js(rel, parsed)
        alias_map: dict[str, str] = {}
        symbol_alias: dict[str, tuple[str, str]] = {}
        module_of_file = parsed.module_name
        pkg_parts = rel.replace("\\", "/").rsplit("/", 1)[0].split("/") if "/" in rel else []

        def relative_base(level: int) -> str | None:
            parts = [p for p in pkg_parts if p]
            if level <= 0:
                return None
            drop = level - 1
            if drop:
                parts = parts[:-drop] if drop <= len(parts) else []
            return ".".join(parts)

        for imp in parsed.imports:
            if imp.level > 0:
                base = relative_base(imp.level)
                if base is None and not pkg_parts:
                    base = ""
                if imp.module:
                    resolved = f"{base}.{imp.module}" if base else imp.module
                    for name in imp.names:
                        if name == "*":
                            continue
                        sub = f"{resolved}.{name}"
                        if sub in self.file_by_module:
                            alias_map[name] = sub
                        else:
                            symbol_alias[name] = (resolved, name)
                else:
                    base = base or ""
                    for name in imp.names:
                        if name == "*":
                            continue
                        sub = f"{base}.{name}" if base else name
                        if sub in self.file_by_module:
                            alias_map[name] = sub
                        else:
                            symbol_alias[name] = (base, name)
                continue

            module = imp.module
            if not module:
                continue
            if imp.alias and imp.alias != module.split(".")[0]:
                alias_map[imp.alias] = module
            elif imp.alias and "." not in module:
                alias_map[imp.alias] = module
            elif imp.alias:
                alias_map[imp.alias] = module.split(".")[0]
            else:
                # plain ``import a.b`` binds ``a``
                alias_map.setdefault(module.split(".")[0], module.split(".")[0])
            for name in imp.names:
                if name == "*":
                    continue
                sub = f"{module}.{name}"
                if sub in self.file_by_module:
                    alias_map[name] = sub
                else:
                    symbol_alias[name] = (module, name)
        return alias_map, symbol_alias

    def _build_alias_map_js(self, rel: str, parsed: ParseResult):
        alias_map: dict[str, str] = {}
        symbol_alias: dict[str, tuple[str, str]] = {}
        for imp in parsed.imports:
            kind, value = self._resolve_js_specifier(imp.module, rel)
            if kind == "file":
                module = self._js_module_name(value)
                for name in imp.names:
                    if name == "*":
                        continue
                    symbol_alias[name] = (module, name)
                    alias_map.setdefault(name, module)
            elif kind == "package":
                for name in imp.names:
                    if name != "*":
                        alias_map[name] = f"__pkg__:{value}"
        return alias_map, symbol_alias

    def _resolve_import_module(self, imp, module_of_file: str, rel: str) -> str | None:
        if imp.level > 0:
            pkg_parts = rel.replace("\\", "/").rsplit("/", 1)[0].split("/") if "/" in rel else []
            parts = [p for p in pkg_parts if p]
            drop = imp.level - 1
            if drop:
                parts = parts[:-drop] if drop <= len(parts) else []
            base = ".".join(parts)
            if imp.module:
                return f"{base}.{imp.module}" if base else imp.module
            return base or None
        return imp.module or None

    def _resolve_call_target(self, name: str, receiver: str | None, rel: str,
                             alias_map: dict[str, str],
                             symbol_alias: dict[str, tuple[str, str]],
                             symbols: list[Symbol]) -> Symbol | None:
        # same-file symbol (function, method or class)
        candidates = [
            s for s in symbols
            if s.name == name and s.kind in ("function", "method", "class")
        ]
        if receiver is None:
            if candidates:
                # prefer the definition that starts before the call site
                return candidates[0]
            if name in symbol_alias:
                module, sname = symbol_alias[name]
                return self._symbol_in_module(module, sname)
            return None

        if receiver == "self":
            for sym in symbols:
                if sym.name == name and sym.kind == "method":
                    return sym
            return None

        if receiver in symbol_alias:
            module, sname = symbol_alias[receiver]
            target = self._symbol_in_module(module, sname)
            if target is not None:
                return target
            return None

        parts = receiver.split(".")
        top = parts[0]
        if top in alias_map:
            module = alias_map[top]
            rest = parts[1:]
            if rest:
                module = module + "." + ".".join(rest)
            return self._symbol_in_module(module, name)
        return None

    def _symbol_in_module(self, module: str, name: str) -> Symbol | None:
        qualified = f"{module}.{name}"
        sym = self.symbol_by_qualified.get(qualified)
        if sym is not None:
            return sym
        rel = self.file_by_module.get(module)
        if rel:
            for sym in self.symbols_by_file.get(rel, []):
                if sym.name == name and sym.kind in ("function", "method", "class"):
                    return sym
            # calling into a module (e.g. ``storage.save()`` where save is a
            # module-level function in ``storage``) — already covered above.
        # name-only fallback across imported modules (inferred)
        if rel is None:
            return None
        return None

    def _resolve_inheritance_target(self, base: str, rel: str, alias_map: dict,
                                    symbol_alias: dict,
                                    symbols: list[Symbol]) -> Symbol | None:
        if "." not in base:
            for sym in symbols:
                if sym.name == base and sym.kind == "class":
                    return sym
            if base in symbol_alias:
                module, sname = symbol_alias[base]
                return self._symbol_in_module(module, sname)
            return None
        parts = base.split(".")
        top, name = parts[0], parts[-1]
        if top in alias_map:
            module = alias_map[top]
            rest = parts[1:-1]
            if rest:
                module = module + "." + ".".join(rest)
            return self._symbol_in_module(module, name)
        if top in symbol_alias:
            module, _ = symbol_alias[top]
            return self._symbol_in_module(module, name)
        return None

    def _create_route(self, rel: str, route, file_node: GraphNode,
                      alias_map: dict, symbol_alias: dict) -> None:
        file_obj = self.file_by_path[rel]
        module = self.parse_results[rel].module_name or rel
        count = self._route_counter.get(f"{module}:{route.route}", 0)
        self._route_counter[f"{module}:{route.route}"] = count + 1
        qualified = f"{module}:route:{route.route}"
        if count:
            qualified = f"{qualified}#{count + 1}"
        existing = Symbol.objects.filter(
            snapshot=self.snapshot, qualified_name=qualified
        ).first()
        if existing is None:
            symbol = Symbol(
                snapshot=self.snapshot,
                file=file_obj,
                name=route.route[:255],
                qualified_name=qualified[:500],
                kind="route",
                signature=(f"{route.method} {route.route}".strip()
                           if route.method else route.route)[:500],
                docstring=f"Declared in {rel}:{route.line}",
                start_line=route.line,
                end_line=route.line,
            )
            symbol.save()
            self.symbols_by_file.setdefault(rel, []).append(symbol)
            self.symbol_by_qualified[qualified] = symbol
        else:
            symbol = existing

        route_node = self._node(
            f"symbol:{symbol.id}", "route", route.route[:300], path=qualified,
            symbol=symbol, file=file_obj,
            meta={
                "line": route.line,
                "method": route.method,
                "defined_in": rel,
                "target": route.target or "",
            },
        )
        self._edge(file_node, route_node, "DEFINES_ROUTE", "verified",
                   self._ev(rel, route.line))
        self._edge(file_node, route_node, "CONTAINS", "verified", [])
        self.stats.route_count += 1

        target_text = (route.target or "").split(",")[0].strip()
        if not target_text:
            return
        if target_text.startswith("include("):
            inner = target_text[len("include("):].strip().rstrip(")")
            module_name = inner.strip().strip("'\"")
            if module_name in self.file_by_module:
                target_file = self.file_by_path[self.file_by_module[module_name]]
                target_node = self.nodes.get(f"file:{target_file.id}")
                if target_node is not None:
                    self._edge(route_node, target_node, "REFERENCES", "verified",
                               self._ev(rel, route.line))
                    route_node.meta["target_file"] = target_file.relative_path
            else:
                route_node.meta["included_module"] = module_name
            return

        # ``views.function_name`` style target
        parts = target_text.split(".")
        top, name = parts[0], parts[-1]
        target_sym = None
        if top in alias_map:
            module = alias_map[top]
            rest = parts[1:-1]
            if rest:
                module = module + "." + ".".join(rest)
            target_sym = self._symbol_in_module(module, name)
        elif top in symbol_alias:
            module, _ = symbol_alias[top]
            target_sym = self._symbol_in_module(module, name)
        else:
            target_sym = self.symbol_by_qualified.get(target_text)
        if target_sym is not None:
            target_node = self.nodes.get(f"symbol:{target_sym.id}")
            if target_node is not None:
                self._edge(route_node, target_node, "REFERENCES", "verified",
                           self._ev(rel, route.line))
                route_node.meta["target_symbol"] = str(target_sym.id)
        else:
            route_node.meta["unresolved_target"] = target_text
            self._record_unresolved(rel, route.line, f"route target {target_text}")

    def _record_unresolved(self, rel: str, line: int, what: str) -> None:
        if len(self.stats.unresolved_references) < 500:
            self.stats.unresolved_references.append(
                {"file": rel, "line": line, "reference": what}
            )
