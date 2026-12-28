"""Static sanity checks on the vanilla-JS modules (no build step to catch this).

The browser smoke pass found a real bug this suite could not see: `explorer.js`
called `currentProjectId()`, a helper only defined in `architecture.js`, so the
"Explain this file" citation links threw `ReferenceError` at runtime. These
checks fail the build when a module calls a helper that no module defines.
"""
from __future__ import annotations

import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

JS_DIR = Path(settings.BASE_DIR) / "static" / "js"

# Globals supplied by the browser or by live.js.
ALLOWED = {
    # keywords / statements
    "if", "for", "while", "switch", "catch", "return", "typeof", "function",
    "new", "delete", "void", "in", "of", "do", "else", "try", "throw",
    # browser globals
    "window", "document", "console", "fetch", "JSON", "Math", "Date", "Map",
    "Set", "Array", "Object", "String", "Number", "Boolean", "RegExp", "Error",
    "Promise", "URLSearchParams", "FormData", "Event", "NodeFilter",
    "encodeURIComponent", "decodeURIComponent", "encodeURI", "decodeURI",
    "parseInt", "parseFloat", "isNaN", "isFinite", "setTimeout",
    "clearTimeout", "setInterval", "clearInterval", "requestAnimationFrame",
    "confirm", "alert", "localStorage", "sessionStorage", "location",
    "history", "navigator", "performance", "crypto",
}

# Helpers defined once in live.js and reused by the page modules.
SHARED = {"DI", "DICitations"}

_DEF_RE = re.compile(
    r"\bfunction\s+([A-Za-z_$][\w$]*)\s*\(|"
    r"\b(?:var|let|const)\s+([A-Za-z_$][\w$]*)\s*=|"
    r"\b([A-Za-z_$][\w$]*)\s*=\s*function\b",
)
# A call site that is not a property access: `foo(` not preceded by `.` or a word char.
_CALL_RE = re.compile(r"(?<![.\w$])([A-Za-z_$][\w$]*)\s*\(")

# Comments and literals in ONE left-to-right pass. Splitting the passes breaks
# on `'http://…'`: stripping `//` first unbalances the quotes and swallows the
# rest of the file. At any given index the alternatives are tried in order, and
# a quote is always reached before the `//` that follows it inside the literal.
_STRIP_RE = re.compile(
    r"/\*.*?\*/"                      # block comment
    r"|//[^\n]*"                      # line comment
    r"|'(?:\\.|[^'\\])*'"             # single-quoted literal
    r"|\"(?:\\.|[^\"\\])*\""          # double-quoted literal
    r"|`(?:\\.|[^`\\])*`",            # template literal
    re.S,
)


def _strip(match: re.Match) -> str:
    text = match.group(0)
    return "" if text[:2] in ("/*", "//") else "''"


def _code_only(source: str) -> str:
    """Drop comments and string/template literals, keeping code structure."""
    return _STRIP_RE.sub(_strip, source)


class JavaScriptModuleTests(SimpleTestCase):
    def test_every_call_resolves_to_a_local_or_shared_helper(self):
        failures: list[str] = []

        files = sorted(JS_DIR.glob("*.js"))
        self.assertGreaterEqual(len(files), 5, "expected the vanilla JS modules")

        # Only live.js is loaded on every workspace page, so its definitions are
        # the only ones another module may rely on. A helper that lives in a page
        # module (architecture.js) but is called from another (explorer.js)
        # throws a ReferenceError in the browser — the bug this test exists to catch.
        shared = set(SHARED)
        live_defs = set()
        for match in _DEF_RE.finditer(
            _code_only((JS_DIR / "live.js").read_text(encoding="utf-8"))
        ):
            live_defs.add(next(g for g in match.groups() if g))
        shared |= live_defs

        per_file_defs: dict[str, set[str]] = {}
        for path in files:
            source = _code_only(path.read_text(encoding="utf-8"))
            names = set()
            for match in _DEF_RE.finditer(source):
                names.add(next(g for g in match.groups() if g))
            per_file_defs[path.name] = names

        for path in files:
            source = _code_only(path.read_text(encoding="utf-8"))
            local = per_file_defs[path.name]
            for call in _CALL_RE.findall(source):
                if call in ALLOWED or call in local or call in shared:
                    continue
                failures.append(f"{path.name}: unresolved call {call}()")

        self.assertEqual(
            failures, [],
            "JS modules call helpers that are not defined anywhere:\n"
            + "\n".join(failures),
        )

    def test_shared_project_id_helper_is_defined_in_live_js(self):
        live_js = (JS_DIR / "live.js").read_text(encoding="utf-8")
        self.assertIn("DI.projectId", live_js)
        # No module may keep a private duplicate that can drift out of sync.
        for path in JS_DIR.glob("*.js"):
            if path.name == "live.js":
                continue
            with self.subTest(module=path.name):
                self.assertNotIn(
                    "currentProjectId",
                    path.read_text(encoding="utf-8"),
                    "use DI.projectId() from live.js instead",
                )
