"""Digital Twin views: Explorer, entity tables, architecture visualisation
and scoped JSON endpoints."""
from __future__ import annotations

import logging
from pathlib import Path

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.projects.presentation import (
    format_timestamp,
    project_section_context,
)
from apps.projects.services.access import get_owned_project, get_owned_snapshot
from apps.intelligence.orchestration import provider_info

from . import presentation
from .models import CodeChunk, Commit, Dependency, GraphEdge, GraphNode, SourceFile, Symbol
from .services import graph as graph_service

logger = logging.getLogger("devinsight.digital_twin")

MAX_GRAPH_NODES = settings.GRAPH_MAX_NODES

TWIN_TABS = (
    ("files", "Files"),
    ("symbols", "Symbols"),
    ("edges", "Relationships"),
    ("dependencies", "Dependencies"),
    ("commits", "Commits"),
    ("unresolved", "Unresolved"),
)
TWIN_TAB_KEYS = {key for key, _ in TWIN_TABS}


def _snapshot_or_none(project, request):
    snapshot_id = request.GET.get("snapshot") or request.POST.get("snapshot")
    if snapshot_id in (None, "", "active"):
        return project.active_snapshot, False
    try:
        return get_owned_snapshot(project, snapshot_id), True
    except Http404:
        return None, True


# --------------------------------------------------------------------------- #
# Explorer
# --------------------------------------------------------------------------- #
@login_required
@require_GET
def explorer(request, project_id):
    project = get_owned_project(project_id, request.user)
    snapshot, explicit = _snapshot_or_none(project, request)
    context = {
        "project": project,
        "snapshot": snapshot,
        "explicit_snapshot": explicit,
        "provider": provider_info(),
        **project_section_context(project, "explorer", "Explorer"),
    }

    if snapshot is None:
        return render(request, "digital_twin/explorer.html", {
            **context,
            "no_snapshot": True,
        })

    file_path = (request.GET.get("file") or "").strip()
    file_obj = None
    content = ""
    lines: list[str] = []
    truncated_lines = False
    symbols = []
    parse_error = ""
    max_display_lines = 4000
    if file_path:
        file_obj = SourceFile.objects.filter(
            snapshot=snapshot, relative_path=file_path
        ).first()
        if file_obj is None:
            raise Http404("File not found in this snapshot")
        storage_root = Path(settings.PRIVATE_ROOT) / "projects" / str(
            project.pk
        ) / f"snap_{str(snapshot.pk).replace('-', '')}"
        target = (storage_root / file_path).resolve()
        try:
            target.relative_to(storage_root.resolve())
        except ValueError:
            raise Http404("File not found in this snapshot")
        try:
            raw = target.read_bytes()
            if b"\x00" in raw[:8192]:
                content = ""
                parse_error = "Binary file — content is not displayed."
            else:
                text = raw.decode("utf-8", errors="replace")
                # Cap payload for very large files; the viewer scrolls.
                max_chars = 400_000
                content = text[:max_chars]
                if len(text) > max_chars:
                    parse_error = (
                        f"File truncated for display "
                        f"({len(text):,} characters total)."
                    )
        except OSError:
            parse_error = "File could not be read from storage."
        all_lines = content.splitlines()
        lines = all_lines[:max_display_lines]
        truncated_lines = len(all_lines) > max_display_lines
        if truncated_lines:
            note = f"Showing the first {max_display_lines:,} of {len(all_lines):,} lines."
            parse_error = f"{parse_error} {note}".strip()
        symbols = list(
            file_obj.symbols.order_by("start_line")[:400]
        )
        highlight_line = int(request.GET.get("line") or 0)
    else:
        highlight_line = 0

    file_total = snapshot.files.count()
    symbol_total = snapshot.symbols.count()
    return render(
        request,
        "digital_twin/explorer.html",
        {
            **context,
            "file": file_obj,
            "content": content,
            "lines": lines,
            "truncated_lines": truncated_lines,
            "symbols": symbols,
            "parse_error": parse_error,
            "highlight_line": highlight_line,
            "file_path": file_path,
            "file_total": file_total,
            "symbol_total": symbol_total,
        },
    )


@login_required
@require_GET
def api_tree(request, project_id):
    project = get_owned_project(project_id, request.user)
    snapshot, _ = _snapshot_or_none(project, request)
    if snapshot is None:
        return JsonResponse({"children": [], "snapshot": None})
    tree = graph_service.build_file_tree(snapshot)
    path = (request.GET.get("path") or "").strip().strip("/")
    children = graph_service.tree_children(tree, path)
    return JsonResponse(
        {"path": path, "children": children, "snapshot": str(snapshot.pk)}
    )


