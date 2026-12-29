"""The four agents: grounded output, validated citations, no fabrication."""
from __future__ import annotations

from django.test import TestCase

from apps.digital_twin.models import SourceFile, Symbol
from apps.intelligence.models import AgentRun, ChatMessage, GeneratedDocument, ImpactReport
from apps.intelligence.orchestration import (
    OrchestrationError,
    provider_info,
    run_agent,
)

from .helpers import build_zip, create_project, make_user, zip_upload


class AgentTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user("agent-user")
        cls.project, cls.job = create_project(cls.user)
        cls.snapshot = cls.project.active_snapshot

    def assert_citations_valid(self, citations):
        """Every citation must resolve to a real file in this snapshot."""
        self.assertIsInstance(citations, list)
        paths = set(
            SourceFile.objects.filter(snapshot=self.snapshot).values_list(
                "relative_path", flat=True
            )
        )
        for citation in citations:
            with self.subTest(citation=citation):
                self.assertIn("file_path", citation)
                self.assertIn(citation["file_path"], paths)
                self.assertGreaterEqual(int(citation["start_line"]), 1)
                self.assertGreaterEqual(
                    int(citation["end_line"]), int(citation["start_line"])
                )


class DocumentationAgentTests(AgentTestBase):
    def test_project_documentation_generated(self):
        result = run_agent(
            "documentation", self.user, self.project, self.snapshot,
            {"scope": "project", "target": ""},
        )
        self.assertIn(result.status, ("ok", "insufficient_evidence"))
        self.assertTrue(result.summary)
        self.assert_citations_valid(result.citations)

        doc = GeneratedDocument.objects.get(pk=result.data["document_id"])
        self.assertEqual(doc.snapshot, self.snapshot)
        self.assertTrue(doc.markdown.strip())
        self.assertEqual(doc.status, GeneratedDocument.Status.READY)

    def test_documentation_is_persisted_and_listed(self):
        run_agent(
            "documentation", self.user, self.project, self.snapshot,
            {"scope": "project", "target": ""},
        )
        self.assertTrue(
            GeneratedDocument.objects.filter(snapshot=self.snapshot).exists()
        )

    def test_file_scoped_documentation(self):
        result = run_agent(
            "documentation", self.user, self.project, self.snapshot,
            {"scope": "file", "target": "billing/invoice.py"},
        )
        self.assertIn(result.status, ("ok", "insufficient_evidence"))
        self.assert_citations_valid(result.citations)

    def test_unknown_file_yields_no_citations(self):
        result = run_agent(
            "documentation", self.user, self.project, self.snapshot,
            {"scope": "file", "target": "nope/missing.py"},
        )
        self.assertEqual(result.citations, [])
        blob = (result.summary + " " + str(result.data)).lower()
        self.assertIn("not found", blob)


class CodeUnderstandingAgentTests(AgentTestBase):
    def test_explains_a_real_file(self):
        result = run_agent(
            "code_understanding", self.user, self.project, self.snapshot,
            {"kind": "file", "target": "billing/invoice.py"},
        )
        self.assertIn(result.status, ("ok", "insufficient_evidence"))
        self.assertTrue(result.data.get("explanation"))
        self.assert_citations_valid(result.citations)

    def test_explains_a_real_symbol(self):
        symbol = Symbol.objects.filter(
            snapshot=self.snapshot, name="apply_tax"
        ).first()
        self.assertIsNotNone(symbol)
        result = run_agent(
            "code_understanding", self.user, self.project, self.snapshot,
            {"kind": "symbol", "target": symbol.qualified_name},
        )
        self.assertIn(result.status, ("ok", "insufficient_evidence"))
        self.assert_citations_valid(result.citations)

    def test_unknown_target_yields_no_citations(self):
        result = run_agent(
            "code_understanding", self.user, self.project, self.snapshot,
            {"kind": "file", "target": "missing/nowhere.py"},
        )
        self.assertEqual(result.citations, [])
        blob = (result.summary + " " + str(result.data)).lower()
        self.assertIn("not found", blob)


