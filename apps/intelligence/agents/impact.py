"""Change Impact Analysis Agent — bounded reverse graph traversal with
evidence paths, qualitative risk, suggested tests and explicit uncertainty."""
from __future__ import annotations

import logging

from ..models import ImpactReport
from apps.digital_twin.models import SourceFile

from ..citations import validate_source_refs
from ..providers import ProviderNotConfigured
from .base import UNTRUSTED_WRAPPER, AgentContext, AgentResult, BaseAgent
from ...digital_twin.services.graph import (
    analyze_impact,
    qualitative_risk,
    resolve_target_node,
)

logger = logging.getLogger("devinsight.intelligence")


class ChangeImpactAgent(BaseAgent):
    name = "change_impact"
    task_type = "change_impact"
    instructions = (
        "Summarise a static change-impact analysis. Present observed graph "
        "relationships separately from predicted consequences; never claim "
        "completeness or guaranteed breakage."
    )

    def execute(self, ctx: AgentContext) -> AgentResult:
        snapshot = ctx.snapshot
        target_kind = (ctx.params.get("target_kind") or "file").strip()
        target_key = (ctx.params.get("target_key") or "").strip()
        proposed_change = (ctx.params.get("proposed_change") or "").strip()
        try:
            depth = int(ctx.params.get("depth") or 0)
        except (TypeError, ValueError):
            depth = 0
        depth = max(1, min(depth or 0, 6)) or None

        node = resolve_target_node(snapshot, target_kind, target_key)
        if node is None:
            return AgentResult(
                status="error",
                summary=(
                    f"No file or symbol named “{target_key}” exists in this "
                    "snapshot."
                ),
                limitations=["Target could not be resolved in this snapshot."],
            )

        impact = analyze_impact(snapshot, node, max_depth=depth)
        risk = qualitative_risk(impact)
        target_file = (
            SourceFile.objects.filter(
                snapshot=snapshot, relative_path=node.path
            ).first()
            if node.kind == "file"
            else None
        )

        impacted_files: list[str] = []
        for item in impact.direct + impact.transitive:
            path = item.file_path or ""
            if path and path not in impacted_files:
                impacted_files.append(path)
        if target_file is not None and target_file.relative_path not in impacted_files:
            impacted_files.insert(0, target_file.relative_path)

        suggested_tests = [
            {
                "file": path,
                "suggestion": (
                    f"Add or extend tests covering `{path}` and run the "
                    "existing suite for its module."
                ),
            }
            for path in impacted_files[:20]
        ]

        uncertainty = list(impact.uncertainty)
        uncertainty += [
            "Static analysis only: dynamic dispatch, reflection and runtime "
            "patching are not detected.",
            "Potential impact is not a guarantee of breakage.",
        ]

        direct = [self._serialize(item) for item in impact.direct]
        transitive = [self._serialize(item) for item in impact.transitive]

        # Evidence citations from traversed edges (file + line).
        refs: list[dict] = []
        for item in impact.direct + impact.transitive:
            for step in item.path:
                for ev in step.get("evidence", []) or []:
                    refs.append(
                        {
                            "file_path": ev.get("file", ""),
                            "start_line": int(ev.get("line", 1) or 1),
                            "end_line": int(ev.get("line", 1) or 1),
                        }
                    )
        valid_refs, invalid = validate_source_refs(snapshot, refs)
        if invalid:
            uncertainty.append(
                f"{len(invalid)} evidence reference(s) failed validation."
            )

        summary = (
            f"{len(impact.direct)} direct and {len(impact.transitive)} "
            f"transitive potential impact(s) of changing "
            f"{node.kind} “{node.label}” — {risk} risk."
        )

        findings = {
            "target": impact.target,
            "proposed_change": proposed_change,
            "direct": direct,
            "transitive": transitive,
            "risk": risk,
            "cycles_detected": impact.cycles_detected,
            "truncated": impact.truncated,
            "edges_traversed": impact.edges_traversed,
            "impacted_files": impacted_files,
            "suggested_tests": suggested_tests,
            "uncertainty": uncertainty,
            "max_depth": depth or "default",
        }

        # Optional narrative summary from the LLM (findings stay deterministic).
        # The report is only marked LLM-assisted when a narrative was actually
        # produced; provider failures leave the deterministic report labelled.
        deterministic = True
        narrative = ""
        if not ctx.deterministic and (direct or transitive):
            try:
                narrative = self._llm_summary(ctx, findings)
            except ProviderNotConfigured as exc:
                narrative = ""
                uncertainty.append(
                    f"LLM narrative unavailable ({exc}); deterministic "
                    "findings shown."
                )
                findings["uncertainty"] = uncertainty
            except Exception as exc:
                narrative = ""
                uncertainty.append(
                    f"LLM narrative unavailable ({type(exc).__name__}); "
                    "deterministic findings shown."
                )
                findings["uncertainty"] = uncertainty

        if narrative:
            deterministic = False
            findings["narrative"] = narrative

        report = ImpactReport.objects.create(
            snapshot=snapshot,
            created_by=ctx.user,
            target_kind=target_kind,
            target_key=target_key[:500],
            proposed_change=proposed_change,
            findings=findings,
            citations=valid_refs,
            status=ImpactReport.Status.READY,
            deterministic=deterministic,
        )

        return AgentResult(
            status="ok",
            summary=summary,
            data={
                "report_id": str(report.pk),
                "narrative": narrative,
                **findings,
            },
            citations=valid_refs,
            limitations=uncertainty,
            deterministic=deterministic,
            provider="deterministic" if deterministic else ctx.provider.name,
        )

    # ------------------------------------------------------------------ #
    @staticmethod
    def _serialize(item) -> dict:
        return {
            "label": item.label,
            "kind": item.kind,
            "depth": item.depth,
            "verification": item.verification,
            "risk_score": item.risk_score,
            "file_path": item.file_path,
            "via_types": item.via_types,
            "path": item.path,
        }

    def _llm_summary(self, ctx: AgentContext, findings: dict) -> str:
        direct = findings["direct"][:15]
        transitive = findings["transitive"][:15]
        system = UNTRUSTED_WRAPPER + "\n\n" + self.instructions
        user = (
            "Task: write a short Markdown interpretation of this static "
            "change-impact analysis.\n\n"
            f"Target: {findings['target']}\n"
            f"Proposed change: {findings['proposed_change'] or '(not specified)'}\n"
            f"Direct impacts ({len(findings['direct'])} total): "
            f"{[i['label'] for i in direct]}\n"
            f"Transitive impacts ({len(findings['transitive'])} total): "
            f"{[i['label'] for i in transitive]}\n"
            f"Qualitative risk: {findings['risk']}\n"
            f"Uncertainty: {findings['uncertainty']}\n\n"
            "Explain why these components are affected and what to verify "
            "first. Do not add components that are not listed. Keep it under "
            "250 words."
        )
        result = ctx.provider.chat(system, user, max_tokens=500)
        return (result or "").strip()
