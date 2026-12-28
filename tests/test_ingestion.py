"""Ingestion pipeline: fixture ZIP → parsed, indexed, activated snapshot."""
from __future__ import annotations

import io
import zipfile

from django.test import TestCase

from apps.digital_twin.models import (
    CodeChunk,
    Commit,
    Dependency,
    GraphEdge,
    GraphNode,
    SourceFile,
    Symbol,
)
from apps.intelligence.models import GeneratedDocument  # noqa: F401  (cascade scope)
from apps.projects.models import IngestionJob, Project, Snapshot
from apps.projects.services.ingest_source import (
    IngestionValidationError,
    validate_github_url,
    validate_zip_archive,
)

from .helpers import build_zip, create_project, make_user, zip_upload


class IngestionPipelineTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user("ingester")
        cls.project, cls.job = create_project(cls.user)

    def test_job_succeeded(self):
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, IngestionJob.Status.SUCCEEDED)
        self.assertEqual(self.job.progress, 100)
        self.assertEqual(self.job.stage, IngestionJob.Stage.DONE)

    def test_snapshot_activated(self):
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.READY)
        snapshot = self.project.active_snapshot
        self.assertIsNotNone(snapshot)
        self.assertEqual(snapshot.status, Snapshot.Status.READY)
        self.assertIsNotNone(snapshot.completed_at)

    def test_source_files_enumerated(self):
        snapshot = self.project.active_snapshot
        paths = set(
            SourceFile.objects.filter(snapshot=snapshot).values_list(
                "relative_path", flat=True
            )
        )
        self.assertIn("billing/invoice.py", paths)
        self.assertIn("web/cart.js", paths)
        self.assertIn("README.md", paths)

    def test_python_symbols_parsed(self):
        snapshot = self.project.active_snapshot
        names = set(
            Symbol.objects.filter(snapshot=snapshot).values_list("name", flat=True)
        )
        self.assertIn("Invoice", names)
        self.assertIn("build_invoice", names)
        self.assertIn("apply_tax", names)

    def test_graph_edges_created_with_evidence(self):
        snapshot = self.project.active_snapshot
        edge = (
            GraphEdge.objects.filter(
                snapshot=snapshot, source__label__icontains="invoice"
            )
            .select_related("source", "target")
            .first()
        )
        self.assertIsNotNone(edge)
        self.assertTrue(edge.evidence, "every edge must carry evidence")
        self.assertIn("file", edge.evidence[0])
        self.assertIn("line", edge.evidence[0])

    def test_import_edge_is_verified(self):
        snapshot = self.project.active_snapshot
        self.assertTrue(
            GraphEdge.objects.filter(
                snapshot=snapshot, type="IMPORTS", verification="verified"
            ).exists()
        )

    def test_graph_nodes_exist(self):
        snapshot = self.project.active_snapshot
        self.assertGreater(GraphNode.objects.filter(snapshot=snapshot).count(), 3)

    def test_manifest_dependencies_extracted(self):
        snapshot = self.project.active_snapshot
        packages = set(
            Dependency.objects.filter(snapshot=snapshot).values_list(
                "package", flat=True
            )
        )
        self.assertIn("eslint", packages)

    def test_chunks_created_and_indexed(self):
        snapshot = self.project.active_snapshot
        chunks = CodeChunk.objects.filter(snapshot=snapshot)
        self.assertGreater(chunks.count(), 0)
        self.assertTrue(all(c.file_id for c in chunks[:5]))

    def test_metrics_recorded(self):
        snapshot = self.project.active_snapshot
        metrics = snapshot.metrics
        self.assertGreater(metrics["files"], 5)
        self.assertGreater(metrics["symbols_total"], 3)
        self.assertGreater(metrics["graph_nodes"], 0)
        self.assertIn("languages", metrics)
        language_names = {lang["name"] for lang in metrics["languages"]}
        self.assertTrue({"python", "javascript"} & language_names)

    def test_embeddings_recorded(self):
        snapshot = self.project.active_snapshot
        self.assertTrue(snapshot.embedding_provider)
        self.assertTrue(snapshot.embedding_model)

    def test_no_git_history_without_repository(self):
        snapshot = self.project.active_snapshot
        # The fixture is a plain folder, so no commits are captured.
        self.assertEqual(Commit.objects.filter(snapshot=snapshot).count(), 0)

    def test_idempotent_rerun_resets_snapshot(self):
        from apps.projects.services import project_service

        job = project_service.start_reindex(self.project)
        project_service_explicit_run(job)
        job.refresh_from_db()
        self.assertEqual(job.status, IngestionJob.Status.SUCCEEDED)
        self.project.refresh_from_db()
        self.assertEqual(self.project.snapshots.count(), 2)
        self.assertEqual(self.project.active_snapshot.revision, 2)


