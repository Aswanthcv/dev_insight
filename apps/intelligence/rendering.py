"""Sanitised Markdown rendering for generated documents and chat answers."""
from __future__ import annotations

import html as html_lib
import re

import bleach
import markdown as md_lib
from markdown.extensions.toc import slugify as default_slugify

ALLOWED_TAGS = [
    "p", "br", "hr", "h1", "h2", "h3", "h4", "h5", "h6",
    "ul", "ol", "li", "dl", "dt", "dd",
    "pre", "code", "blockquote",
    "table", "thead", "tbody", "tr", "th", "td",
    "strong", "em", "b", "i", "u", "s", "del", "ins",
    "a", "span", "div", "sup", "sub",
    "abbr", "kbd", "samp", "var",
]
ALLOWED_ATTRIBUTES = {
    "a": ["href", "title"],
    "code": ["class"],
    "span": ["class"],
    "div": ["class"],
    "td": ["colspan", "rowspan", "align"],
    "th": ["colspan", "rowspan", "align"],
    "h1": ["id"], "h2": ["id"], "h3": ["id"],
    "h4": ["id"], "h5": ["id"], "h6": ["id"],
}
ALLOWED_PROTOCOLS = ["http", "https", "mailto"]

_TAG_RE = re.compile(r"<[^>]+>")


def _flatten_toc(tokens: list[dict], output: list[dict] | None = None) -> list[dict]:
    """Flatten Markdown toc tokens into an ordered, escaped outline."""
    if output is None:
        output = []
    for token in tokens:
        level = int(token.get("level") or 0)
        if 2 <= level <= 4:
            name = html_lib.unescape(
                _TAG_RE.sub("", str(token.get("name") or ""))
            ).strip()
            if name and token.get("id"):
                output.append(
                    {
                        "id": token["id"],
                        "name": name,
                        "level": level,
                    }
                )
        _flatten_toc(token.get("children") or [], output)
    return output


def render_document(text: str, id_prefix: str = "") -> tuple[str, list[dict]]:
    """Render Markdown, returning sanitised HTML and its heading outline.

    ``id_prefix`` keeps heading anchors unique when several generated
    documents are rendered on one page. Source content is untrusted.
    """
    if not text:
        return "", []
    prefix = id_prefix or ""
    config = {}
    if prefix:
        def prefixed_slugify(value: str, separator: str) -> str:
            return prefix + default_slugify(value, separator)

        config = {"slugify": prefixed_slugify}
    converter = md_lib.Markdown(
        extensions=["fenced_code", "tables", "nl2br", "sane_lists", "toc"],
        extension_configs={"toc": config},
        output_format="html5",
    )
    html = converter.convert(text)
    cleaned = bleach.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
    )
    return cleaned, _flatten_toc(getattr(converter, "toc_tokens", []) or [])


def render_markdown(text: str) -> str:
    """Convert Markdown to sanitised HTML (source content is untrusted)."""
    html, _toc = render_document(text)
    return html
