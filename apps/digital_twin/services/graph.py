"""NetworkX analysis layer over persisted graph edges.

The relational ``GraphEdge`` rows remain authoritative; this module builds an
in-memory graph per request/job for traversal, metrics and impact analysis.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import networkx as nx
from django.conf import settings

from ..models import GraphEdge, GraphNode, SourceFile, Symbol

EDGE_WEIGHTS = {
    "CALLS": 3.0,
    "INHERITS": 3.0,
    "IMPORTS": 2.0,
    "DEPENDS_ON": 2.0,
    "REFERENCES": 2.0,
    "DEFINES_ROUTE": 1.5,
    "CONTAINS": 1.0,
}


def build_graph(snapshot) -> nx.DiGraph:
    """Build a directed graph: ``source -> target`` means source uses target."""
    graph = nx.DiGraph()
    for node in GraphNode.objects.filter(snapshot=snapshot):
        graph.add_node(
            node.node_key,
            id=str(node.pk),
            kind=node.kind,
            label=node.label,
            path=node.path,
            meta=node.meta or {},
        )
    for edge in GraphEdge.objects.filter(snapshot=snapshot).select_related(
        "source", "target"
    ):
        if edge.source.node_key in graph and edge.target.node_key in graph:
            graph.add_edge(
                edge.source.node_key,
                edge.target.node_key,
                type=edge.type,
                verification=edge.verification,
                confidence=edge.confidence,
                evidence=edge.evidence or [],
                edge_id=str(edge.pk),
            )
    return graph


def resolve_target_node(snapshot, target_kind: str, target_key: str) -> GraphNode | None:
    """Resolve a user-supplied target (file path / qualified name) to a node."""
    target_key = (target_key or "").strip()
    if not target_key:
        return None
    if target_kind == "file":
        file_obj = (
            SourceFile.objects.filter(snapshot=snapshot, relative_path=target_key)
            .first()
        )
        if file_obj is None:
            return None
        return GraphNode.objects.filter(
            snapshot=snapshot, kind="file", file=file_obj
        ).first()
    if target_kind == "symbol":
        symbol = (
            Symbol.objects.filter(snapshot=snapshot, qualified_name=target_key)
            .first()
        )
        if symbol is None:
            return None
        return GraphNode.objects.filter(
            snapshot=snapshot, symbol=symbol
        ).first()
    if target_kind == "node":
        return GraphNode.objects.filter(snapshot=snapshot, node_key=target_key).first()
    return None


@dataclass
class ImpactedNode:
    node_key: str
    label: str
    kind: str
    depth: int
    path: list[dict]          # edge evidence along the traversal path
    via_types: list[str]
    verification: str = "verified"
    risk_score: float = 0.0
    file_path: str = ""
    symbol_name: str = ""


@dataclass
class ImpactResult:
    target: dict
    direct: list[ImpactedNode] = field(default_factory=list)
    transitive: list[ImpactedNode] = field(default_factory=list)
    uncertainty: list[str] = field(default_factory=list)
    cycles_detected: bool = False
    truncated: bool = False
    edges_traversed: int = 0


def analyze_impact(snapshot, target_node: GraphNode,
                   max_depth: int | None = None) -> ImpactResult:
    """Bounded reverse traversal: who depends on ``target_node``?

    Handles cycles via a visited set, keeps evidence paths and never claims
    completeness.
    """
    max_depth = max_depth or settings.IMPACT_MAX_DEPTH
    graph = build_graph(snapshot)
    if target_node.node_key not in graph:
        return ImpactResult(
            target={"node_key": target_node.node_key, "label": target_node.label,
                    "kind": target_node.kind},
            uncertainty=["Target has no relationships in this snapshot."],
        )

    result = ImpactResult(
        target={
            "node_key": target_node.node_key,
            "label": target_node.label,
            "kind": target_node.kind,
            "path": target_node.path,
        }
    )
    visited: set[str] = {target_node.node_key}
    frontier: list[tuple[str, int, list[dict], list[str], str]] = [
        (target_node.node_key, 0, [], [], "verified")
    ]
    seen_edges: set[tuple[str, str, str]] = set()
    unresolved_touched = False
    inferred_touched = False

    while frontier:
        current, depth, path_edges, via_types, verif = frontier.pop(0)
        if depth >= max_depth:
            if graph.in_degree(current) > 0:
                result.truncated = True
            continue
        for predecessor in graph.predecessors(current):
            edge_data = graph.get_edge_data(predecessor, current) or {}
            edge_type = edge_data.get("type", "REFERENCES")
            edge_verif = edge_data.get("verification", "verified")
            edge_key = (predecessor, current, edge_type)
            if edge_key in seen_edges:
                continue
            seen_edges.add(edge_key)
            result.edges_traversed += 1

            if predecessor in visited:
                if predecessor == target_node.node_key:
                    result.cycles_detected = True
                continue
            visited.add(predecessor)

            if edge_verif == "unresolved":
                unresolved_touched = True
            if edge_verif == "inferred":
                inferred_touched = True

            attrs = graph.nodes.get(predecessor, {})
            evidence = edge_data.get("evidence", []) or []
            step = {
                "from": attrs.get("label", predecessor),
                "to": graph.nodes.get(current, {}).get("label", current),
                "type": edge_type,
                "verification": edge_verif,
                "evidence": evidence[:3],
            }
            new_path = path_edges + [step]
            new_types = via_types + [edge_type]
            risk = _risk_for(new_types, edge_verif)
            impacted = ImpactedNode(
                node_key=predecessor,
                label=attrs.get("label", predecessor),
                kind=attrs.get("kind", ""),
                depth=depth + 1,
                path=new_path,
                via_types=sorted(set(new_types)),
                verification=edge_verif if edge_verif != "verified" else (
                    "verified" if all(
                        p.get("verification") == "verified" for p in new_path
                    ) else edge_verif
                ),
                risk_score=risk,
                file_path=(attrs.get("meta", {}) or {}).get("file_path", "")
                or attrs.get("path", ""),
                symbol_name=attrs.get("path", "") if attrs.get("kind") == "symbol" else "",
            )
            if depth + 1 == 1:
                result.direct.append(impacted)
            else:
                result.transitive.append(impacted)
            frontier.append(
                (predecessor, depth + 1, new_path, new_types, edge_verif)
            )

    if unresolved_touched:
        result.uncertainty.append(
            "Traversal crossed unresolved references; some impacts may be missing."
        )
    if inferred_touched:
        result.uncertainty.append(
            "Traversal crossed inferred (not statically verified) relationships."
        )
    if result.truncated:
        result.uncertainty.append(
            f"Traversal stopped at depth {max_depth}; deeper impacts exist."
        )
    if not result.direct and not result.transitive:
        result.uncertainty.append(
            "No statically resolvable dependents were found for this target."
        )
    return result


def _risk_for(via_types: list[str], verification: str) -> float:
    score = sum(EDGE_WEIGHTS.get(t, 1.0) for t in via_types)
    if verification in ("inferred", "unresolved"):
        score *= 0.7
    return round(score, 2)


def qualitative_risk(result: ImpactResult) -> str:
    impacted = result.direct + result.transitive
    if not impacted:
        return "low"
    top = max(n.risk_score for n in impacted)
    heavy = any(
        t in ("CALLS", "INHERITS") for n in impacted for t in n.via_types
    )
    if top >= 7 or (heavy and len(impacted) >= 5):
        return "high"
    if top >= 3.5 or len(impacted) >= 3:
        return "medium"
    return "low"


def node_detail(snapshot, node_key: str) -> dict | None:
    node = GraphNode.objects.filter(snapshot=snapshot, node_key=node_key).first()
    if node is None:
        return None
    outgoing = [
        {
            "type": e.type,
            "verification": e.verification,
            "target": e.target.label,
            "target_kind": e.target.kind,
            "target_key": e.target.node_key,
            "evidence": (e.evidence or [])[:3],
        }
        for e in node.outgoing_edges.select_related("target")[:100]
    ]
    incoming = [
        {
            "type": e.type,
            "verification": e.verification,
            "source": e.source.label,
            "source_kind": e.source.kind,
            "source_key": e.source.node_key,
            "evidence": (e.evidence or [])[:3],
        }
        for e in node.incoming_edges.select_related("source")[:100]
    ]
    detail = {
        "node_key": node.node_key,
        "kind": node.kind,
        "label": node.label,
        "path": node.path,
        "meta": node.meta or {},
        "outgoing": outgoing,
        "incoming": incoming,
    }
    if node.symbol_id:
        sym = node.symbol
        detail["symbol"] = {
            "qualified_name": sym.qualified_name,
            "kind": sym.kind,
            "signature": sym.signature,
            "docstring": sym.docstring[:600],
            "start_line": sym.start_line,
            "end_line": sym.end_line,
            "file": sym.file.relative_path,
        }
    if node.file_id:
        detail["file"] = {
            "path": node.file.relative_path,
            "language": node.file.language,
            "size": node.file.size,
            "line_count": node.file.line_count,
        }
    return detail


def build_file_tree(snapshot) -> dict:
    """Nested folder tree for the explorer (files + directories)."""
    root: dict = {"name": "", "path": "", "type": "dir", "children": {}}
    files = SourceFile.objects.filter(snapshot=snapshot).order_by("relative_path")
    for file_obj in files:
        parts = file_obj.relative_path.split("/")
        node = root
        depth_path = []
        for part in parts[:-1]:
            depth_path.append(part)
            key = "/".join(depth_path)
            child = node["children"].get(key)
            if child is None:
                child = {
                    "name": part,
                    "path": key,
                    "type": "dir",
                    "children": {},
                }
                node["children"][key] = child
            node = child
        node["children"][file_obj.relative_path] = {
            "name": parts[-1],
            "path": file_obj.relative_path,
            "type": "file",
            "language": file_obj.language,
            "kind": file_obj.kind,
            "size": file_obj.size,
            "line_count": file_obj.line_count,
            "parse_status": file_obj.parse_status,
        }
    return root


def tree_children(tree: dict, path: str) -> list[dict]:
    node = tree
    if path:
        for part in path.split("/"):
            node = node["children"].get(part)
            if node is None:
                return []
    children = list(node["children"].values())
    children.sort(key=lambda c: (0 if c["type"] == "dir" else 1, c["name"].lower()))
    for child in children:
        if child["type"] == "dir":
            child["child_count"] = len(child["children"])
            # Keep payload light: drop nested children beyond one level.
            child["children"] = {
                k: ({**v, "children": {}, "child_count": len(v.get("children", {}))}
                    if v["type"] == "dir" else v)
                for k, v in child["children"].items()
            }
    return children
