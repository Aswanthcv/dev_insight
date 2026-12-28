"""Central multi-agent orchestration.

Coordinates agent execution with shared access to the Digital Twin (through
retrieval and graph services), the vector store and organisational memory.
Providers are resolved per run; deterministic mode is explicit, never faked.
"""
from __future__ import annotations

import logging

from django.conf import settings
from django.core.cache import cache

from .agents.base import AgentContext, AgentResult
from .agents.documentation import DocumentationAgent
from .agents.impact import ChangeImpactAgent
from .agents.qa import RepositoryQAAgent
from .agents.understanding import CodeUnderstandingAgent
from .providers import BaseProvider, get_provider
from .retrieval import RetrievalService, retrieve_memory

logger = logging.getLogger("devinsight.intelligence")

AGENT_REGISTRY = {
    "documentation": DocumentationAgent,
    "code_understanding": CodeUnderstandingAgent,
    "change_impact": ChangeImpactAgent,
    "repository_qa": RepositoryQAAgent,
}

TASK_TYPES = tuple(AGENT_REGISTRY)


class OrchestrationError(Exception):
    pass


def _rate_limit(user, task_type: str) -> bool:
    """Return True when the call is allowed."""
    limit = settings.AI_RATE_LIMIT_PER_MINUTE
    if limit <= 0:
        return True
    key = f"di_ai_rate:{user.pk}:{task_type}"
    try:
        current = cache.get(key, 0)
        if int(current) >= limit:
            return False
        cache.set(key, int(current) + 1, timeout=60)
    except Exception:  # cache failures must not block analysis
        return True
    return True


def provider_info() -> dict:
    provider = get_provider()
    info = provider.info()
    return {
        "name": info.name,
        "model": info.model,
        "configured": info.configured,
        "note": info.note,
    }


def run_agent(task_type: str, user, project, snapshot,
              params: dict | None = None) -> AgentResult:
    """Dispatch a task to its agent with a fully built context."""
    agent_cls = AGENT_REGISTRY.get(task_type)
    if agent_cls is None:
        raise OrchestrationError(f"Unknown task type: {task_type}")
    if snapshot is None:
        raise OrchestrationError(
            "This project has no analysed snapshot yet."
        )
    if snapshot.project_id != project.pk:
        raise OrchestrationError("Snapshot does not belong to this project.")
    if not _rate_limit(user, task_type):
        return AgentResult(
            status="error",
            summary=(
                f"Rate limit of {settings.AI_RATE_LIMIT_PER_MINUTE} requests "
                "per minute reached for this task."
            ),
            limitations=["Try again in a minute."],
        )

    params = dict(params or {})
    provider: BaseProvider = get_provider()
    retrieval = RetrievalService(project, snapshot)

    memory_entries = []
    if task_type == "repository_qa":
        memory_entries = retrieve_memory(
            project, params.get("question", "")
        )

    ctx = AgentContext(
        user=user,
        project=project,
        snapshot=snapshot,
        params=params,
        retrieval=retrieval,
        provider=provider,
        memory_entries=memory_entries,
    )
    agent = agent_cls()
    logger.info(
        "Agent run start task=%s project=%s snapshot=%s provider=%s",
        task_type, project.pk, snapshot.pk, provider.name,
    )
    result = agent.run(ctx)
    logger.info(
        "Agent run done task=%s status=%s run=%s", task_type, result.status,
        result.run_id,
    )
    return result
