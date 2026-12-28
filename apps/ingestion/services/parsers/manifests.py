"""Dependency manifest parsing (requirements.txt, pyproject.toml, package.json).

Only declared dependencies are recorded — nothing is installed or executed.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

REQ_LINE = re.compile(
    r"^\s*([A-Za-z0-9][A-Za-z0-9_.+-]*)\s*(\[[^\]]*\])?\s*([^\s;#]*)"
)
SETUP_RE = re.compile(
    r"install_requires\s*=\s*(\[[^\]]*\]|\([^)]*\))", re.DOTALL
)
QUOTED_RE = re.compile(r"""["']([A-Za-z0-9][A-Za-z0-9_.+-]*)\s*([^"']*)["']""")


@dataclass
class ParsedDependency:
    package: str
    version_constraint: str = ""
    ecosystem: str = "other"
    kind: str = "runtime"


def _normalize_pypi(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_requirements_txt(relative_path: str, text: str) -> list[ParsedDependency]:
    lower = relative_path.lower()
    kind = "dev" if any(t in lower for t in ("dev", "test", "lint")) else "runtime"
    deps: list[ParsedDependency] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "-")):
            continue
        if stripped.startswith(("http://", "https://", "git+", "file:")):
            match = QUOTED_RE.search(stripped)
            if match:
                deps.append(
                    ParsedDependency(
                        package=_normalize_pypi(match.group(1)),
                        version_constraint=stripped[:120],
                        ecosystem="pypi",
                        kind=kind,
                    )
                )
            continue
        match = REQ_LINE.match(stripped)
        if match:
            name = match.group(1)
            constraint = (match.group(3) or "").strip()
            deps.append(
                ParsedDependency(
                    package=_normalize_pypi(name),
                    version_constraint=constraint[:120],
                    ecosystem="pypi",
                    kind=kind,
                )
            )
    return deps


def parse_pyproject_toml(relative_path: str, text: str) -> list[ParsedDependency]:
    try:
        import tomllib
    except ModuleNotFoundError:  # pragma: no cover
        return []
    try:
        data = tomllib.loads(text)
    except Exception:
        return []
    deps: list[ParsedDependency] = []

    def add_pypi(raw: str, kind: str) -> None:
        match = REQ_LINE.match(raw.strip())
        if match:
            deps.append(
                ParsedDependency(
                    package=_normalize_pypi(match.group(1)),
                    version_constraint=(match.group(3) or "").strip()[:120],
                    ecosystem="pypi",
                    kind=kind,
                )
            )

    project = data.get("project", {}) or {}
    for raw in project.get("dependencies", []) or []:
        add_pypi(raw, "runtime")
    for group, raws in (project.get("optional-dependencies") or {}).items():
        g = "dev" if any(t in group.lower() for t in ("dev", "test")) else "runtime"
        for raw in raws or []:
            add_pypi(raw, g)

    poetry = data.get("tool", {}).get("poetry", {}) or {}
    for name, spec in (poetry.get("dependencies") or {}).items():
        if name.lower() == "python":
            continue
        version = spec if isinstance(spec, str) else (spec or {}).get("version", "")
        deps.append(
            ParsedDependency(
                package=_normalize_pypi(name),
                version_constraint=str(version)[:120],
                ecosystem="pypi",
                kind="runtime",
            )
        )
    for group_name, block in (poetry.get("group") or {}).items():
        g = "dev" if any(t in group_name.lower() for t in ("dev", "test")) else "runtime"
        for name, spec in (block.get("dependencies") or {}).items():
            version = spec if isinstance(spec, str) else (spec or {}).get("version", "")
            deps.append(
                ParsedDependency(
                    package=_normalize_pypi(name),
                    version_constraint=str(version)[:120],
                    ecosystem="pypi",
                    kind=g,
                )
            )
    return deps


def parse_setup_py(relative_path: str, text: str) -> list[ParsedDependency]:
    match = SETUP_RE.search(text)
    if not match:
        return []
    deps: list[ParsedDependency] = []
    for raw in QUOTED_RE.findall(match.group(1)):
        package = _normalize_pypi(raw[0])
        if package:
            deps.append(
                ParsedDependency(
                    package=package,
                    version_constraint=(raw[1] or "").strip()[:120],
                    ecosystem="pypi",
                    kind="runtime",
                )
            )
    return deps


def parse_package_json(relative_path: str, text: str) -> list[ParsedDependency]:
    try:
        data = json.loads(text)
    except Exception:
        return []
    if not isinstance(data, dict):
        return []
    deps: list[ParsedDependency] = []
    mapping = [
        ("dependencies", "runtime"),
        ("devDependencies", "dev"),
        ("peerDependencies", "peer"),
        ("optionalDependencies", "runtime"),
    ]
    for key, kind in mapping:
        for name, spec in (data.get(key) or {}).items():
            deps.append(
                ParsedDependency(
                    package=name,
                    version_constraint=str(spec)[:120],
                    ecosystem="npm",
                    kind=kind,
                )
            )
    return deps


def parse_manifest(relative_path: str, text: str) -> list[ParsedDependency]:
    name = Path(relative_path).name.lower()
    if name.startswith("requirements") and name.endswith(".txt"):
        return parse_requirements_txt(relative_path, text)
    if name == "pyproject.toml":
        return parse_pyproject_toml(relative_path, text)
    if name == "setup.py":
        return parse_setup_py(relative_path, text)
    if name == "package.json":
        return parse_package_json(relative_path, text)
    if name == "setup.cfg":
        # Only the [options] install_requires block, best effort.
        return parse_requirements_txt(relative_path, text)
    return []