@login_required
@require_GET
def api_file(request, project_id):
    project = get_owned_project(project_id, request.user)
    snapshot, _ = _snapshot_or_none(project, request)
    if snapshot is None:
        raise Http404("No snapshot")
    file_path = (request.GET.get("path") or "").strip()
    file_obj = SourceFile.objects.filter(
        snapshot=snapshot, relative_path=file_path
    ).first()
    if file_obj is None:
        raise Http404("File not found in this snapshot")
    storage_root = Path(settings.PRIVATE_ROOT) / "projects" / str(project.pk) / (
        f"snap_{str(snapshot.pk).replace('-', '')}"
    )
    target = (storage_root / file_path).resolve()
    try:
        target.relative_to(storage_root.resolve())
    except ValueError:
        raise Http404("File not found in this snapshot")
    try:
        raw = target.read_bytes()
    except OSError:
        raise Http404("File could not be read")
    is_binary = b"\x00" in raw[:8192]
    content = "" if is_binary else raw.decode("utf-8", errors="replace")[:400_000]
    symbols = [
        {
            "name": s.name,
            "kind": s.kind,
            "qualified_name": s.qualified_name,
            "start_line": s.start_line,
            "end_line": s.end_line,
            "signature": s.signature,
        }
        for s in file_obj.symbols.order_by("start_line")[:400]
    ]
    return JsonResponse(
        {
            "path": file_obj.relative_path,
            "language": file_obj.language,
            "kind": file_obj.kind,
            "size": file_obj.size,
            "line_count": file_obj.line_count,
            "parse_status": file_obj.parse_status,
            "parse_error": file_obj.parse_error,
            "binary": is_binary,
            "content": content,
            "symbols": symbols,
        }
    )


