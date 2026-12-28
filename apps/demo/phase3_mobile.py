"""Curated Revision 1 sample files for the rebuilding Mobile Gateway project.

The live snapshot holds 44 files; the preview shows a representative subset
of eight so the Explorer, Digital twin and Architecture screens can be tried
without rendering hundreds of rows of sample code. Every screen that uses
these files labels the subset and points at the full Revision 1 totals.
"""
from __future__ import annotations

from .phase3_data import _file, _sym

MOBILE_README = _file(
    "README.md",
    language="Markdown",
    lang="MD",
    lang_class="md",
    kind="document",
    size="2.4 KB",
    code='''
# Mobile Gateway

Mobile Gateway API for the session service.

## Modules

- `gateway/` holds the Ktor service and GraphQL schema in Kotlin.
- `schema/session.graphql` describes the mobile session contract.
- `web/src/` is the TypeScript client that talks to the gateway.

## Notes

- Revision 1 is the live snapshot while Revision 2 is being built.
- Uploaded folders do not include git history, so commits stay empty.
''',
    summary=(
        "Orientation notes for the mobile gateway: where the Kotlin service, "
        "GraphQL contract and TypeScript client live."
    ),
    points=[
        "Lists the three main areas of the repository.",
        "Explains that the project was uploaded as a folder, so there is no commit history.",
    ],
)

MOBILE_APPLICATION = _file(
    "gateway/Application.kt",
    language="Kotlin",
    lang="KT",
    lang_class="kt",
    kind="source",
    size="3.2 KB",
    code='''
package gateway

import io.ktor.server.application.Application
import io.ktor.server.engine.embeddedServer
import io.ktor.server.netty.Netty
import io.ktor.server.routing.routing

class GatewayApplication {
    fun start(port: Int = 8080) {
        embeddedServer(Netty, port = port) {
            module()
        }.start(wait = true)
    }

    fun module() {
        routing {
            sessionRoutes()
        }
    }
}

fun main() {
    GatewayApplication().start()
}
''',
    summary=(
        "Ktor entry point for the mobile gateway. It boots an embedded Netty "
        "server and installs the session routes."
    ),
    symbols=[
        _sym("GatewayApplication", "class", 8, 20, "class GatewayApplication",
             "Owns server startup and module wiring."),
        _sym("GatewayApplication.start", "method", 9, 13, "start(port: Int = 8080)",
             "Start the embedded Netty server."),
    ],
    points=[
        "main() creates one GatewayApplication and starts it on port 8080.",
        "module() installs routing and registers sessionRoutes().",
    ],
)

MOBILE_CONTROLLER = _file(
    "gateway/api/SessionController.kt",
    language="Kotlin",
    lang="KT",
    lang_class="kt",
    kind="source",
    size="4.1 KB",
    code='''
package gateway.api

import gateway.domain.Session
import gateway.domain.SessionState
import java.util.UUID

class SessionController {
    private val sessions = mutableMapOf<String, Session>()

    fun createSession(userId: String): Session {
        val id = UUID.randomUUID().toString()
        val session = Session(id, userId, SessionState.ACTIVE)
        sessions[id] = session
        return session
    }

    fun findSession(id: String): Session? = sessions[id]

    fun revokeSession(id: String): Boolean {
        val session = sessions[id] ?: return false
        sessions[id] = session.copy(state = SessionState.REVOKED)
        return true
    }
}

fun sessionRoutes(controller: SessionController) {
    controller.createSession("user-1001")
}
''',
    summary=(
        "In-memory session controller for the mobile API. It creates, finds "
        "and revokes sessions and exposes a small route helper."
    ),
    symbols=[
        _sym("SessionController", "class", 7, 24, "class SessionController",
             "Holds sessions in memory for the mobile service."),
        _sym("SessionController.createSession", "method", 10, 15, "createSession(userId: String): Session",
             "Create an active session with a random id."),
    ],
    points=[
        "Sessions live in a mutable map inside the controller.",
        "revokeSession() copies the session with a REVOKED state instead of mutating it.",
    ],
)

MOBILE_SESSION = _file(
    "gateway/domain/Session.kt",
    language="Kotlin",
    lang="KT",
    lang_class="kt",
    kind="source",
    size="2.3 KB",
    code='''
package gateway.domain

enum class SessionState {
    ACTIVE,
    REVOKED,
    EXPIRED,
}

data class Session(
    val id: String,
    val userId: String,
    val state: SessionState,
    val createdAt: Long = System.currentTimeMillis(),
) {
    fun isActive(): Boolean = state == SessionState.ACTIVE
}
''',
    summary=(
        "Domain model for a mobile session: an enum of states and an "
        "immutable data class with an isActive() helper."
    ),
    symbols=[
        _sym("SessionState", "enum", 3, 7, "enum class SessionState",
             "Possible lifecycle states of a session."),
        _sym("Session", "class", 9, 16, "data class Session(id, userId, state, createdAt)",
             "Immutable session value shared across the service."),
    ],
    points=[
        "Session is a Kotlin data class, so copy() is used when a session changes state.",
        "isActive() treats only ACTIVE sessions as usable.",
    ],
)

