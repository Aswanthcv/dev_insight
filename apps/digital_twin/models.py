"""Digital Twin models: files, symbols, graph nodes/edges, dependencies,
commits and semantic chunks.

Every row belongs to a snapshot; services always scope queries by snapshot
(and, transitively, by owning project/user).
"""
from __future__ import annotations

import uuid

from django.db import models


class SourceFile(models.Model):
    """One extracted source/document file inside a snapshot."""

    class Kind(models.TextChoices):
        SOURCE = "source", "Source"
        DOCUMENT = "document", "Document"
        MANIFEST = "manifest", "Manifest"
        CONFIG = "config", "Config"
        OTHER = "other", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    snapshot = models.ForeignKey(
        "projects.Snapshot", on_delete=models.CASCADE, related_name="files"
    )
    relative_path = models.CharField(max_length=500)
    language = models.CharField(max_length=32, default="text")
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.OTHER)
    size = models.BigIntegerField(default=0)
    line_count = models.PositiveIntegerField(default=0)
    content_hash = models.CharField(max_length=64, blank=True)
    storage_key = models.CharField(max_length=500, blank=True)
    parse_status = models.CharField(max_length=16, default="parsed")
    parse_error = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["relative_path"]
        constraints = [
            models.UniqueConstraint(
                fields=["snapshot", "relative_path"], name="unique_file_per_snapshot"
            )
        ]
        indexes = [
            models.Index(fields=["snapshot", "language"]),
            models.Index(fields=["snapshot", "kind"]),
        ]

    def __str__(self) -> str:
        return self.relative_path

    @property
    def directory(self) -> str:
        if "/" in self.relative_path:
            return self.relative_path.rsplit("/", 1)[0]
        return ""


class Symbol(models.Model):
    """A parsed code symbol (module, class, function, method, route)."""

    class Kind(models.TextChoices):
        MODULE = "module", "Module"
        CLASS = "class", "Class"
        FUNCTION = "function", "Function"
        METHOD = "method", "Method"
        ROUTE = "route", "Route"
        INTERFACE = "interface", "Interface"
        CONST = "const", "Constant"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    snapshot = models.ForeignKey(
        "projects.Snapshot", on_delete=models.CASCADE, related_name="symbols"
    )
    file = models.ForeignKey(
        SourceFile, on_delete=models.CASCADE, related_name="symbols"
    )
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="children",
    )
    name = models.CharField(max_length=255)
    qualified_name = models.CharField(max_length=500, db_index=True)
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.FUNCTION)
    signature = models.CharField(max_length=500, blank=True)
    docstring = models.TextField(blank=True)
    start_line = models.PositiveIntegerField()
    end_line = models.PositiveIntegerField()

    class Meta:
        ordering = ["start_line", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["snapshot", "qualified_name"],
                name="unique_symbol_qualified_name",
            ),
        ]
        indexes = [
            models.Index(fields=["snapshot", "kind"]),
            models.Index(fields=["file", "start_line"]),
        ]

    def __str__(self) -> str:
        return self.qualified_name