# --------------------------------------------------------------------------- #
# Digital Twin tables
# --------------------------------------------------------------------------- #
@login_required
def twin(request, project_id):
    project = get_owned_project(project_id, request.user)
    snapshot, _ = _snapshot_or_none(project, request)
    tab = request.GET.get("tab", "files")
    if tab not in TWIN_TAB_KEYS:
        tab = "files"
    query = (request.GET.get("q") or "").strip()
    kind = (request.GET.get("kind") or "").strip()
    page_number = request.GET.get("page", "1")

    rows = []
    page_obj = None
    total = 0

    if snapshot is not None:
        if tab == "files":
            qs = SourceFile.objects.filter(snapshot=snapshot).annotate(
                symbol_count=Count("symbols")
            )
            if query:
                qs = qs.filter(relative_path__icontains=query)
            if kind:
                qs = qs.filter(kind=kind)
            total = qs.count()
            paginator = Paginator(qs.order_by("relative_path"), 50)
            page_obj = paginator.get_page(page_number)
            rows = page_obj.object_list
        elif tab == "symbols":
            qs = Symbol.objects.filter(snapshot=snapshot).select_related("file")
            if query:
                qs = qs.filter(
                    Q(qualified_name__icontains=query) | Q(name__icontains=query)
                )
            if kind:
                qs = qs.filter(kind=kind)
            total = qs.count()
            paginator = Paginator(qs.order_by("qualified_name"), 50)
            page_obj = paginator.get_page(page_number)
            rows = page_obj.object_list
        elif tab == "edges":
            qs = GraphEdge.objects.filter(snapshot=snapshot).select_related(
                "source",
                "target",
                "source__file",
                "target__file",
                "source__symbol",
                "target__symbol",
            )
            if query:
                qs = qs.filter(
                    Q(source__label__icontains=query)
                    | Q(target__label__icontains=query)
                )
            if kind:
                qs = qs.filter(type=kind)
            total = qs.count()
            paginator = Paginator(qs.order_by("type", "source__label"), 50)
            page_obj = paginator.get_page(page_number)
            rows = page_obj.object_list
        elif tab == "dependencies":
            qs = Dependency.objects.filter(snapshot=snapshot)
            if query:
                qs = qs.filter(package__icontains=query)
            total = qs.count()
            paginator = Paginator(qs.order_by("package"), 50)
            page_obj = paginator.get_page(page_number)
            rows = page_obj.object_list
        elif tab == "commits":
            qs = Commit.objects.filter(snapshot=snapshot)
            if query:
                qs = qs.filter(
                    Q(subject__icontains=query)
                    | Q(author__icontains=query)
                    | Q(sha__icontains=query)
                )
            total = qs.count()
            paginator = Paginator(qs.order_by("-timestamp"), 50)
            page_obj = paginator.get_page(page_number)
            rows = page_obj.object_list
        elif tab == "unresolved":
            qs = GraphEdge.objects.filter(
                snapshot=snapshot, verification="unresolved"
            ).select_related(
                "source",
                "target",
                "source__file",
                "target__file",
                "source__symbol",
                "target__symbol",
            )
            if query:
                qs = qs.filter(
                    Q(source__label__icontains=query)
                    | Q(target__label__icontains=query)
                )
            total = qs.count()
            paginator = Paginator(qs.order_by("source__label"), 50)
            page_obj = paginator.get_page(page_number)
            rows = page_obj.object_list

    kind_choices = []
    if snapshot is not None:
        if tab == "files":
            kind_choices = SourceFile.Kind.choices
        elif tab == "symbols":
            kind_choices = Symbol.Kind.choices
        elif tab == "edges":
            kind_choices = GraphEdge.Type.choices

    row_list = list(rows)
    tab_info = presentation.build_twin_tabs(snapshot)
    inspector_payload = {"items": []}
    snapshot_meta = None
    tab_label = dict(TWIN_TABS).get(tab, "Files")
    if snapshot is not None:
        inspector_payload = {
            "items": presentation.build_twin_inspector_items(project, tab, row_list),
        }
        counts = tab_info["tab_counts"]
        snapshot_meta = {
            "revision": snapshot.revision,
            "created": format_timestamp(snapshot.created_at),
            "completed": (
                format_timestamp(snapshot.completed_at)
                if snapshot.completed_at
                else ""
            ),
            "parser_version": snapshot.parser_version or "",
            "parser_coverage": tab_info["parser_coverage"],
            "totals": {
                "files": counts["files"],
                "symbols": counts["symbols"],
                "edges": counts["edges"],
                "dependencies": counts["dependencies"],
                "commits": counts["commits"],
                "unresolved": counts["unresolved"],
            },
        }

    return render(
        request,
        "digital_twin/twin.html",
        {
            "project": project,
            "snapshot": snapshot,
            "snapshot_meta": snapshot_meta,
            "tab": tab,
            "tab_label": tab_label,
            "tabs": tab_info["tabs"],
            "parser_coverage": tab_info["parser_coverage"],
            "query": query,
            "active_kind": kind,
            "kind_choices": kind_choices,
            "rows": row_list,
            "page_obj": page_obj,
            "total": total,
            "inspector_payload": inspector_payload,
            **project_section_context(project, "twin", "Digital twin"),
        },
    )


# --------------------------------------------------------------------------- #
# Architecture
# --------------------------------------------------------------------------- #
@login_required
def architecture(request, project_id):
    project = get_owned_project(project_id, request.user)
    snapshot, _ = _snapshot_or_none(project, request)
    edge_types = list(GraphEdge.Type.values)
    selected_types = [
        t for t in (request.GET.get("types") or "").split(",") if t in edge_types
    ]
    table_rows = []
    table_page = None
    selected_edge_total = 0
    if snapshot is not None:
        qs = GraphEdge.objects.filter(snapshot=snapshot).select_related(
            "source", "target"
        )
        if selected_types:
            qs = qs.filter(type__in=selected_types)
        selected_edge_total = qs.count()
        paginator = Paginator(qs.order_by("type"), 50)
        table_page = paginator.get_page(request.GET.get("page", "1"))
        table_rows = table_page.object_list

    arch_model = presentation.build_architecture_model(snapshot)
    edge_type_filters = [
        {
            **row,
            "checked": (not selected_types) or row["value"] in selected_types,
        }
        for row in arch_model["edge_type_rows"]
    ]

    return render(
        request,
        "digital_twin/architecture.html",
        {
            "project": project,
            "snapshot": snapshot,
            "edge_types": edge_types,
            "edge_type_filters": edge_type_filters,
            "selected_types": selected_types,
            "table_rows": table_rows,
            "table_page": table_page,
            "selected_edge_total": selected_edge_total,
            "legend_kinds": arch_model["legend_kinds"],
            "verification_legend": arch_model["verification_legend"],
            "max_graph_nodes": MAX_GRAPH_NODES,
            **project_section_context(project, "architecture", "Architecture"),
        },
    )


