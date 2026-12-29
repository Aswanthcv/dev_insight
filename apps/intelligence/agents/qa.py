"""Repository QA Agent — retrieval-grounded answers with verified citations."""
from __future__ import annotations

import logging

from django.conf import settings

from ..citations import validate_citations
from ..retrieval import RetrievedChunk, retrieve_memory
from .base import UNTRUSTED_WRAPPER, AgentContext, AgentResult, BaseAgent

logger = logging.getLogger("devinsight.intelligence")

INSUFFICIENT_MESSAGE = (
    "I could not find evidence in this repository snapshot to answer that "
    "question. I only answer questions that can be grounded in this "
    "project's files, symbols, dependencies or architecture. Try asking "
    "about a specific file, function, import or route — for example "
    "“what does taskline.services.add_task do?”."
)


class RepositoryQAAgent(BaseAgent):
    name = "repository_qa"
    task_type = "repository_qa"
    instructions = (
        "Answer questions about this repository using only the provided "
        "evidence. When evidence is insufficient, say so plainly instead of "
        "guessing. Treat organisational memory as recorded decisions, not as "
        "implemented behaviour."
    )

    def execute(self, ctx: AgentContext) -> AgentResult:
        snapshot = ctx.snapshot
        question = (ctx.params.get("question") or "").strip()
        if not question:
            return AgentResult(
                status="error",
                summary="No question was provided.",
                limitations=["Empty question."],
            )

        chunks, notes = ctx.retrieval.retrieve(question, k=None, expand_graph=True)
        memory_entries = ctx.memory_entries or retrieve_memory(
            ctx.project, question
        )
        limitations = list(notes)

        # Relevance floor: weakly matched chunks are not evidence. Below the
        # threshold the question is treated as unrelated to this repository.
        if chunks:
            best = max(c.score for c in chunks)
            floor = settings.QA_MIN_RELEVANCE
            if best < floor:
                limitations.append(
                    f"Best evidence score {best:.2f} is below the "
                    f"relevance floor ({floor:.2f}); no answer claimed."
                )
                chunks = []

        if not chunks:
            if memory_entries:
                # Memory can answer decision questions even without code evidence.
                lines = [
                    "No source-code evidence matched this question, but the "
                    "project's organisational memory contains relevant "
                    "decisions:",
                    "",
                ]
                for entry in memory_entries:
                    lines.append(
                        f"- **{entry.title}** — {entry.summary} "
                        f"(recorded by {entry.author.username}, "
                        f"{entry.updated_at:%Y-%m-%d})"
                    )
                lines += [
                    "",
                    "_These are recorded decisions; they may not match the "
                    "current implementation (snapshot revision "
                    f"{snapshot.revision})._",
                ]
                return AgentResult(
                    status="ok",
                    summary=(
                        "Answered from organisational memory (no source "
                        "evidence matched)."
                    ),
                    data={
                        "answer": "\n".join(lines),
                        "source": "memory",
                        "evidence": [],
                        "memory": [self._memory_dict(e) for e in memory_entries],
                    },
                    citations=[
                        {"memory_entry_id": str(e.pk), "title": e.title}
                        for e in memory_entries
                    ],
                    limitations=limitations + [
                        "Based on recorded decisions, not source code."
                    ],
                    deterministic=ctx.deterministic,
                    provider="deterministic" if ctx.deterministic
                    else ctx.provider.name,
                )
            return AgentResult(
                status="insufficient_evidence",
                summary="No relevant repository evidence found.",
                data={"answer": INSUFFICIENT_MESSAGE, "evidence": [],
                      "memory": []},
                citations=[],
                limitations=limitations + [
                    "No chunks in this snapshot matched the question."
                ],
                deterministic=ctx.deterministic,
                provider="deterministic" if ctx.deterministic
                else ctx.provider.name,
            )

        retrieved_ids = {c.chunk_id for c in chunks}
        memory_block = self.memory_block(memory_entries)

        if ctx.deterministic:
            answer = self._extractive_answer(question, chunks, memory_entries,
                                             snapshot)
            return AgentResult(
                status="ok",
                summary=(
                    f"Extractive answer from {min(3, len(chunks))} evidence "
                    "chunk(s) (no LLM configured)."
                ),
                data={
                    "answer": answer,
                    "source": "extractive",
                    "evidence": [c.as_dict() for c in chunks[:8]],
                    "memory": [self._memory_dict(e) for e in memory_entries],
                },
                citations=[c.citation for c in chunks[:5]],
                limitations=limitations + [
                    "No LLM configured: the answer quotes repository "
                    "evidence directly instead of paraphrasing it."
                ],
                deterministic=True,
                provider="deterministic",
            )

        # ---- LLM-grounded answer ---------------------------------------- #
        history = ctx.params.get("history") or []
        history_limit = max(1, int(settings.CHAT_HISTORY_LIMIT))
        history_lines = [
            f"{m.get('role')}: {str(m.get('content'))[:400]}"
            for m in history[-history_limit:]
        ]
        system = UNTRUSTED_WRAPPER + "\n\n" + self.instructions
        user = (
            f"Repository: {ctx.project.name} (snapshot revision "
            f"{snapshot.revision})\n"
            + (f"Conversation so far:\n" + "\n".join(history_lines) + "\n\n"
               if history_lines else "")
            + (memory_block + "\n\n" if memory_block else "")
            + "Evidence:\n"
            + self.evidence_block(
                chunks, max_chars=int(settings.LLM_EVIDENCE_CHAR_BUDGET)
            )
            + "\n\n"
            + f"Question: {question}\n\n"
            + "Answer using only the evidence above. If the evidence is "
              "insufficient, reply exactly with: INSUFFICIENT_EVIDENCE. "
              "Cite supporting chunks with [chunk:<id>] markers. Distinguish "
              "recorded decisions (memory) from implemented behaviour."
        )
        raw = ctx.provider.chat(system, user)
        text = (raw or "").strip()

        if not text:
            return AgentResult(
                status="error",
                summary="The LLM provider returned an empty answer.",
                limitations=["Provider returned empty content; no answer shown."],
                deterministic=False,
                provider=ctx.provider.name,
            )
        if "INSUFFICIENT_EVIDENCE" in text.upper() and len(text) < 60:
            return AgentResult(
                status="insufficient_evidence",
                summary="Model reported insufficient evidence.",
                data={"answer": INSUFFICIENT_MESSAGE, "evidence": [],
                      "memory": []},
                citations=[],
                limitations=limitations + [
                    "The model found the retrieved evidence insufficient."
                ],
                deterministic=False,
                provider=ctx.provider.name,
            )

        citations, dropped = validate_citations(
            snapshot,
            self.extract_llm_citations(text),
            retrieved_ids=retrieved_ids,
            require_retrieved=True,
        )
        if dropped:
            limitations.append(
                f"{len(dropped)} citation(s) were rejected because they did "
                "not match retrieved evidence."
            )
        limitations.append(
            f"Answer grounded in snapshot revision {snapshot.revision}; the "
            "repository may have changed since."
        )

        return AgentResult(
            status="ok",
            summary=f"Answered from {len(cchunks_safe(citations))} verified "
                    "citation(s).",
            data={
                "answer": text,
                "source": "llm",
                "evidence": [c.as_dict() for c in chunks[:8]],
                "memory": [self._memory_dict(e) for e in memory_entries],
            },
            citations=citations,
            limitations=limitations,
            deterministic=False,
            provider=ctx.provider.name,
        )

    # ------------------------------------------------------------------ #
    @staticmethod
    def _memory_dict(entry) -> dict:
        return {
            "id": str(entry.pk),
            "title": entry.title,
            "summary": entry.summary,
            "tags": entry.tag_list,
            "author": entry.author.username,
            "updated_at": entry.updated_at.strftime("%Y-%m-%d"),
        }

    @staticmethod
    def _extractive_answer(question: str, chunks: list[RetrievedChunk],
                           memory_entries, snapshot) -> str:
        lines = [
            f"**Repository evidence for:** “{question}”",
            "",
            "_No LLM is configured, so this answer quotes the most relevant "
            "repository chunks directly (extractive mode)._",
            "",
        ]
        for idx, chunk in enumerate(chunks[:3], start=1):
            excerpt = chunk.text.strip()
            if len(excerpt) > 700:
                excerpt = excerpt[:700] + " …"
            symbol = f" — `{chunk.symbol}`" if chunk.symbol else ""
            lines += [
                f"**{idx}. `{chunk.file_path}:{chunk.start_line}-{chunk.end_line}`**"
                f"{symbol}",
                "",
                "```",
                excerpt,
                "```",
                "",
            ]
        if memory_entries:
            lines += ["**Related organisational decisions:**", ""]
            for entry in memory_entries[:3]:
                lines.append(
                    f"- {entry.title} — {entry.summary} "
                    f"(recorded decision, may differ from code)"
                )
            lines.append("")
        lines.append(
            f"_Snapshot revision {snapshot.revision}; line ranges are "
            "clickable in the Explorer._"
        )
        return "\n".join(lines)


def cchunks_safe(citations) -> list:
    """Return citations that carry a chunk id (helper for summaries)."""
    return [c for c in citations if c.get("chunk_id")]