def project_service_explicit_run(job) -> None:
    from apps.ingestion.services.pipeline import run_ingestion_job

    run_ingestion_job(str(job.pk))


class IngestionSecurityTests(TestCase):
    def test_path_traversal_zip_rejected(self):
        payload = build_zip({"../../etc/passwd": b"root:x:0:0\n"})
        with self.assertRaises(IngestionValidationError):
            validate_zip_archive("00000000-0000-0000-0000-000000000001",
                                 zip_upload(payload=payload))

    def test_absolute_path_zip_rejected(self):
        payload = build_zip({"/etc/shadow": b"nope"})
        with self.assertRaises(IngestionValidationError):
            validate_zip_archive("00000000-0000-0000-0000-000000000002",
                                 zip_upload(payload=payload))

    def test_empty_zip_rejected(self):
        with self.assertRaises(IngestionValidationError):
            validate_zip_archive("00000000-0000-0000-0000-000000000003",
                                 zip_upload(payload=b""))

    def test_non_zip_rejected(self):
        with self.assertRaises(IngestionValidationError):
            validate_zip_archive(
                "00000000-0000-0000-0000-000000000004",
                zip_upload(name="not-a-zip.zip", payload=b"PK\x03\x04garbage"),
            )

    def test_symlink_zip_rejected(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            info = zipfile.ZipInfo("link")
            info.external_attr = (0o120777 << 16)
            archive.writestr(info, "/etc/passwd")
        with self.assertRaises(IngestionValidationError):
            validate_zip_archive("00000000-0000-0000-0000-000000000005",
                                 zip_upload(payload=buffer.getvalue()))


class GithubUrlValidationTests(TestCase):
    def test_valid_https_url_normalised(self):
        self.assertEqual(
            validate_github_url("https://github.com/owner/repo"),
            "https://github.com/owner/repo",
        )
        self.assertEqual(
            validate_github_url("https://github.com/owner/repo.git"),
            "https://github.com/owner/repo.git",
        )

    def test_rejects_http(self):
        with self.assertRaises(IngestionValidationError):
            validate_github_url("http://github.com/owner/repo")

    def test_rejects_credentials(self):
        with self.assertRaises(IngestionValidationError):
            validate_github_url("https://user:pass@github.com/owner/repo")

    def test_rejects_non_github_host(self):
        with self.assertRaises(IngestionValidationError):
            validate_github_url("https://gitlab.com/owner/repo")

    def test_rejects_host_lookalike(self):
        with self.assertRaises(IngestionValidationError):
            validate_github_url("https://github.com.evil.example/owner/repo")

    def test_rejects_query_and_fragment(self):
        with self.assertRaises(IngestionValidationError):
            validate_github_url("https://github.com/owner/repo?tab=readme")
        with self.assertRaises(IngestionValidationError):
            validate_github_url("https://github.com/owner/repo#frag")

    def test_rejects_deep_path(self):
        with self.assertRaises(IngestionValidationError):
            validate_github_url("https://github.com/owner/repo/tree/main")

    def test_rejects_empty(self):
        with self.assertRaises(IngestionValidationError):
            validate_github_url("")
