"""Parsers package: source parsers for supported languages."""
from __future__ import annotations

from .javascript_parser import TREE_SITTER_AVAILABLE, parse_javascript
from .python_parser import ParseResult, parse_python

__all__ = [
    "parse_source",
    "ParseResult",
    "TREE_SITTER_AVAILABLE",
    "parse_python",
    "parse_javascript",
]


def parse_source(relative_path: str, source: str) -> ParseResult | None:
    """Dispatch to the right parser; ``None`` for unsupported languages."""
    from apps.ingestion.services.languages import PARSER_SUPPORTED_LANGUAGES, classify

    decision = classify(relative_path, len(source.encode("utf-8", errors="replace")), 10**9)
    if decision.language == "python":
        return parse_python(relative_path, source)
    if decision.language in ("javascript", "typescript"):
        return parse_javascript(relative_path, source)
    return None
