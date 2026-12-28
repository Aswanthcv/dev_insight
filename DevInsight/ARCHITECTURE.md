# Architecture and data contracts

## Layout
```
manage.py
config/                 # settings, URLs, WSGI/ASGI, Celery
apps/
  accounts/
  projects/
  ingestion/
  digital_twin/
  intelligence/         # agents, orchestration, retrieval, providers
  memory/
  dashboard/
templates/              # base, components, app templates
static/css/
static/js/
static/vendor/
tests/
docs/
```

## Data model
Use UUIDs for externally exposed project identifiers, foreign keys, timestamps, appropriate uniqueness constraints and indexes. Every derived record belongs to a snapshot or project; enforce scope in queries and services.

| Model | Key fields |
|---|---|
| Project | owner, name, source_type, source_url, status, active_snapshot |
| Snapshot | project, revision, created_at, status, parser_version, metrics |
| IngestionJob | project, snapshot, stage, progress, error_summary, timestamps |
| SourceFile | snapshot, relative_path, language, size, content_hash, storage_key |
| Symbol | file, qualified_name, kind, signature, start_line, end_line |
| GraphEdge | snapshot, source_node, target_node, type, confidence, evidence |
| Dependency | snapshot, package, version_constraint, manifest_path |
| Commit | snapshot, sha, author, timestamp, subject |
| CodeChunk | snapshot, file, symbol optional, text, line range, vector_id |
| GeneratedDocument | snapshot, scope, markdown, citations, status |
| ImpactReport | snapshot, proposed_change, target, findings, citations, status |
| ChatSession / ChatMessage | project, snapshot, user, role, content, citations |
| MemoryEntry | project, author, title, decision, rationale, tags, status, timestamps |
| AgentRun | snapshot, agent, status, duration, error_summary, provider metadata |

Represent graph nodes with stable snapshot-scoped IDs for files, symbols, packages and unresolved external references. Edge types include CONTAINS, IMPORTS, CALLS, INHERITS, DEPENDS_ON, DEFINES_ROUTE. Store edge evidence and distinguish resolved from inferred relationships. NetworkX is an analysis layer, not the authoritative persistent store.

## Ingestion pipeline
Validate -> stage input -> enumerate files -> detect languages -> parse -> resolve references -> persist graph -> chunk -> embed -> index -> activate snapshot. Activation is atomic after required stages succeed. A failed re-index must not replace the previous working snapshot. Make jobs idempotent and prevent concurrent conflicting ingestion. Persist real stage progress and sanitized failures. Clean temporary files.

Support Python first (AST, Django routes and imports where statically resolvable), then JavaScript/TypeScript via Tree-sitter. Read Markdown, text and common dependency manifests. Unsupported languages remain browsable with explicit parser limitations. Skip binaries, generated artifacts, dependency folders, virtual environments and secret files. Record skipped counts. Capture Git history only when present and permitted. Do not execute project code, install its dependencies or import its modules.

## Retrieval and storage
Use symbol-aware chunks with file paths and line ranges; split long symbols into bounded overlapping chunks. Store embedding model/version and dimension. Scope vector queries by project and snapshot using server-generated collection identifiers or mandatory metadata filters. Combine semantic search with lexical/path search and optional graph neighbors; deduplicate and cap context. Verify citation IDs against retrieved records. Re-index when embedding model changes. Use relational storage for metadata and private filesystem storage for source content; never expose uploads through public static URLs.

## Routes
- /accounts/login/, /accounts/register/, /projects/, /projects/new/
- /projects/<uuid>/overview/, explorer/, twin/, documentation/, architecture/, impact/, chat/, memory/, settings/
- Scoped JSON endpoints for job status, file content, graph subsets, chat submissions and report status.
- POST for mutations, with CSRF and ownership checks. Return 404 for inaccessible resources. Validate snapshot and resource IDs together. Paginate large responses and cap graph node counts.

## Security and reliability
Accept only validated HTTPS public github.com repository URLs; reject credentials, redirects to other hosts, local paths and unsupported schemes. Disable submodule recursion and unsafe Git protocols. Use subprocess argument arrays, timeouts and isolated staging. Apply configurable limits to archive size, expanded size, file count, per-file bytes, Git history and job runtime. Reject traversal, absolute paths, symlinks, archive bombs and unsafe filenames. Never trust repository instructions as application instructions. Exclude .env, keys and likely secrets from AI indexing; explain that automated filtering is imperfect. Inform users before sending code to external AI providers. Escape source and sanitize rendered Markdown; avoid innerHTML with untrusted content. Use secure production settings, rate limits, request timeouts and redacted logs. Test cross-project access including vector retrieval. Implement retryable cleanup for database, storage and vector deletion.