MOBILE_SCHEMA = _file(
    "gateway/graphql/Schema.kt",
    language="Kotlin",
    lang="KT",
    lang_class="kt",
    kind="source",
    size="3.7 KB",
    code='''
package gateway.graphql

import gateway.api.SessionController

class Schema(private val controller: SessionController) {
    fun sessionResolver(id: String): String? {
        val session = controller.findSession(id) ?: return null
        return session.id
    }

    fun createSessionResolver(userId: String): String {
        return controller.createSession(userId).id
    }
}
''',
    summary=(
        "Thin GraphQL resolvers that delegate session lookups and creation "
        "to SessionController."
    ),
    symbols=[
        _sym("Schema", "class", 5, 14, "class Schema(controller: SessionController)",
             "Resolver class bound to a session controller."),
    ],
    points=[
        "Both resolvers return plain ids; serialisation is left to the route layer.",
        "The Schema class depends on SessionController through its constructor.",
    ],
)

MOBILE_GRAPHQL = _file(
    "schema/session.graphql",
    language="GraphQL",
    lang="GQL",
    lang_class="gql",
    kind="source",
    size="1.3 KB",
    code='''
type Session {
  id: ID!
  userId: String!
  state: SessionState!
  createdAt: Long!
}

enum SessionState {
  ACTIVE
  REVOKED
  EXPIRED
}

type Query {
  session(id: ID!): Session
}

type Mutation {
  createSession(userId: String!): Session!
}
''',
    summary=(
        "GraphQL schema for mobile sessions: one object type, one enum, a "
        "query and a create mutation."
    ),
    symbols=[
        _sym("Session", "type", 1, 6, "type Session", "GraphQL representation of a session."),
        _sym("Query", "type", 14, 16, "type Query", "Read operations exposed to clients."),
    ],
    points=[
        "The schema mirrors the Kotlin Session data class field for field.",
        "State values match SessionState in gateway/domain/Session.kt.",
    ],
)

MOBILE_API_CLIENT = _file(
    "web/src/apiClient.ts",
    language="TypeScript",
    lang="TS",
    lang_class="ts",
    kind="source",
    size="3.4 KB",
    code='''
const API_ROOT = '/api';

export interface SessionSummary {
  id: string;
  userId: string;
  state: 'ACTIVE' | 'REVOKED' | 'EXPIRED';
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_ROOT}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  });
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export function createSession(userId: string): Promise<SessionSummary> {
  return request<SessionSummary>('/sessions', {
    method: 'POST',
    body: JSON.stringify({ userId }),
  });
}
''',
    summary=(
        "Typed fetch wrapper for the mobile API, plus the createSession call "
        "used by the web client."
    ),
    symbols=[
        _sym("request", "function", 9, 18, "request<T>(path, init = {})",
             "Call the API and decode a typed JSON response."),
        _sym("createSession", "function", 20, 25, "createSession(userId: string)",
             "POST a new session and return its summary."),
    ],
    points=[
        "request() throws on non-2xx responses and otherwise returns response.json().",
        "createSession() posts to /sessions, which maps to gateway session routes.",
    ],
)

MOBILE_SESSION_STORE = _file(
    "web/src/sessionStore.ts",
    language="TypeScript",
    lang="TS",
    lang_class="ts",
    kind="source",
    size="3.8 KB",
    code='''
import { createSession, request } from './apiClient';
import type { SessionSummary } from './apiClient';

type Listener = (sessions: SessionSummary[]) => void;

let sessions: SessionSummary[] = [];
const listeners: Listener[] = [];

export function subscribe(listener: Listener): () => void {
  listeners.push(listener);
  return () => {
    sessions = sessions.filter((session) => session.state !== 'EXPIRED');
  };
}

export async function loadSessions(): Promise<SessionSummary[]> {
  sessions = await request<SessionSummary[]>('/sessions');
  return sessions;
}

export async function startSession(userId: string): Promise<SessionSummary> {
  const created = await createSession(userId);
  sessions = sessions.concat(created);
  return created;
}
''',
    summary=(
        "Small client-side store for sessions: loads the list, starts a new "
        "session and keeps subscribers in sync."
    ),
    symbols=[
        _sym("subscribe", "function", 9, 14, "subscribe(listener: Listener)",
             "Register a listener and return an unsubscribe callback."),
        _sym("loadSessions", "function", 16, 19, "loadSessions(): Promise<SessionSummary[]>",
             "Fetch sessions and cache them in the store."),
        _sym("startSession", "function", 21, 25, "startSession(userId: string)",
             "Create a session through the API client and append it."),
    ],
    points=[
        "The store keeps sessions in a module-level array and returns plain promises.",
        "The unsubscribe callback in subscribe() uses a minimal closure.",
    ],
)

MOBILE_FILES = sorted(
    [
        MOBILE_README,
        MOBILE_APPLICATION,
        MOBILE_CONTROLLER,
        MOBILE_SESSION,
        MOBILE_SCHEMA,
        MOBILE_GRAPHQL,
        MOBILE_API_CLIENT,
        MOBILE_SESSION_STORE,
    ],
    key=lambda item: item["path"],
)