class ChangeImpactAgentTests(AgentTestBase):
    def test_impact_report_created_with_findings(self):
        result = run_agent(
            "change_impact", self.user, self.project, self.snapshot,
            {
                "target_kind": "file",
                "target_key": "billing/tax.py",
                "proposed_change": "Change apply_tax to round half-down",
                "depth": "",
            },
        )
        self.assertEqual(result.status, "ok")
        report = ImpactReport.objects.get(pk=result.data["report_id"])
        self.assertEqual(report.snapshot, self.snapshot)
        findings = report.findings
        self.assertIn("direct", findings)
        self.assertIn("transitive", findings)
        self.assertIn("risk", findings)
        self.assertIn("uncertainty", findings)
        self.assertIn(
            findings["risk"], ("low", "medium", "high")
        )
        self.assertTrue(findings["uncertainty"], "limits must be stated")
        self.assert_citations_valid(result.citations)

    def test_impact_target_must_exist(self):
        before = ImpactReport.objects.count()
        result = run_agent(
            "change_impact", self.user, self.project, self.snapshot,
            {
                "target_kind": "file",
                "target_key": "nope/missing.py",
                "proposed_change": "Something drastic",
                "depth": "",
            },
        )
        self.assertEqual(result.status, "error")
        self.assertEqual(ImpactReport.objects.count(), before)

    def test_impact_on_tax_module_reaches_dependents(self):
        result = run_agent(
            "change_impact", self.user, self.project, self.snapshot,
            {
                "target_kind": "file",
                "target_key": "billing/tax.py",
                "proposed_change": "Change the standard tax rate calculation",
                "depth": "",
            },
        )
        findings = result.data
        impacted = findings["direct"] + findings["transitive"]
        labels = {item["label"] for item in impacted}
        self.assertTrue(
            labels,
            "the tax module is imported by invoice.py, so dependents must exist",
        )


class RepositoryQaTests(AgentTestBase):
    def test_answer_is_grounded(self):
        result = run_agent(
            "repository_qa", self.user, self.project, self.snapshot,
            {"question": "Where is the invoice total calculated?", "history": []},
        )
        self.assertIn(result.status, ("ok", "insufficient_evidence"))
        self.assertTrue(result.data.get("answer"))
        self.assert_citations_valid(result.citations)

    def test_empty_question_rejected(self):
        result = run_agent(
            "repository_qa", self.user, self.project, self.snapshot,
            {"question": "", "history": []},
        )
        self.assertEqual(result.status, "error")

    def test_no_snapshot_rejected(self):
        with self.assertRaises(OrchestrationError):
            run_agent(
                "repository_qa", self.user, self.project, None,
                {"question": "what is this?", "history": []},
            )

    def test_unknown_task_type_rejected(self):
        with self.assertRaises(OrchestrationError):
            run_agent("not_a_task", self.user, self.project, self.snapshot, {})


class AgentRunAuditTests(AgentTestBase):
    def test_agent_runs_are_recorded(self):
        AgentRun.objects.all().delete()
        run_agent(
            "documentation", self.user, self.project, self.snapshot,
            {"scope": "project", "target": ""},
        )
        run = AgentRun.objects.filter(
            snapshot=self.snapshot, agent="documentation"
        ).first()
        self.assertIsNotNone(run)
        self.assertEqual(run.status, AgentRun.Status.SUCCEEDED)
        self.assertIsNotNone(run.duration_ms)
        self.assertTrue(run.provider)

    def test_provider_info_reports_honesty_flag(self):
        from django.test import override_settings

        info = provider_info()
        self.assertIn("name", info)
        self.assertIn("configured", info)
        self.assertIn("note", info)
        # The default test configuration is deterministic (no LLM configured).
        self.assertFalse(info["configured"])
        self.assertIn("never sent", info["note"])

        with override_settings(
            LLM_PROVIDER="openai-compatible",
            LLM_BASE_URL="https://llm.example.test/v1",
            LLM_API_KEY="test-key",
            LLM_MODEL="test-model",
        ):
            configured = provider_info()
            self.assertTrue(configured["configured"])
            self.assertEqual(configured["model"], "test-model")
            self.assertIn("LLM_BASE_URL", configured["note"])
            self.assertIn("retrieved", configured["note"])


class RetrievalEmbeddingMetadataTests(AgentTestBase):
    def test_provider_or_model_mismatch_skips_semantic_search(self):
        from apps.intelligence.retrieval import RetrievalService

        service = RetrievalService(self.project, self.snapshot)
        notes: list[str] = []
        service._semantic("invoice total", 5, notes)
        self.assertNotIn("Embedding model changed since indexing", " ".join(notes))

        original_provider = self.snapshot.embedding_provider
        self.snapshot.embedding_provider = "different-provider"
        notes = []
        results = service._semantic("invoice total", 5, notes)
        self.assertEqual(results, [])
        self.assertIn("Embedding model changed since indexing", " ".join(notes))

        self.snapshot.embedding_provider = original_provider
        self.snapshot.embedding_model = "different-model"
        notes = []
        results = service._semantic("invoice total", 5, notes)
        self.assertEqual(results, [])
        self.assertIn("Embedding model changed since indexing", " ".join(notes))


