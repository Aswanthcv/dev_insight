"""Documentation Agent — grounded project/module/symbol/API documentation.

Every statement in the deterministic output comes from parsed rows in the
snapshot; with a provider configured the LLM drafts prose over the same
evidence and its citations are validated against retrieved chunks.
"""
from __future__ import annotations

import logging

from django.conf import settings
from django.db.models import Count

from apps.digital_twin.models import (
    CodeChunk,
    Dependency,
    GraphEdge,
    GraphNode,
    SourceFile,
    Symbol,
)

from ..citations import validate_source_refs
from ..retrieval import RetrievedChunk
from .base import (
    CHUNK_CITE_RE,
    UNTRUSTED_WRAPPER,
    AgentContext,
    AgentResult,
    BaseAgent,
)

logger = logging.getLogger("devinsight.intelligence")


class DocumentationAgent(BaseAgent):
    name = "documentation"
    task_type = "documentation"
    instructions = (
        "Generate repository documentation strictly from the provided "
        "structural facts and evidence. Never invent endpoints, parameters, "
        "response schemas or behaviour that is not visible in the evidence."
    )

    # ------------------------------------------------------------------ #
    def execute(self, ctx: AgentContext) -> AgentResult:
        scope = (ctx.params.get("scope") or "project").strip()
        target = (ctx.params.get("target") or "").strip()
        snapshot = ctx.snapshot

        facts_block = ""
        if scope == "file":
            markdown, refs, summary, limitations = self._file_doc(ctx, target)
        elif scope == "symbol":
            markdown, refs, summary, limitations = self._symbol_doc(ctx, target)
        elif scope == "api":
            markdown, refs, summary, limitations = self._api_doc(ctx)
        else:
            scope = "project"
            markdown, refs, summary, limitations, facts_block = self._project_doc(ctx)

        valid_refs, invalid_refs = validate_source_refs(snapshot, refs)
        if invalid_refs:
            limitations.append(
                f"{len(invalid_refs)} reference(s) failed validation and were "
                "dropped."
            )

        # Optional LLM expansion over retrieved evidence. The structural
        # skeleton is always deterministic; only a successful LLM draft
        # flips the document to LLM-assisted.
        deterministic = True
        chunk_citations: list[dict] = []
        if not ctx.deterministic:
            chunks, notes = self._documentation_evidence(
                ctx, scope, target, summary
            )
            limitations.extend(notes)
            if chunks:
                try:
                    drafted = self._llm_draft(ctx, scope, target, markdown, chunks)
                except Exception as exc:
                    limitations.append(
                        f"LLM drafting failed ({type(exc).__name__}); "
                        "deterministic documentation was kept."
                    )
                    drafted = None
                if drafted:
                    if scope == "project":
                        markdown = self._compose_project_llm_doc(
                            ctx, drafted, facts_block
                        )
                    else:
                        markdown = drafted
                    deterministic = False
                    raw_cites = self.extract_llm_citations(markdown)
                    from ..citations import validate_citations

                    chunk_citations, dropped = validate_citations(
                        snapshot, raw_cites,
                        retrieved_ids={c.chunk_id for c in chunks},
                        require_retrieved=True,
                    )
                    if dropped:
                        limitations.append(
                            f"{len(dropped)} model citation(s) were rejected "
                            "because they did not match retrieved evidence."
                        )
                    markdown = CHUNK_CITE_RE.sub("", markdown).strip() + "\n"

        # Persist the document for this snapshot + scope (upsert).
        from ..models import GeneratedDocument

        scope_key = (
            scope if scope in ("project", "api") else f"{scope}:{target}"
        )
        document, _created = GeneratedDocument.objects.update_or_create(
            snapshot=snapshot,
            scope=scope_key,
            defaults={
                "scope_label": target
                or ("API reference" if scope == "api" else "Whole project"),
                "title": self._title(scope, target, ctx),
                "markdown": markdown,
                "citations": valid_refs + chunk_citations,
                "status": GeneratedDocument.Status.READY,
                "deterministic": deterministic,
                "agent": self.name,
                "error_summary": "",
                "created_by": ctx.user,
            },
        )

        return AgentResult(
            status="ok",
            summary=summary,
            data={
            "scope": scope,
            "target": target,
            "markdown": markdown,
            "document_id": str(document.pk),
            "title": document.title,
        },
            citations=valid_refs + chunk_citations,
            limitations=limitations,
            deterministic=deterministic,
            provider=ctx.provider.name if not deterministic else "deterministic",
        )

    # ------------------------------------------------------------------ #
    def _title(self, scope: str, target: str, ctx: AgentContext) -> str:
        if scope == "project":
            return f"{ctx.project.name} — project documentation"
        if scope == "file":
            return f"{target} — module documentation"
        if scope == "symbol":
            return f"{target} — symbol documentation"
        return f"{ctx.project.name} — API reference"

    # ------------------------------------------------------------------ #
    # deterministic builders
    # ------------------------------------------------------------------ #
    def _project_doc(self, ctx: AgentContext):
        snapshot = ctx.snapshot
        project = ctx.project
        metrics = snapshot.metrics or {}
        limitations = list(snapshot.limitations or [])
        refs: list[dict] = []

        route_rows = self._route_rows(snapshot)
        facts = self._project_facts_block(ctx, refs, limitations)

        excerpt_chunks = self._document_chunks(snapshot, limit=1)
        excerpt = ""
        excerpt_path = ""
        if excerpt_chunks:
            excerpt_path = excerpt_chunks[0].file.relative_path
            text = " ".join(excerpt_chunks[0].text.split())
            excerpt = text[:700].rstrip()
            if len(text) > 700:
                excerpt += "…"

        parts = [
            f"# {project.name} — project documentation",
            "",
            f"> Generated by DevInsight from snapshot revision "
            f"{snapshot.revision} "
            f"({'deterministic analysis, no LLM' if ctx.deterministic else 'LLM-assisted'}). "
            "All statements derive from parsed source files.",
            "",
            "## Project summary",
            "",
            project.description or "No project description was provided.",
        ]
        if excerpt:
            parts += [
                "",
                f"Excerpt from `{excerpt_path}`:",
                "",
                f"> {excerpt}",
            ]
        else:
            parts += [
                "",
                "_No README or documentation file was found in this snapshot._",
            ]
        markdown = "\n".join(parts) + "\n\n" + facts
        summary = (
            f"Documentation for {metrics.get('files', 0)} files, "
            f"{metrics.get('symbols_total', 0)} symbols and "
            f"{len(route_rows)} route(s)."
        )
        return markdown, refs, summary, limitations, facts

    # ------------------------------------------------------------------ #
    def _project_facts_block(
        self, ctx: AgentContext, refs: list[dict], limitations: list[str]
    ) -> str:
        """Deterministic tables kept after any LLM narrative (never dropped)."""
        snapshot = ctx.snapshot
        metrics = snapshot.metrics or {}
        languages = metrics.get("languages", []) or []
        frameworks = metrics.get("frameworks", []) or []

        modules = (
            SourceFile.objects.filter(snapshot=snapshot, kind="source")
            .annotate(n_symbols=Count("symbols"))
            .order_by("-n_symbols", "relative_path")[:30]
        )
        module_rows = []
        for f in modules:
            imports_to = GraphEdge.objects.filter(
                snapshot=snapshot, source__file=f,
                type__in=["IMPORTS", "DEPENDS_ON"],
            ).count()
            imported_by = GraphEdge.objects.filter(
                snapshot=snapshot, target__file=f, type="IMPORTS"
            ).count()
            module_rows.append(
                f"| `{f.relative_path}` | {f.language} | {f.n_symbols} | "
                f"{imports_to} | {imported_by} |"
            )

        key_symbols = (
            Symbol.objects.filter(snapshot=snapshot)
            .exclude(kind="module")
            .exclude(kind="route")
            .order_by("qualified_name")[:40]
        )
        symbol_lines = []
        for sym in key_symbols:
            symbol_lines.append(
                f"- `{sym.signature or sym.qualified_name}` — "
                f"`{sym.file.relative_path}:{sym.start_line}`"
            )
            refs.append(
                {
                    "file_path": sym.file.relative_path,
                    "start_line": sym.start_line,
                    "end_line": sym.end_line,
                    "symbol": sym.qualified_name,
                }
            )

        route_rows = self._route_rows(snapshot)
        dep_rows = self._dependency_rows(snapshot)
        commit_count = metrics.get("commits", 0)

        parts = [
            "## Repository at a glance",
            "",
            f"- **Source:** {ctx.project.get_source_type_display()}",
            f"- **Files:** {metrics.get('files', 0)} "
            f"(source: {metrics.get('source_files', 0)}, "
            f"documents: {metrics.get('documents', 0)})",
            f"- **Symbols:** {metrics.get('symbols_total', 0)}",
            f"- **Relationships:** {metrics.get('graph_edges', 0)} "
            f"({metrics.get('edge_types', {})})",
            f"- **Detected frameworks:** {', '.join(frameworks) if frameworks else 'none detected'}",
            f"- **Commits in history:** {commit_count if commit_count else 'unavailable'}",
            "",
            "### Language breakdown",
            "",
            "| Language | Files | Bytes |",
            "|---|---:|---:|",
        ]
        if languages:
            for lang in languages:
                parts.append(
                    f"| {lang['name']} | {lang.get('files', 0)} | {lang.get('bytes', 0)} |"
                )
        else:
            parts.append("| — | — | — |")

        parts += [
            "",
            "## Module structure",
            "",
            "| Module | Language | Symbols | Imports out | Imported by |",
            "|---|---|---:|---:|---:|",
        ]
        parts += module_rows or ["| — | — | — | — | — |"]

        parts += ["", "## Key components", ""]
        parts += symbol_lines or ["_No parsed symbols in this snapshot._"]

        parts += [
            "",
            "## API endpoints",
            "",
            "| Route | Defined at | Target |",
            "|---|---|---|",
        ]
        parts += route_rows or ["| — | — | — |"]

        parts += [
            "",
            "## Dependencies",
            "",
            "| Package | Version | Kind | Manifest |",
            "|---|---|---|---|",
        ]
        parts += dep_rows or ["| — | — | — | — |"]

        if limitations:
            parts += ["", "## Analysis limitations", ""]
            parts += [f"- {item}" for item in limitations]

        parts += ["", "## Source references", ""]
        parts += [
            f"- `{r['file_path']}:{r['start_line']}`"
            + (f" ({r['symbol']})" if r.get("symbol") else "")
            for r in refs[:60]
        ] or ["- none"]
        return "\n".join(parts)

    @staticmethod
    def _compose_project_llm_doc(
        ctx: AgentContext, narrative: str, facts_block: str
    ) -> str:
        title = f"# {ctx.project.name} — project documentation"
        note = (
            f"> Generated by DevInsight from snapshot revision "
            f"{ctx.snapshot.revision} (LLM-assisted). Narrative sections are "
            "model-written over retrieved evidence with validated citations; "
            "repository facts and tables are verified by static analysis."
        )
        return (
            f"{title}\n\n{note}\n\n{narrative.strip()}\n\n"
            f"{facts_block.strip()}\n"
        )

    @staticmethod
    def _document_chunks(snapshot, limit: int = 6) -> list[CodeChunk]:
        """README/documentation chunks prioritised for project-level context."""
        chunks = (
            CodeChunk.objects.filter(
                snapshot=snapshot, file__kind=SourceFile.Kind.DOCUMENT
            )
            .select_related("file", "symbol")
            .order_by("file__relative_path", "start_line")
        )
        readme, docs, others = [], [], []
        for chunk in chunks:
            normalized = chunk.file.relative_path.replace("\\", "/").lower()
            base = normalized.rsplit("/", 1)[-1]
            if base.startswith("readme"):
                readme.append(chunk)
            elif (
                "/docs/" in f"/{normalized}"
                or "/doc/" in f"/{normalized}"
                or base
                in {
                    "usage.md",
                    "getting-started.md",
                    "getting_started.md",
                    "contributing.md",
                }
            ):
                docs.append(chunk)
            else:
                others.append(chunk)
        return (readme + docs + others)[:limit]

    def _documentation_evidence(
        self, ctx: AgentContext, scope: str, target: str, summary: str
    ) -> tuple[list[RetrievedChunk], list[str]]:
        if scope == "project":
            query = " ".join(
                part
                for part in (
                    ctx.project.name,
                    ctx.project.description or "",
                    summary,
                    "README purpose overview features use cases audience "
                    "getting started usage",
                )
                if part
            )
            k = 10
        else:
            query = f"{scope} {target} {summary}"
            k = 6
        retrieved, notes = ctx.retrieval.retrieve(
            query, k=k, expand_graph=False
        )
        if scope != "project":
            return retrieved, notes

        # Put README/docs chunks first so they survive the evidence char budget.
        ordered: list[RetrievedChunk] = []
        seen: set[str] = set()
        for chunk in self._document_chunks(ctx.snapshot, limit=6):
            chunk_id = str(chunk.pk)
            if chunk_id in seen:
                continue
            seen.add(chunk_id)
            ordered.append(
                RetrievedChunk(
                    chunk_id=chunk_id,
                    file_path=chunk.file.relative_path,
                    start_line=chunk.start_line,
                    end_line=chunk.end_line,
                    symbol=chunk.symbol.qualified_name if chunk.symbol_id else "",
                    text=chunk.text,
                    score=0.99,
                    source="documentation",
                )
            )
        for chunk in retrieved:
            if chunk.chunk_id in seen:
                continue
            seen.add(chunk.chunk_id)
            ordered.append(chunk)
        return ordered, notes

    # ------------------------------------------------------------------ #
    def _file_doc(self, ctx: AgentContext, target: str):
        snapshot = ctx.snapshot
        limitations: list[str] = []
        file_obj = SourceFile.objects.filter(
            snapshot=snapshot, relative_path=target
        ).first()
        if file_obj is None:
            return (
                f"# {target}\n\n_File not found in this snapshot._",
                [], "File not found in this snapshot.",
                ["Requested file does not exist in this snapshot."],
            )
        symbols = list(file_obj.symbols.order_by("start_line"))
        imports = GraphEdge.objects.filter(
            snapshot=snapshot, source__file=file_obj,
            type__in=["IMPORTS", "DEPENDS_ON"],
        ).select_related("target")[:40]
        imported_by = GraphEdge.objects.filter(
            snapshot=snapshot, target__file=file_obj, type="IMPORTS"
        ).select_related("source")[:40]

        refs = [
            {
                "file_path": s.file.relative_path,
                "start_line": s.start_line,
                "end_line": s.end_line,
                "symbol": s.qualified_name,
            }
            for s in symbols
            if s.kind != "module"
        ]
        module_symbol = next((s for s in symbols if s.kind == "module"), None)
        docstring = module_symbol.docstring if module_symbol else ""

        parts = [
            f"# `{target}`",
            "",
            f"- **Language:** {file_obj.language}",
            f"- **Size:** {file_obj.size} bytes, {file_obj.line_count} lines",
            f"- **Parse status:** {file_obj.parse_status}"
            + (f" — {file_obj.parse_error}" if file_obj.parse_error else ""),
            "",
        ]
        if docstring:
            parts += ["## Module purpose", "", docstring, ""]
        if file_obj.parse_error:
            parts += ["> Parser note: " + file_obj.parse_error, ""]

        parts += ["## Symbols", "", "| Symbol | Kind | Lines | Signature |",
                  "|---|---|---|---|"]
        for s in symbols:
            if s.kind == "module":
                continue
            parts.append(
                f"| `{s.qualified_name}` | {s.kind} | "
                f"{s.start_line}-{s.end_line} | `{s.signature[:120]}` |"
            )
        if len(symbols) <= 1:
            parts.append("| — | — | — | — |")

        parts += ["", "## Imports", ""]
        for edge in imports:
            ev = (edge.evidence or [{}])[0]
            line = ev.get("line", "?")
            parts.append(
                f"- line {line}: `{edge.target.label}` "
                f"({edge.type.lower()}, {edge.verification})"
            )
        if not imports:
            parts.append("- none detected")

        parts += ["", "## Imported by", ""]
        for edge in imported_by:
            parts.append(f"- `{edge.source.label}` ({edge.verification})")
        if not imported_by:
            parts.append("- no in-project importers detected")

        parts += ["", "## Source references", ""]
        parts += [f"- `{r['file_path']}:{r['start_line']}` ({r['symbol']})"
                  for r in refs[:60]] or [f"- `{target}`"]

        summary = f"Documentation for {target}: {len(symbols)} symbol(s), {imports.count()} import(s)."
        return "\n".join(parts), refs, summary, limitations

    # ------------------------------------------------------------------ #
    def _symbol_doc(self, ctx: AgentContext, target: str):
        snapshot = ctx.snapshot
        sym = (
            Symbol.objects.filter(snapshot=snapshot, qualified_name=target)
            .select_related("file")
            .first()
        )
        if sym is None:
            return (
                f"# {target}\n\n_Symbol not found in this snapshot._",
                [], "Symbol not found in this snapshot.",
                ["Requested symbol does not exist in this snapshot."],
            )
        node = GraphNode.objects.filter(snapshot=snapshot, symbol=sym).first()
        callers, callees = [], []
        if node is not None:
            callers = list(
                node.incoming_edges.select_related("source")[:30]
            )
            callees = list(
                node.outgoing_edges.select_related("target")[:30]
            )
        children = list(sym.children.order_by("start_line")[:40])
        refs = [
            {
                "file_path": sym.file.relative_path,
                "start_line": sym.start_line,
                "end_line": sym.end_line,
                "symbol": sym.qualified_name,
            }
        ]
        parts = [
            f"# `{sym.qualified_name}`",
            "",
            f"- **Kind:** {sym.kind}",
            f"- **Location:** `{sym.file.relative_path}:{sym.start_line}-{sym.end_line}`",
        ]
        if sym.signature:
            parts.append(f"- **Signature:** `{sym.signature}`")
        parts.append("")
        if sym.docstring:
            parts += ["## Purpose (from docstring)", "", sym.docstring, ""]
        parts += ["## Relationships", "", "### Calls this", ""]
        for edge in callers:
            if edge.type not in ("CALLS", "IMPORTS", "INHERITS", "REFERENCES"):
                continue
            ev = (edge.evidence or [{}])[0]
            parts.append(
                f"- `{edge.source.label}` — {edge.type.lower()} "
                f"({edge.verification})"
                + (f" at line {ev.get('line')}" if ev.get("line") else "")
            )
        if not callers:
            parts.append("- none detected")
        parts += ["", "### This calls / uses", ""]
        for edge in callees:
            if edge.type == "CONTAINS":
                continue
            ev = (edge.evidence or [{}])[0]
            parts.append(
                f"- `{edge.target.label}` — {edge.type.lower()} "
                f"({edge.verification})"
                + (f" at line {ev.get('line')}" if ev.get("line") else "")
            )
        if not [e for e in callees if e.type != "CONTAINS"]:
            parts.append("- none detected")
        if children:
            parts += ["", "### Contains", ""]
            for child in children:
                parts.append(
                    f"- `{child.name}` ({child.kind}) "
                    f"lines {child.start_line}-{child.end_line}"
                )
                refs.append(
                    {
                        "file_path": child.file.relative_path,
                        "start_line": child.start_line,
                        "end_line": child.end_line,
                        "symbol": child.qualified_name,
                    }
                )
        parts += ["", "## Source references", "",
                  f"- `{sym.file.relative_path}:{sym.start_line}-{sym.end_line}`"]
        summary = (
            f"{sym.kind} `{sym.qualified_name}` at "
            f"{sym.file.relative_path}:{sym.start_line}: "
            f"{len(callers)} incoming, {len(callees)} outgoing relationship(s)."
        )
        return "\n".join(parts), refs, summary, []

    # ------------------------------------------------------------------ #
    def _api_doc(self, ctx: AgentContext):
        snapshot = ctx.snapshot
        routes = GraphNode.objects.filter(
            snapshot=snapshot, kind="route"
        ).select_related("file")[:200]
        rows = self._route_rows(snapshot)
        refs = []
        for route in routes:
            meta = route.meta or {}
            refs.append(
                {
                    "file_path": meta.get("defined_in", route.path),
                    "start_line": int(meta.get("line", 1) or 1),
                    "end_line": int(meta.get("line", 1) or 1),
                    "symbol": f"route:{route.label}",
                }
            )
        parts = [
            f"# {ctx.project.name} — API reference",
            "",
            f"> {len(rows)} route(s) detected by static analysis of URL "
            "configuration.",
            "",
            "| Route | Method | Defined at | Resolved target |",
            "|---|---|---|---|",
        ]
        parts += rows or ["| — | — | — | — |"]
        parts += [
            "",
            "_Routes are extracted from static `path()`/`re_path()`/`url()` "
            "calls and framework decorators. Dynamic routes built at runtime "
            "cannot be detected._",
            "",
            "## Source references",
            "",
        ]
        parts += [
            f"- `{r['file_path']}:{r['start_line']}`" for r in refs[:80]
        ] or ["- none"]
        summary = f"{len(rows)} API route(s) documented from static analysis."
        return "\n".join(parts), refs, summary, []

    # ------------------------------------------------------------------ #
    # shared row builders
    # ------------------------------------------------------------------ #
    @staticmethod
    def _route_rows(snapshot) -> list[str]:
        rows = []
        for route in GraphNode.objects.filter(
            snapshot=snapshot, kind="route"
        ).select_related("file")[:200]:
            meta = route.meta or {}
            target = meta.get("target") or meta.get("target_file") or ""
            if meta.get("unresolved_target"):
                target = f"{meta['unresolved_target']} (unresolved)"
            rows.append(
                f"| `{route.label}` | {meta.get('method') or '—'} | "
                f"`{meta.get('defined_in', route.path)}:{meta.get('line', 1)}` | "
                f"{target or '—'} |"
            )
        return rows

    @staticmethod
    def _dependency_rows(snapshot) -> list[str]:
        rows = []
        for dep in Dependency.objects.filter(snapshot=snapshot).order_by(
            "package"
        )[:80]:
            rows.append(
                f"| {dep.package} | {dep.version_constraint or '—'} | "
                f"{dep.kind} ({dep.ecosystem}) | `{dep.manifest_path}` |"
            )
        return rows

    # ------------------------------------------------------------------ #
    def _llm_draft(self, ctx: AgentContext, scope: str, target: str,
                   skeleton: str, chunks: list[RetrievedChunk]) -> str | None:
        system = UNTRUSTED_WRAPPER + "\n\n" + self.instructions
        evidence = self.evidence_block(
            chunks, max_chars=int(settings.LLM_EVIDENCE_CHAR_BUDGET)
        )
        if scope == "project":
            user = (
                f"Task: write the narrative sections of project documentation "
                f"for {ctx.project.name}.\n\n"
                "Project metadata (verified):\n"
                f"- Name: {ctx.project.name}\n"
                f"- User-provided description: "
                f"{ctx.project.description or '(none provided)'}\n\n"
                "Structural facts (verified by static analysis):\n"
                f"{skeleton[:6000]}\n\n"
                "Evidence from the repository (README/documentation chunks "
                f"appear first):\n{evidence}\n\n"
                "Return only Markdown narrative sections with these exact "
                "headings, in order:\n"
                "## Short description\n"
                "## Purpose and problem solved\n"
                "## Key features\n"
                "## Who benefits\n"
                "## Typical use cases\n"
                "## How it works\n"
                "## Getting started and usage\n\n"
                "Rules:\n"
                "- Base every claim on the structural facts and evidence; do "
                "not invent features, endpoints, parameters, technologies, "
                "users or behaviour.\n"
                "- You may synthesise high-level purpose, audience and use "
                "cases from the README, user-provided description, docstrings, "
                "routes, manifests and code, but label non-obvious inferences "
                "as 'Inferred from ...' and support them with citations.\n"
                "- If no evidence supports a section (for example audience or "
                "use cases), write 'Not stated in the repository evidence.' "
                "rather than guessing.\n"
                "- The short description must be 2-4 sentences explaining what "
                "the project is and what it does.\n"
                "- Be specific and useful; avoid generic boilerplate.\n"
                "- Cite factual claims inline with [chunk:<id>] markers taken "
                "verbatim from the evidence block ids.\n"
                "- Do not include a top-level # title, module/API/dependency "
                "tables or source references — those verified sections are "
                "appended automatically."
            )
            result = ctx.provider.chat(
                system,
                user,
                max_tokens=max(2600, int(settings.LLM_MAX_TOKENS or 1200)),
            )
        else:
            user = (
                f"Task: write {scope} documentation for the repository.\n"
                f"Scope target: {target or 'whole project'}\n\n"
                "Structural facts (verified by static analysis):\n"
                f"{skeleton[:6000]}\n\n"
                f"Evidence from the repository:\n{evidence}\n\n"
                "Write concise Markdown documentation. Keep the factual tables "
                "from the structural facts. Do not add endpoints, parameters or "
                "behaviour that is not supported by the facts or evidence. "
                "Cite supporting evidence inline with [chunk:<id>] markers."
            )
            result = ctx.provider.chat(system, user)
        return result.strip() if result and result.strip() else None
