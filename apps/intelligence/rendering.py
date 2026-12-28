"""Sanitised Markdown rendering for generated documents and chat answers."""
from __future__ import annotations

import bleach
import markdown as md_lib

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
}
ALLOWED_PROTOCOLS = ["http", "https", "mailto"]


def render_markdown(text: str) -> str:
    """Convert Markdown to sanitised HTML (source content is untrusted)."""
    if not text:
        return ""
    html = md_lib.markdown(
        text,
        extensions=["fenced_code", "tables", "nl2br", "sane_lists"],
        output_format="html5",
    )
    return bleach.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
    )
