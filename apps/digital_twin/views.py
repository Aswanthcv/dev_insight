"""Digital Twin views: Explorer, entity tables, architecture visualisation
and scoped JSON endpoints."""
from __future__ import annotations

import logging
from pathlib import Path

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.projects.presentation import project_section_context
from apps.projects.services.access import get_owned_project, get_owned_snapshot

from .models import CodeChunk, Commit, Dependency, GraphEdge, GraphNode, SourceFile, Symbol
from .services import graph as graph_service

logger = logging.getLogger("devinsight.digital_twin")

MAX_GRAPH_NODES = 400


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
    query = (request.GET.get("q") or "").strip()
    kind = (request.GET.get("kind") or "").strip()
    page_number = request.GET.get("page", "1")

    rows = []
    page_obj = None
    total = 0

    if snapshot is not None:
        if tab == "files":
            qs = SourceFile.objects.filter(snapshot=snapshot)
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
                "source", "target"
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
            ).select_related("source", "target")
            if query:
                qs = qs.filter(
                    Q(source__label__icontains=query)
                    | Q(target__label__icontains=query)
                )
            total = qs.count()
            paginator = Paginator(qs.order_by("source__label"), 50)
            page_obj = paginator.get_page(page_number)
            rows = page_obj.object_list

    tabs = [
        ("files", "Files"),
        ("symbols", "Symbols"),
        ("edges", "Relationships"),
        ("dependencies", "Dependencies"),
        ("commits", "Commits"),
        ("unresolved", "Unresolved"),
    ]
    kind_choices = []
    if snapshot is not None:
        if tab == "files":
            kind_choices = SourceFile.Kind.choices
        elif tab == "symbols":
            kind_choices = Symbol.Kind.choices
        elif tab == "edges":
            kind_choices = GraphEdge.Type.choices

    return render(
        request,
        "digital_twin/twin.html",
        {
            "project": project,
            "snapshot": snapshot,
            "tab": tab,
            "tabs": tabs,
            "query": query,
            "active_kind": kind,
            "kind_choices": kind_choices,
            "rows": rows,
            "page_obj": page_obj,
            "total": total,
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
    if snapshot is not None:
        qs = GraphEdge.objects.filter(snapshot=snapshot).select_related(
            "source", "target"
        )
        if selected_types:
            qs = qs.filter(type__in=selected_types)
        paginator = Paginator(qs.order_by("type"), 50)
        table_page = paginator.get_page(request.GET.get("page", "1"))
        table_rows = table_page.object_list

    return render(
        request,
        "digital_twin/architecture.html",
        {
            "project": project,
            "snapshot": snapshot,
            "edge_types": edge_types,
            "selected_types": selected_types,
            "table_rows": table_rows,
            "table_page": table_page,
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

    edge_qs = GraphEdge.objects.filter(snapshot=snapshot).select_related(
        "source", "target"
    )
    if selected:
        edge_qs = edge_qs.filter(type__in=selected)

    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    for edge in edge_qs.order_by("type"):
        if len(edges) >= limit:
            break
        src, tgt = edge.source, edge.target
        for node in (src, tgt):
            if node.node_key not in nodes:
                nodes[node.node_key] = {
                    "id": node.node_key,
                    "kind": node.kind,
                    "label": node.label,
                    "path": node.path,
                    "meta": node.meta or {},
                }
        edges.append(
            {
                "source": src.node_key,
                "target": tgt.node_key,
                "type": edge.type,
                "verification": edge.verification,
            }
        )

    node_list = list(nodes.values())
    if query:
        matched = {
            n["id"]
            for n in node_list
            if query in n["label"].lower() or query in (n["path"] or "").lower()
        }
        keep = set(matched)
        for edge in edges:
            if edge["source"] in matched or edge["target"] in matched:
                keep.add(edge["source"])
                keep.add(edge["target"])
        node_list = [n for n in node_list if n["id"] in keep]
        id_set = {n["id"] for n in node_list}
        edges = [
            e for e in edges if e["source"] in id_set and e["target"] in id_set
        ]

    truncated = len(node_list) >= limit
    return JsonResponse(
        {
            "snapshot": str(snapshot.pk),
            "nodes": node_list[: limit * 2],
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