class ChatAgentTests(AgentTestBase):
    def test_chat_message_persisted_with_citations(self):
        from django.test import Client

        client = Client()
        client.force_login(self.user)
        response = client.post(
            f"/projects/{self.project.pk}/chat/",
            {"question": "Which files import the tax module?"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("session_id", payload)
        message = payload["message"]
        self.assertEqual(message["role"], "assistant")
        self.assertTrue(message["content"])
        self.assertIn(
            message["status"],
            (ChatMessage.Status.OK, ChatMessage.Status.INSUFFICIENT),
        )
        for citation in message["citations"]:
            self.assertIn("file_path", citation)

    def test_chat_rejects_tiny_question(self):
        from django.test import Client

        client = Client()
        client.force_login(self.user)
        response = client.post(
            f"/projects/{self.project.pk}/chat/",
            {"question": "ab"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(response.status_code, 400)


class GroundingTests(AgentTestBase):
    """Unrelated questions and foreign evidence must never produce answers."""

    def test_unrelated_question_reports_insufficient_evidence(self):
        result = run_agent(
            "repository_qa", self.user, self.project, self.snapshot,
            {
                "question": "What is the airspeed velocity of an unladen swallow?",
                "history": [],
            },
        )
        self.assertEqual(result.status, "insufficient_evidence")
        self.assertEqual(result.citations, [])
        self.assertIn("could not find evidence", result.data["answer"])

    def test_relevant_question_still_answered(self):
        result = run_agent(
            "repository_qa", self.user, self.project, self.snapshot,
            {"question": "Where is the invoice total calculated?", "history": []},
        )
        self.assertEqual(result.status, "ok")
        self.assertTrue(result.citations)

    def test_answers_never_cite_another_project(self):
        other_user = make_user("qa-other")
        other_project, _ = create_project(other_user, name="foreign-service")

        # Ask this project's agent about a file that only exists elsewhere.
        result = run_agent(
            "repository_qa", self.user, self.project, self.snapshot,
            {"question": "Show me foreign-service internals", "history": []},
        )
        own_paths = set(
            SourceFile.objects.filter(snapshot=self.snapshot).values_list(
                "relative_path", flat=True
            )
        )
        for citation in result.citations:
            with self.subTest(citation=citation):
                self.assertIn(citation["file_path"], own_paths)

    def test_citations_resolve_to_retrieved_chunks_only(self):
        """Dropped/invalid citation markers never reach the caller."""
        from apps.intelligence.citations import validate_citations

        result = run_agent(
            "repository_qa", self.user, self.project, self.snapshot,
            {"question": "How is tax applied to invoices?", "history": []},
        )
        if not result.citations:
            self.skipTest("no citations returned for this question")
        retrieved = {c["chunk_id"] for c in result.data.get("evidence", [])}
        for citation in result.citations:
            if "chunk_id" in citation:
                self.assertIn(citation["chunk_id"], retrieved)

        # A fabricated chunk id is rejected by the validator.
        valid, dropped = validate_citations(
            self.snapshot,
            [{"chunk_id": "does-not-exist", "file_path": "billing/invoice.py",
              "start_line": 1, "end_line": 2}],
            retrieved_ids=retrieved,
            require_retrieved=True,
        )
        self.assertEqual(valid, [])
        self.assertEqual(len(dropped), 1)


class CycleImpactTests(TestCase):
    """Impact analysis must terminate on circular imports and admit limits."""

    CYCLE = {
        "pkg/__init__.py": b"from . import a, b\n",
        "pkg/a.py": b"from . import b\n\n\ndef alpha():\n    return b.beta()\n",
        "pkg/b.py": b"from . import a\n\n\ndef beta():\n    return 1\n",
        "requirements.txt": b"requests==2.31.0\n",
    }

    @classmethod
    def setUpTestData(cls):
        from apps.ingestion.services.pipeline import run_ingestion_job
        from apps.projects.services import project_service

        cls.user = make_user("cycle-user")
        cls.project, cls.job = project_service.create_project(
            cls.user,
            {
                "name": "cycle-service",
                "source_type": "zip",
                "archive": zip_upload("cycle.zip", build_zip(cls.CYCLE)),
            },
        )
        run_ingestion_job(str(cls.job.pk))
        cls.project.refresh_from_db()
        cls.snapshot = cls.project.active_snapshot

    def test_impact_terminates_on_a_cycle(self):
        result = run_agent(
            "change_impact", self.user, self.project, self.snapshot,
            {
                "target_kind": "file",
                "target_key": "pkg/a.py",
                "proposed_change": "Rename alpha() to compute_total()",
                "depth": "",
            },
        )
        self.assertEqual(result.status, "ok")
        findings = result.data
        labels = {item["label"] for item in findings["direct"]}
        self.assertIn("pkg/b.py", labels)
        # The cycle returns to the target; the report must say so honestly.
        self.assertTrue(findings["uncertainty"])
        blob = str(findings).lower()
        self.assertIn("cycle", blob)