@login_required
@require_GET
def api_graph(request, project_id):
    """Capped graph subset for the D3 visualisation."""
    project = get_owned_project(project_id, request.user)
    snapshot, _ = _snapshot_or_none(project, request)
    if snapshot is None:
        return JsonResponse({"nodes": [], "edges": [], "snapshot": None})

    edge_types = list(GraphEdge.Type.values)
    selected = [
        t for t in (request.GET.get("types") or "").split(",") if t in edge_types
    ]
    query = (request.GET.get("q") or "").strip().lower()
    limit = min(
        int(request.GET.get("limit") or MAX_GRAPH_NODES), MAX_GRAPH_NODES * 2
    )

    node_qs = GraphNode.objects.filter(snapshot=snapshot)
    edge_qs = GraphEdge.objects.filter(snapshot=snapshot).select_related(
        "source", "target"
    )
    if selected:
        edge_qs = edge_qs.filter(type__in=selected)

    nodes: dict[str, dict] = {}
    edges: list[dict] = []

    def add_node(node) -> None:
        if node.node_key not in nodes:
            nodes[node.node_key] = {
                "id": node.node_key,
                "kind": node.kind,
                "label": node.label,
                "path": node.path,
                "meta": node.meta or {},
            }

    def add_edge(edge) -> None:
        edges.append(
            {
                "source": edge.source.node_key,
                "target": edge.target.node_key,
                "type": edge.type,
                "verification": edge.verification,
            }
        )

    truncated = False
    if query:
        matched = list(
            node_qs.filter(
                Q(label__icontains=query) | Q(path__icontains=query)
            ).order_by("kind", "label", "node_key")[:limit]
        )
        for node in matched:
            add_node(node)
        # Keep neighbours of matched nodes so the highlighted area has context.
        for edge in edge_qs.order_by("type"):
            if len(edges) >= limit:
                truncated = True
                break
            src, tgt = edge.source, edge.target
            if src.node_key in nodes or tgt.node_key in nodes:
                add_node(src)
                add_node(tgt)
                add_edge(edge)
    else:
        total_nodes = node_qs.count()
        for node in node_qs.order_by("kind", "label", "node_key")[: limit * 2]:
            add_node(node)
        for edge in edge_qs.order_by("type"):
            if len(edges) >= limit:
                truncated = True
                break
            src, tgt = edge.source, edge.target
            if src.node_key in nodes and tgt.node_key in nodes:
                add_edge(edge)
        if total_nodes > len(nodes):
            truncated = True

    node_list = list(nodes.values())
    return JsonResponse(
        {
            "snapshot": str(snapshot.pk),
            "nodes": node_list,
            "edges": edges,
            "truncated": truncated,
            "max_nodes": MAX_GRAPH_NODES,
        }
    )


@login_required
@require_GET
def api_node(request, project_id):
    project = get_owned_project(project_id, request.user)
    snapshot, _ = _snapshot_or_none(project, request)
    if snapshot is None:
        raise Http404("No snapshot")
    node_key = (request.GET.get("key") or "").strip()
    detail = graph_service.node_detail(snapshot, node_key)
    if detail is None:
        raise Http404("Node not found")
    return JsonResponse(detail)


@login_required
@require_GET
def api_search(request, project_id):
    """Typeahead search over files and symbols (impact/explain selectors)."""
    project = get_owned_project(project_id, request.user)
    snapshot, _ = _snapshot_or_none(project, request)
    if snapshot is None:
        return JsonResponse({"results": []})
    query = (request.GET.get("q") or "").strip()
    if len(query) < 2:
        return JsonResponse({"results": []})
    results = []
    for file_obj in SourceFile.objects.filter(
        snapshot=snapshot, relative_path__icontains=query
    )[:8]:
        results.append(
            {
                "kind": "file",
                "key": file_obj.relative_path,
                "label": file_obj.relative_path,
                "detail": f"{file_obj.language} · {file_obj.line_count} lines",
            }
        )
    for sym in Symbol.objects.filter(snapshot=snapshot).filter(
        Q(qualified_name__icontains=query) | Q(name__icontains=query)
    ).select_related("file")[:12]:
        results.append(
            {
                "kind": "symbol",
                "key": sym.qualified_name,
                "label": sym.qualified_name,
                "detail": (
                    f"{sym.kind} · {sym.file.relative_path}:"
                    f"{sym.start_line}-{sym.end_line}"
                ),
            }
        )
    return JsonResponse({"results": results})