class GraphNode(models.Model):
    """A stable, snapshot-scoped node in the software relationship graph."""

    class Kind(models.TextChoices):
        FILE = "file", "File"
        SYMBOL = "symbol", "Symbol"
        PACKAGE = "package", "Package"
        EXTERNAL = "external", "External module"
        UNRESOLVED = "unresolved", "Unresolved reference"
        ROUTE = "route", "Route"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    snapshot = models.ForeignKey(
        "projects.Snapshot", on_delete=models.CASCADE, related_name="graph_nodes"
    )
    node_key = models.CharField(max_length=300)  # e.g. "symbol:<uuid>"
    kind = models.CharField(max_length=16, choices=Kind.choices)
    label = models.CharField(max_length=300)
    path = models.CharField(max_length=500, blank=True)
    symbol = models.ForeignKey(
        Symbol, null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    file = models.ForeignKey(
        SourceFile, null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    meta = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["kind", "label"]
        constraints = [
            models.UniqueConstraint(
                fields=["snapshot", "node_key"], name="unique_node_key_per_snapshot"
            )
        ]
        indexes = [models.Index(fields=["snapshot", "kind"])]

    def __str__(self) -> str:
        return f"{self.kind}:{self.label}"


class GraphEdge(models.Model):
    """A typed, evidenced relationship between two graph nodes."""

    class Type(models.TextChoices):
        CONTAINS = "CONTAINS", "Contains"
        IMPORTS = "IMPORTS", "Imports"
        CALLS = "CALLS", "Calls"
        INHERITS = "INHERITS", "Inherits"
        DEPENDS_ON = "DEPENDS_ON", "Depends on"
        DEFINES_ROUTE = "DEFINES_ROUTE", "Defines route"
        REFERENCES = "REFERENCES", "References"

    class Verification(models.TextChoices):
        VERIFIED = "verified", "Statically verified"
        INFERRED = "inferred", "Inferred"
        UNRESOLVED = "unresolved", "Unresolved"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    snapshot = models.ForeignKey(
        "projects.Snapshot", on_delete=models.CASCADE, related_name="graph_edges"
    )
    source = models.ForeignKey(
        GraphNode, on_delete=models.CASCADE, related_name="outgoing_edges"
    )
    target = models.ForeignKey(
        GraphNode, on_delete=models.CASCADE, related_name="incoming_edges"
    )
    type = models.CharField(max_length=16, choices=Type.choices, db_index=True)
    verification = models.CharField(
        max_length=12,
        choices=Verification.choices,
        default=Verification.VERIFIED,
        db_index=True,
    )
    confidence = models.FloatField(default=1.0)
    evidence = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["type", "source__label"]
        constraints = [
            models.UniqueConstraint(
                fields=["snapshot", "source", "target", "type"],
                name="unique_edge_per_snapshot",
            )
        ]
        indexes = [
            models.Index(fields=["snapshot", "type"]),
            models.Index(fields=["snapshot", "verification"]),
        ]

    def __str__(self) -> str:
        return f"{self.source.label} -{self.type}-> {self.target.label}"


class Dependency(models.Model):
    """A declared dependency extracted from a manifest."""

    class Ecosystem(models.TextChoices):
        PYPI = "pypi", "PyPI"
        NPM = "npm", "npm"
        OTHER = "other", "Other"

    class Kind(models.TextChoices):
        RUNTIME = "runtime", "Runtime"
        DEV = "dev", "Development"
        PEER = "peer", "Peer"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    snapshot = models.ForeignKey(
        "projects.Snapshot", on_delete=models.CASCADE, related_name="dependencies"
    )
    package = models.CharField(max_length=200)
    version_constraint = models.CharField(max_length=120, blank=True)
    manifest_path = models.CharField(max_length=500)
    ecosystem = models.CharField(
        max_length=8, choices=Ecosystem.choices, default=Ecosystem.OTHER
    )
    kind = models.CharField(max_length=8, choices=Kind.choices, default=Kind.RUNTIME)

    class Meta:
        ordering = ["package"]
        constraints = [
            models.UniqueConstraint(
                fields=["snapshot", "package", "manifest_path", "kind"],
                name="unique_dependency_per_snapshot",
            )
        ]
        indexes = [models.Index(fields=["snapshot", "package"])]

    def __str__(self) -> str:
        return self.package


class Commit(models.Model):
    """A git commit captured from repository history (when available)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    snapshot = models.ForeignKey(
        "projects.Snapshot", on_delete=models.CASCADE, related_name="commits"
    )
    sha = models.CharField(max_length=40)
    author = models.CharField(max_length=200, blank=True)
    timestamp = models.DateTimeField()
    subject = models.CharField(max_length=300)
    body = models.TextField(blank=True)

    class Meta:
        ordering = ["-timestamp"]
        constraints = [
            models.UniqueConstraint(
                fields=["snapshot", "sha"], name="unique_commit_per_snapshot"
            )
        ]
        indexes = [models.Index(fields=["snapshot", "-timestamp"])]

    def __str__(self) -> str:
        return f"{self.sha[:8]} {self.subject}"


class CodeChunk(models.Model):
    """A bounded, symbol-aware text chunk ready for embedding and retrieval."""

    class Kind(models.TextChoices):
        SYMBOL = "symbol", "Symbol"
        REGION = "region", "File region"
        DOCUMENT = "document", "Document"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    snapshot = models.ForeignKey(
        "projects.Snapshot", on_delete=models.CASCADE, related_name="chunks"
    )
    file = models.ForeignKey(
        SourceFile, on_delete=models.CASCADE, related_name="chunks"
    )
    symbol = models.ForeignKey(
        Symbol, null=True, blank=True, on_delete=models.CASCADE, related_name="chunks"
    )
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.REGION)
    text = models.TextField()
    start_line = models.PositiveIntegerField()
    end_line = models.PositiveIntegerField()
    vector_id = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["file__relative_path", "start_line"]
        indexes = [
            models.Index(fields=["snapshot", "file"]),
        ]

    def __str__(self) -> str:
        return f"{self.file.relative_path}:{self.start_line}-{self.end_line}"

    @property
    def citation(self) -> dict:
        return {
            "chunk_id": str(self.pk),
            "file_path": self.file.relative_path,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "symbol": self.symbol.qualified_name if self.symbol_id else "",
        }
