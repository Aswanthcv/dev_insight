"""Code Understanding Agent — explains actual files, symbols and their
statically resolvable relationships."""
from __future__ import annotations

import logging

from django.conf import settings

from apps.digital_twin.models import GraphNode, SourceFile, Symbol

from ..citations import validate_source_refs
from ..retrieval import RetrievedChunk
from .base import UNTRUSTED_WRAPPER, AgentContext, AgentResult, BaseAgent

logger = logging.getLogger("devinsight.intelligence")


class CodeUnderstandingAgent(BaseAgent):
    name = "code_understanding"
    task_type = "code_understanding"
    instructions = (
        "Explain the requested code strictly from the provided facts and "
        "evidence. Describe only what is statically visible; label anything "
        "uncertain as uncertain."
    )

    def execute(self, ctx: AgentContext) -> AgentResult:
        kind = (ctx.params.get("kind") or "file").strip()
        target = (ctx.params.get("target") or "").strip()
        snapshot = ctx.snapshot

        if kind == "symbol":
            facts, refs, summary, limitations = self._symbol_facts(ctx, target)
        else:
            kind = "file"
            facts, refs, summary, limitations = self._file_facts(ctx, target)

        valid_refs, invalid = validate_source_refs(snapshot, refs)
        if invalid:
            limitations.append(
                f"{len(invalid)} reference(s) failed validation and were dropped."
            )

        deterministic = ctx.deterministic
        explanation = facts
        chunk_citations: list[dict] = []

        if not ctx.deterministic:
            chunks, notes = ctx.retrieval.retrieve(
                f"{target} {summary}", k=6, expand_graph=True
            )
            limitations.extend(notes)
            if chunks:
                try:
                    drafted = self._llm_explain(ctx, kind, target, facts, chunks)
                except Exception as exc:
                    limitations.append(
                        f"LLM explanation failed ({type(exc).__name__}); "
                        "deterministic analysis was kept."
                    )
                    drafted = None
                if drafted:
                    explanation = drafted
                    deterministic = False
                    from ..citations import validate_citations

                    chunk_citations, dropped = validate_citations(
                        snapshot,
                        self.extract_llm_citations(explanation),
                        retrieved_ids={c.chunk_id for c in chunks},
                        require_retrieved=True,
                    )
                    if dropped:
                        limitations.append(
                            f"{len(dropped)} model citation(s) rejected "
                            "(not in retrieved evidence)."
                        )

        return AgentResult(
            status="ok",
            summary=summary,
            data={
                "kind": kind,
                "target": target,
                "explanation": explanation,
                "facts": facts,
            },
            citations=valid_refs + chunk_citations,
            limitations=limitations,
            deterministic=deterministic,
            provider="deterministic" if deterministic else ctx.provider.name,
        )

    # ------------------------------------------------------------------ #
    def _file_facts(self, ctx: AgentContext, target: str):
        snapshot = ctx.snapshot
        file_obj = SourceFile.objects.filter(
            snapshot=snapshot, relative_path=target
        ).first()
        if file_obj is None:
            return (
                f"`{target}` does not exist in this snapshot.",
                [], "File not found in this snapshot.",
                ["Requested file does not exist in this snapshot."],
            )
        symbols = list(file_obj.symbols.exclude(kind="module").order_by("start_line"))
        node = GraphNode.objects.filter(
            snapshot=snapshot, kind="file", file=file_obj
        ).first()
        outgoing, incoming = [], []
        if node is not None:
            outgoing = list(node.outgoing_edges.select_related("target")[:40])
            incoming = list(node.incoming_edges.select_related("source")[:40])

        refs = [
            {
                "file_path": s.file.relative_path,
                "start_line": s.start_line,
                "end_line": s.end_line,
                "symbol": s.qualified_name,
            }
            for s in symbols
        ]
        limitations: list[str] = []
        if file_obj.parse_status != "parsed":
            limitations.append(
                f"Parse status: {file_obj.parse_status}"
                + (f" — {file_obj.parse_error}" if file_obj.parse_error else "")
            )

        lines = [
            f"## File: `{target}`",
            "",
            f"- Language: {file_obj.language}; {file_obj.line_count} lines, "
            f"{file_obj.size} bytes",
            f"- Parse status: {file_obj.parse_status}",
            f"- Symbols defined: {len(symbols)}",
            "",
            "### Responsibilities (defined symbols)",
            "",
        ]
        for s in symbols[:30]:
            first_doc = (s.docstring or "").strip().splitlines()
            description = first_doc[0] if first_doc else "(no docstring)"
            lines.append(
                f"- `{s.signature or s.name}` ({s.kind}, lines "
                f"{s.start_line}-{s.end_line}) — {description[:160]}"
            )
        if not symbols:
            lines.append("- No parsed symbols (browsable file).")

        lines += ["", "### Depends on (outgoing)", ""]
        for edge in outgoing:
            if edge.type == "CONTAINS":
                continue
            ev = (edge.evidence or [{}])[0]
            lines.append(
                f"- {edge.type.lower()} → `{edge.target.label}` "
                f"({edge.verification})"
                + (f", line {ev.get('line')}" if ev.get("line") else "")
            )
        if not [e for e in outgoing if e.type != "CONTAINS"]:
            lines.append("- none detected")

        lines += ["", "### Used by (incoming)", ""]
        for edge in incoming:
            if edge.type == "CONTAINS":
                continue
            lines.append(
                f"- {edge.type.lower()} ← `{edge.source.label}` "
                f"({edge.verification})"
            )
        if not [e for e in incoming if e.type != "CONTAINS"]:
            lines.append("- no in-project users detected")

        summary = (
            f"`{target}`: {len(symbols)} symbol(s), "
            f"{len([e for e in outgoing if e.type != 'CONTAINS'])} outgoing and "
            f"{len([e for e in incoming if e.type != 'CONTAINS'])} incoming "
            "relationship(s)."
        )
        return "\n".join(lines), refs, summary, limitations

    # ------------------------------------------------------------------ #
    def _symbol_facts(self, ctx: AgentContext, target: str):
        snapshot = ctx.snapshot
        sym = (
            Symbol.objects.filter(snapshot=snapshot, qualified_name=target)
            .select_related("file")
            .first()
        )
        if sym is None:
            return (
                f"`{target}` does not exist in this snapshot.",
                [], "Symbol not found in this snapshot.",
                ["Requested symbol does not exist in this snapshot."],
            )
        node = GraphNode.objects.filter(snapshot=snapshot, symbol=sym).first()
        callers, callees = [], []
        if node is not None:
            callers = [
                e for e in node.incoming_edges.select_related("source")
                if e.type in ("CALLS", "INHERITS", "REFERENCES", "IMPORTS")
            ][:30]
            callees = [
                e for e in node.outgoing_edges.select_related("target")
                if e.type in ("CALLS", "INHERITS", "REFERENCES", "IMPORTS")
            ][:30]

        refs = [{
            "file_path": sym.file.relative_path,
            "start_line": sym.start_line,
            "end_line": sym.end_line,
            "symbol": sym.qualified_name,
        }]
        children = list(sym.children.order_by("start_line")[:30])
        for child in children:
            refs.append({
                "file_path": child.file.relative_path,
                "start_line": child.start_line,
                "end_line": child.end_line,
                "symbol": child.qualified_name,
            })

        lines = [
            f"## `{sym.qualified_name}`",
            "",
            f"- Kind: {sym.kind}",
            f"- Location: `{sym.file.relative_path}:{sym.start_line}-{sym.end_line}`",
        ]
        if sym.signature:
            lines.append(f"- Signature: `{sym.signature}`")
        lines.append("")
        if sym.docstring:
            lines += ["### Documented behaviour (docstring)", "", sym.docstring, ""]
        else:
            lines += ["### Documented behaviour", "",
                      "_No docstring; behaviour inferred only from code "
                      "structure below._", ""]

        lines += ["### Callers (statically resolved)", ""]
        for edge in callers:
            ev = (edge.evidence or [{}])[0]
            lines.append(
                f"- `{edge.source.label}` {edge.type.lower()}s this "
                f"({edge.verification})"
                + (f" — line {ev.get('line')}" if ev.get("line") else "")
            )
        if not callers:
            lines.append("- none detected")

        lines += ["", "### Callees / related components", ""]
        for edge in callees:
            ev = (edge.evidence or [{}])[0]
            lines.append(
                f"- `{edge.target.label}` ({edge.type.lower()}, "
                f"{edge.verification})"
                + (f" — line {ev.get('line')}" if ev.get("line") else "")
            )
        if not callees:
            lines.append("- none detected")

        if children:
            lines += ["", "### Members", ""]
            for child in children:
                lines.append(
                    f"- `{child.name}` ({child.kind}) lines "
                    f"{child.start_line}-{child.end_line}"
                )

        summary = (
            f"{sym.kind} `{sym.qualified_name}` in "
            f"{sym.file.relative_path}:{sym.start_line}-{sym.end_line}; "
            f"{len(callers)} caller(s), {len(callees)} callee(s)."
        )
        return "\n".join(lines), refs, summary, []

    # ------------------------------------------------------------------ #
    def _llm_explain(self, ctx: AgentContext, kind: str, target: str,
                     facts: str, chunks: list[RetrievedChunk]) -> str | None:
        system = UNTRUSTED_WRAPPER + "\n\n" + self.instructions
        user = (
            f"Task: explain this {kind} to a developer working in this "
            f"repository.\nTarget: {target}\n\n"
            "Verified structural facts:\n"
            f"{facts[:5500]}\n\n"
            "Evidence chunks:\n"
            + self.evidence_block(
                chunks, max_chars=int(settings.LLM_EVIDENCE_CHAR_BUDGET)
            )
            + "\n\n"
            "Write a concise Markdown explanation: purpose, key symbols, "
            "relationships, and limitations. Cite evidence with "
            "[chunk:<id>] markers. If something is not supported by the "
            "facts, state that it is unknown."
        )
        result = ctx.provider.chat(system, user)
        return result.strip() if result and result.strip() else None
