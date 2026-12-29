# DevInsight — Implementation Plan

Reference requirements: `DevInsight/MASTER_PROMPT.md`, `DevInsight/ARCHITECTURE.md`,
`DevInsight/AI_AGENTS.md`, `DevInsight/UI_DESIGN.md`, `DevInsight/ACCEPTANCE.md`.

## 1. Workspace inspection (done before coding)

- Workspace root `D:\2026studentproject\DevInsight` contains only the five reference
  documents (in `DevInsight/`). No existing application code to preserve.
- Runtime: Python 3.13.5 (spec targets 3.12; Django 5.2 LTS supports 3.12/3.13 — see
  "Assumptions and deviations"), Django 5.2.17, Git 2.49, SQLite 3.49, network access
  available for dependency installation.
- Pre-installed relevant packages: Django 5.2.17, Celery 5.6, redis client 8.0,
  NetworkX 3.7, NumPy 2.5, torch 2.15, psycopg 3.3, requests, pytest-django.
- Installed during setup: GitPython, markdown, bleach, chromadb,
  sentence-transformers, tree-sitter (+ JavaScript grammar).
- No PostgreSQL server or Redis server available locally → SQLite + synchronous Celery
  mode must work end-to-end; PostgreSQL/Redis provided via Docker Compose for production.

## 2. Milestones and acceptance criteria

### M1 — Django foundation, auth, models, navigation
- `config/` settings (env-driven), URLs, WSGI/ASGI, Celery app with explicit
  synchronous (`TASK_ALWAYS_EAGER`) development mode.
- Apps: `accounts`, `projects`, `ingestion`, `digital_twin`, `intelligence`,
  `memory`, `dashboard`.
- Full data model from ARCHITECTURE.md with UUIDs, scopes, constraints, indexes.
- Register/login/logout; base layout (sidebar + compact topbar) and design system CSS.
- **Acceptance:** `manage.py check` passes; register/login/logout works; unauthenticated
  users are redirected; migrations created and applied.

### M2 — Ingestion pipeline (ZIP / directory / GitHub)
- Staging with security validation: archive size, expanded size, file count, per-file
  bytes, path traversal, absolute paths, symlinks, unsafe filenames, secret-file
  exclusion. GitHub: HTTPS `github.com` URLs only, credentials rejected, shallow clone,
  history limits, no submodule recursion, timeouts.
- Language detection, Python AST parsing (symbols, imports, calls, inheritance,
  Django routes), Tree-sitter parsing for JS/TS (lexical fallback with recorded
  limitation), manifest parsing (requirements.txt / pyproject / package.json),
  Markdown docs, Git history capture.
- `IngestionJob` with real stages/progress/errors/retry; snapshot activation atomic —
  failed re-index preserves previous active snapshot; idempotent jobs, no concurrent
  conflicting ingestion.
- **Acceptance:** fixture upload yields correct counts/symbols/edges/line ranges;
  malicious ZIPs and invalid URLs rejected; source never executed; real job stages with
  retry; failed re-index keeps old snapshot.

### M3 — Digital Twin, graph, Explorer, Overview, Architecture
- Persisted entities (SourceFile, Symbol, GraphEdge, Dependency, Commit, CodeChunk),
  node ID scheme `file:|symbol:|package:|external:|unresolved:`, verified vs inferred
  vs unresolved edges with evidence.
- NetworkX analysis layer built from persisted edges (not the source of truth).
- Pages: Overview (real metrics), Explorer (lazy tree, escaped line-numbered viewer,
  symbol list, explain action), Digital Twin (entity/relationship tables, node
  inspector, unresolved references, parser coverage), Architecture (D3 force graph with
  zoom/pan/search/edge filters/legend + accessible relationship table).
- **Acceptance:** explorer shows escaped source and citations open correct lines;
  graph filters and node details work; tables reflect actual database rows.

### M4 — Chunking, embeddings, retrieval, citations
- Symbol-aware bounded overlapping chunks with line ranges and `vector_id`.
- Sentence Transformers embeddings with deterministic hashing fallback (explicitly
  labelled) when the model cannot be downloaded; model/version/dimension recorded.
- ChromaDB persistent store, collection per snapshot, mandatory metadata scoping;
  local NumPy backend fallback if ChromaDB unavailable (labelled).
- Hybrid retrieval: semantic + lexical/path + optional graph-neighbour expansion,
  dedupe/cap; citation validator rejects chunk IDs outside the snapshot.
- **Acceptance:** retrieval returns correct project evidence; cross-project retrieval
  impossible; invalid citations rejected; re-index supported.

### M5 — Agents, orchestration, documentation, chat, impact
- Shared agent contract `run(context) -> AgentResult` (status, structured result,
  citations, limitations, run id), deterministic dispatcher, provider adapter with
  timeouts/budgets/retries, output validator, `AgentRun` persistence.
- Documentation Agent (project/module/symbol/API docs, Markdown persisted per
  snapshot+scope, regenerate + download), Code Understanding Agent (file/symbol
  explanations wired into Explorer and Documentation Centre), Change Impact Analysis
  Agent (target resolution, bounded reverse traversal with cycle handling, direct +
  transitive findings, evidence paths, risk, suggested tests, uncertainty),
  Repository QA Agent (RAG answers with verified file/line citations, insufficient
  evidence response, bounded scoped history).
- OpenAI-compatible adapter (env-configured) + deterministic disabled mode clearly
  labelled; mock provider used only in tests.
- **Acceptance:** docs/explanations reference actual source; disabled provider shows
  deterministic output or configuration requirement; unrelated questions get an
  insufficient-evidence answer; impact finds expected direct/transitive dependents in
  the fixture including cycles.

### M6 — Organizational memory, re-index, deletion, hardening
- Memory CRUD + search + tag filter + archive, author/timestamps, provenance; no silent
  promotion of AI answers (explicit save action only).
- Re-index and project deletion removing DB rows, stored files and vectors, with
  retryable cleanup and tracked failures.
- Ownership checks on every endpoint (404, not 403), CSRF, input validation, rate
  limits on AI endpoints, redacted logging, untrusted-content handling.
- **Acceptance:** memory save/edit/search/archive scoped by project; deletion removes
  data with cleanup tracking; cross-owner access denied everywhere.

### M7 — Verification, accessibility, docs, deployment
- Eight dashboard sections complete with real data and empty states; responsive at
  360/768/1440; keyboard navigation, visible focus, reduced-motion support.
- README (setup Windows + Linux, env vars, migrations, worker, embedding download,
  provider config, tests, security assumptions, limitations, no-LLM workflow),
  `.env.example`, `.gitignore`, `requirements.txt` (pinned), Docker Compose
  (PostgreSQL/Redis/worker/web), demo fixture, automated tests.
- **Acceptance:** `manage.py check`, `makemigrations --check --dry-run`, `migrate`,
  `test` all pass; results recorded in PROGRESS.md.

## 3. Architecture decisions

- **Layout:** exactly as ARCHITECTURE.md — `config/` + `apps/` + `templates/` +
  `static/` + `tests/` + `docs/`, with services kept out of views.
- **Views thin:** forms validate, `services/` modules own business logic, agents are
  plain Python classes with no HTTP dependency (they receive a context object), which
  keeps them testable without a request.
- **Background jobs:** Celery task `ingestion.run_ingestion_job`; development runs with
  `CELERY_TASK_ALWAYS_EAGER=True` (explicit synchronous mode), production uses Redis.
- **Graph:** authoritative data in `GraphEdge` rows; NetworkX is derived per request/
  job for traversal and layout.
- **Vector store:** `intelligence/vector_store.py` facade with ChromaDB backend and a
  local NumPy backend fallback; collection name `di_snap_<snapshot uuid>` generated
  server-side; every query carries mandatory `project_id`/`snapshot_id` metadata.
- **LLM:** `intelligence/providers/` with `OpenAICompatibleProvider` (chat completions
  over HTTPS, timeout, bounded retries) and `DisabledProvider`; factory reads env.
  Agents degrade to deterministic, clearly-labelled analysis when disabled.
- **Untrusted content:** repository text is only ever inserted into model messages as
  quoted data with an explicit instruction wrapper; rendered Markdown is sanitised
  with bleach; source is HTML-escaped before display; no `innerHTML` with raw content.
- **File storage:** private `DATA_ROOT/projects/<project>/<snapshot>/…`; served only
  through authenticated, ownership-checked views — never public static URLs.

## 4. Assumptions and deviations

1. **Python 3.13 instead of 3.12** — 3.12 is not installed in this environment; Django
   5.2 supports 3.13. All pinned dependencies are compatible with 3.12 and 3.13.
2. **Private repositories and directory upload via browser folder picker** — private
   GitHub repos are out of scope (per MASTER_PROMPT); directory selection is supported
   by uploading a ZIP created from the folder (browser `webkitdirectory` files are
   accepted as a multi-file upload and re-zipped server side).
3. **No local PostgreSQL/Redis servers** — verified flows run on SQLite + eager Celery;
   Compose files provide the production services and are documented, not executed here.
4. **Tree-sitter** covers JavaScript/TypeScript; other languages remain browsable with
   an explicit parser-limitation note recorded on the snapshot.
5. **Sentence Transformer model download** requires network on first use; a labelled
   deterministic hashing embedder keeps retrieval functional offline (dimension and
   model recorded per snapshot, re-index required when the model changes).
6. **External LLM calls** require a user-supplied OpenAI-compatible endpoint/key; with
   no provider configured the app never pretends an AI operation succeeded and shows
   deterministic analysis or a configuration requirement instead.
7. **QA relevance floor (`QA_MIN_RELEVANCE`)** — retrieval chunks scoring below the
   floor are dropped as evidence, so an unrelated question gets the explicit
   insufficient-evidence answer instead of a confident guess. Test mode raises the
   floor to `0.40` because the deterministic hashing embedder has a higher baseline
   similarity than the sentence-transformer model.
8. **Ingestion runs inline under `manage.py test`** — the eager-mode daemon thread
   contends for SQLite's shared in-memory cache (`database table is locked`), so
   `enqueue_ingestion()` executes the pipeline synchronously when `settings.TESTING`
   is set. Dev and production dispatch paths are unchanged.
9. **`CSRF_COOKIE_HTTPONLY = False`** — the vanilla-JS modules (chat, explain) read
   the CSRF cookie and send it back as `X-CSRFToken`; the cookie carries no secret
   beyond the token it is meant for. A hidden-field fallback exists in `app.js`.
10. **`python manage.py load_demo`** — a management command that seeds a demo account
    and ingests `fixtures/demo_project`, so the acceptance walkthrough is one command.
11. **Spec-compatible routes** — the canonical project-list/add routes stay `/` and
    `/new/`; `/projects/`, `/projects/new/` and `/projects/<id>/settings/` are served
    as aliases for the routes listed in `ARCHITECTURE.md`.
12. **Playful visual layer** — `static/css/playful.css` plus bundled illustrations
    were added at user direction (2026-12-28), intentionally warmer than the restrained
    `UI_DESIGN.md` baseline; responsive/a11y behaviour and all controls are unchanged.
13. **`python manage.py retry_cleanup`** — retries unresolved cleanup records, including
    orphaned ones for deleted projects; Project settings and the Projects page also
    expose per-record retry buttons.

## 5. Verification checklist (mapped to ACCEPTANCE.md)

| Check | Where verified |
|---|---|
| Auth + cross-owner isolation (404, never 403) | `tests/test_access.py`, `tests/test_security.py` |
| Fixture counts/symbols/edges/lines | `tests/test_ingestion.py` |
| GitHub ingestion + network honesty, failed re-index keeps snapshot | `tests/test_git.py` (local git fixture, mocked clone failure) |
| Malicious ZIP / secret files / invalid URL rejection | `tests/test_ingestion.py`, `tests/test_security.py` |
| Job stages, retry, re-index, deletion cleanup | `tests/test_projects.py` |
| Explorer escaping, citations, graph filters | `tests/test_pages.py` |
| All four agents grounded; disabled provider | `tests/test_agents.py` |
| QA retrieval, insufficient evidence, citation validation, isolation | `tests/test_agents.py` (`GroundingTests`) |
| Impact analysis, cycles, uncertainty | `tests/test_agents.py` (`CycleImpactTests`) |
| Memory CRUD scope/search/tag/archive/escaping | `tests/test_memory.py` |
| CSRF enforcement, rate limits, error pages, auth flow | `tests/test_security.py` |
| All dashboard sections render for the owner only | `tests/test_pages.py` |
| JS modules call only locally/shared helpers (no build step to catch it) | `tests/test_javascript.py` |
| `/demo/` preview hub, styleguide and all nine sections are sample-data only, GET-only, no login, zero DB queries | `tests/test_demo.py` |
| Live workspace shell, Overview states (ready/processing/failed/draft), Settings form/timeline/history/dialogs, real POSTs and CSRF | `tests/test_workspace_views.py` |
| Live Explorer, Digital Twin and Architecture parity (presentation model, APIs, inspector/drawers, escaping) | `tests/test_workspace_views.py` |
| Live Documentation, Change Impact, AI Chatbot and Memory parity (real artifacts, citations/sources, AJAX/JSON contracts, validation, CSRF and ownership) | `tests/test_workspace_views.py` |
| Live folder upload, public GitHub clone, re-index, settings update and deletion cleanup | recorded in PROGRESS.md (Phase 7) |
| check / makemigrations / migrate / test | recorded in PROGRESS.md |

**Actual results (2026-12-18):** `check` → 0 issues; `makemigrations --check
--dry-run` → `No changes detected`; `migrate` → `No migrations to apply.`;
`test` → **`Ran 117 tests … OK`**.

**Actual results (2026-12-27, after UI-first redesign + Phase 5 live adoption):**
`check` → 0 issues; `node --check static/js/workspace.js` → clean; `test` →
**`Ran 174 tests … OK`**; browser QA on live Overview/Settings (ready, building,
failed, draft states, 360/768/1440, headless Chrome via CDP) → 37/37 checks,
0 overflow, 0 console exceptions, 0 failed requests; demo preview regression
(`tests.test_demo`, `tests.test_javascript`) → 39/39.

**Actual results (2026-12-29, final after Memory parity + Phase 6 release hardening):**
`check` → 0 issues; `makemigrations --check --dry-run` → `No changes detected`;
`migrate --check` → 0 pending; `test` → **`Ran 208 tests … OK`**;
`node --check static/js/*.js` → clean (13 modules); 52/52 templates compile in
both DevInsight and the standalone export; export diff contains only the
export-specific `templates/demo/projects.html`. Final live-workspace
headless-Chrome sweep → 127/127 at 1440/768/360; Memory parity browser QA →
65/65; live end-to-end acceptance on a real ZIP-ingested project (ingestion →
all eight sections → real docs/impact/chat/memory writes) → 62/62 HTTP checks
and 123/123 browser checks.

## 6. UI-first redesign and live adoption (Phase 5, 2026-12-27)

- **Approach:** design and verify all nine workspace sections first as a
  sample-data preview under `/demo/` (no login, `GET`-only, zero DB queries), then
  connect them to the existing Django backend screen by screen. The preview stays
  permanently sample-data only.
- **Shared layer:** `static/css/ds.css` (tokens/components), `static/css/workspace.css`
  (workspace shell, Overview, Project settings, dialogs, responsive rules; shared by
  preview and live workspace), `static/css/preview.css` (preview-only additions),
  `static/icons/sprite.svg` + `templates/includes/icon.html`. No CSS framework,
  bundler or build step — Django templates, custom CSS and vanilla JS only.
- **Preview phases 1–4:** `/demo/` hub, styleguide and the nine sections for three
  sample projects (`billing-service`, `mobile-gateway`, `design-notes`), with all
  interactive states demonstrated client-side (search/filter, tabs, dialogs, source
  drawer, chat, impact reports, memory CRUD, etc.).
- **Live adoption in Phase 5:**
  - `templates/base_workspace.html` + `static/js/workspace.js` — live workspace
    shell: dark sidebar with real project-aware nav, project switcher (own projects
    only), signed-in user + initials, sign-out POST, topbar breadcrumbs and project
    status badge, server messages as toasts, mobile drawer (Escape/scrim/focus trap),
    native dialogs with exact-name delete gating, and job-status polling.
  - `apps/projects/context_processors.py` — workspace context (projects, current
    project, user) enriched for the shell; empty for `/demo/` and anonymous requests.
    The same context keys remain available to auth and legacy partials.
  - `apps/projects/presentation.py` — pure view-model builders for Overview and
    Project settings (status mapping, pipeline steps, metrics, snapshot timeline,
    job history, provenance, limits) with no business-logic changes.
  - Live Overview (`apps/dashboard/views.py`, `templates/dashboard/overview.html`) —
    ready / processing (with or without active snapshot) / failed (with or without
    active snapshot) / draft onboarding; real re-index dialog, inline retry POST
    form, polling, metrics, language composition, recent commits, largest source
    files, provenance, limitations and quick links to real sections.
  - Live Project settings (`apps/projects/views.py`, `templates/projects/settings.html`,
    `templates/projects/includes/{reindex,retry,delete}-dialog.html`) — real
    `ProjectSettingsForm` (CSRF, inline field errors, danger/success toasts), snapshot
    timeline with `revN` badges, ingestion history (latest 12 jobs, re-index chips,
    per-job retry only when allowed), cleanup failures, disabled re-index/delete
    while a job is active, and a delete dialog gated on typing the exact project name.
  - Remaining live pages migrated onto the same shell, presentation modules and
    vanilla JS: Project list/Add project (ZIP, folder upload via hidden directory
    paths, public GitHub URL only), Explorer (lazy tree, source viewer, symbol jump,
    copy path, explain), Digital Twin (tables + inspector drawer), Architecture
    (layered graph, filters, search, zoom/pan, node detail + accessible table),
    Documentation Centre (library, generate/regenerate scopes, citations,
    download), Change Impact (compose form + saved report views), AI Chatbot
    (sessions, sanitized Markdown, citations, source drawer for snapshot excerpts
    and memory entries), and Organizational Memory (search/status/tag filtering,
    detail drawer, create/edit dialog, AJAX archive/restore, progressive
    enhancement fallback).
  - The old `base.html` live shell is retired: auth uses `base_auth.html`,
    `/demo/` keeps its own sample-data-only base, and all live workspace pages use
    `base_workspace.html`, `workspace.css` and `workspace.js` plus shared
    `live.js` helpers and page modules (`architecture.js`, `chat.js`,
    `citations.js`, `documentation.js`, `explorer.js`, `impact.js`, `memory.js`,
    `project_new.js`, `twin.js`).
  - Constraints preserved: cross-owner access stays 404 (never 403), CSRF protection
    unchanged, anonymous visitors redirect to login, existing POST endpoints, test
    hooks/contracts and `/demo/` tests intact.
- **Next phases:** none required for the defined product scope; Phase 6 below is
  release hardening and live acceptance only (no new agents, sections or features).

## 7. Release hardening and live acceptance (Phase 6, 2026-12-29)

- **Documentation reconciled:** `README.md` now documents the shared workspace
  shell, current live routes, 208-test suite breakdown, `/demo/` preview,
  standalone export sync and refreshed limitations/verification results; this
  plan marks all live sections as migrated and retires the stale "un-migrated
  pages" note.
- **Live end-to-end acceptance:** created a temporary local acceptance
  database, registered a fresh user, uploaded `fixtures/demo_project` as a ZIP
  through the real Add project form, waited for the pipeline to finish
  (`ready`, revision 1: 12 files, 36 symbols, 64 edges, 41 chunks), then drove
  every live section with real data:
  - generated documentation via POST (`GeneratedDocument` persisted, sanitized
    `#doc-body`, citations and Markdown download);
  - ran Change Impact via POST (`ImpactReport` ready, report page with
    `#report-citations` and Explorer links);
  - asked a Repository QA question via CSRF AJAX POST (5 citations, 5 sources,
    persisted session, reload renders the transcript);
  - created, archived, restored and JSON-filtered an Organizational Memory
    entry (validation/CSRF/ownership contracts preserved).
  - HTTP acceptance sweep → **62/62**; headless-Chrome browser sweep on the
    real project across Projects, Add project, Overview, Explorer, Digital Twin,
    Architecture, Documentation, Change Impact compose + saved report, Chat
    session, Memory + drawer, Settings at 1440/768/360 → **123/123**, no
    overflow/console/network errors.
- **Export and final gate:** `/home/aswanth/Downloads/OSMIUM/devinsight_ui`
  synced for `templates/` and `static/` (only its export-only
  `templates/demo/projects.html` differs); export `manage.py check` clean and
  52/52 templates compile. Final main gate: `manage.py check` clean,
  `makemigrations --check --dry-run` → `No changes detected`,
  `migrate --check` clean, all 13 JS modules pass `node --check`, 52/52
  templates compile, and the full suite reports **`Ran 208 tests … OK`**.
- **Working tree:** all completed Phase 2–6 changes committed together after
  review as the release commit; `/demo/` files and tests remain untouched.

## 8. Ingestion-source and lifecycle acceptance (Phase 7, 2026-12-29)

- **All three input paths exercised live** on an isolated temporary QA database
  and server, using a fresh user:
  - **Folder upload:** multipart submission of all 12 `fixtures/demo_project`
    files with JSON relative paths produced a `ready` revision 1 with 12 files,
    36 symbols, 64 edges and 41 chunks, preserving nested paths such as
    `billing/invoice.py`.
  - **Unsafe folder path rejection:** a live upload containing `../escape.py`
    returned the form error and created no project.
  - **Public GitHub clone:** `https://github.com/pallets/itsdangerous` cloned
    over HTTPS into a `ready` revision 1 with real files, symbols, graph edges,
    semantic chunks and commit history recorded from the repository.
- **Lifecycle operations exercised live:**
  - Re-indexed the folder project through `POST /<id>/reindex/`; revision 2
    became active while revision 1 was preserved, with identical file/symbol/
    edge counts (12/36/64); settings timeline showed both revisions.
  - Generated documentation on the re-indexed snapshot (persisted on rev2 with
    sanitized `#doc-body` and citations); all live sections and tree/graph APIs
    rendered against rev2 (40/40 checks).
  - Saved project settings via POST (renamed project + description persisted
    with success toast).
  - Tested exact-name delete gating (wrong name rejected, project preserved)
    then deleted the GitHub project: all rows, storage tree and vectors were
    removed with no unresolved `CleanupRecord`; project list updated.
- **Result:** Phase 7 acceptance **34/34**, post-reindex pages/APIs **40/40**;
  no product code changes were required. Full suite remains **208 tests OK**,
  `manage.py check` clean and no pending migrations. Documentation-only
  follow-up committed separately.

## 9. Requirements audit and gap fixes (Phase 8, 2026-12-29)

A full code/requirements walkthrough against `MASTER_PROMPT`, `ARCHITECTURE`,
`AI_AGENTS`, `UI_DESIGN` and `ACCEPTANCE` identified and fixed these gaps:

- **Retrieval context/embedding guard:** `_semantic` now compares the snapshot's
  provider, model and dimension against the active embedder, skipping semantic
  search with a re-index note on any mismatch; retrieval and agent evidence are
  bounded by `RETRIEVAL_MAX_CONTEXT_CHARS`, `LLM_EVIDENCE_CHAR_BUDGET` and
  `CHAT_HISTORY_LIMIT`, and graph caps use `GRAPH_MAX_NODES`.
- **Retryable cleanup:** `CleanupRecord` gained an `owner` FK (with data
  backfill), `retry_cleanup_record()` retries storage/vector/database cleanup,
  Project settings and Projects list expose CSRF-protected **Retry cleanup**
  buttons, and `manage.py retry_cleanup` handles orphaned records.
- **Requested route aliases:** `/projects/`, `/projects/new/` and
  `/projects/<id>/settings/` are served without changing canonical reverses.
- **API reference availability:** the dialog enables the `api` scope whenever
  the snapshot contains parsed `route` nodes; API docs persist under scope `api`.
- **Code Understanding in Documentation Centre:** file/symbol documents carry an
  **Explain** action that calls the `api-explain` endpoint and renders the
  grounded explanation + citations inline.
- **External AI privacy:** configured providers publish an explicit data-sharing
  note, shown via the provider banner on Add project, Explorer, Documentation,
  Change Impact and Chatbot; disabled mode states that content stays local.
- **Docs/models:** `GeneratedDocument.Scope` declares all used scopes, and README
  docs deviations (route aliases, playful styling) and test counts were updated.

Final gate after these changes: `manage.py check` clean,
`makemigrations --check --dry-run` → `No changes detected`, `migrate --check`
clean (both migrations applied), `node --check` clean for all 13 JS modules,
and `manage.py test` → **`Ran 219 tests … OK`**.

## 10. Real LLM integration (Phase 9, 2026-12-29)

- **Operator configuration:** real key lives only in git-ignored `.env`;
  OpenRouter uses `LLM_PROVIDER=openai-compatible`,
  `LLM_BASE_URL=https://openrouter.ai/api/v1`, `LLM_MODEL=openai/gpt-4o-mini`.
  `.env.example` documents OpenRouter, OpenAI and local OpenAI-compatible
  examples with no real credentials.
- **Strict chat:** all three of `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL` are
  required (empty defaults). When `LLM_PROVIDER=openai-compatible` is selected,
  incomplete config and provider failures surface as chat errors
  (`status=error`, `deterministic=false`, provider preserved in metadata); chat
  never silently falls back to extractive answers. `LLM_PROVIDER=disabled`
  remains the explicit offline/demo mode.
- **Agent coverage:** Repository QA, Documentation, Code Understanding and
  Change Impact all use the configured provider over snapshot-scoped retrieved
  evidence; citations are validated against retrieved snapshot chunks and
  fabricated ids rejected. Documentation/Understanding/Impact report
  LLM-assisted only when a draft/narrative was produced, otherwise keep their
  deterministic output with a stated limitation.
- **Test isolation:** test mode forces LLM disabled so a developer `.env` key is
  never used by the suite; LLM integration tests use `override_settings` and a
  mocked HTTP layer.
- **Live check:** real OpenRouter QA call on `billing-service` rev2 returned an
  answer citing `billing/invoice.py` lines 23–39 and 34–35.
- **Final gate:** `manage.py check` clean; `makemigrations --check --dry-run`
  clean; `migrate --check` clean; `node --check` clean; `manage.py test` →
  **`Ran 227 tests … OK`**.

## 11. Final working web (Phase 10, 2026-12-29)

- **Real-LLM live flow:** fresh temp DB + temp data root with the real
  OpenRouter `.env`; ZIP upload → ingestion → LLM documentation, explain,
  impact report, chat, memory and settings all succeeded through the real
  HTTP forms/endpoints. Headless Chrome/CDP sweep: **126/126** checks across
  12 pages at 1440/768/360 (markers, no overflow, no console/network errors,
  typing-placeholder → LLM answer replacement, citations, drawers, inspector).
- **Production static files:** added pinned `whitenoise==6.12.0` and
  `WhiteNoiseMiddleware`; `collectstatic` output is served by gunicorn.
  `STATIC_ROOT` honours `DJANGO_STATIC_ROOT`; `staticfiles/` is git-ignored.
- **Image safety:** added `.dockerignore` excluding `.env`, local virtualenvs,
  runtime data, caches and build output so the real API key cannot be baked into
  the image.
- **Production secret guard:** with `DEBUG=False`, reject placeholder markers
  (`dev-insecure`, `change-me`, `changeme`, `replace-me`) and secrets shorter
  than 32 characters at startup.
- **Compose wiring:** forwards TLS/cookie/HSTS, demo flag, LLM budgets and
  embedding model/dim into web/worker; `LLM_BASE_URL`/`LLM_MODEL` default to
  empty (strict config); worker receives the same `DJANGO_DEBUG` /
  `DJANGO_SECRET_KEY`; web healthcheck probes `/accounts/login/`.
- **Production smoke:** `collectstatic` copied 152 files; gunicorn with
  `DJANGO_DEBUG=False` served login/overview/static CSS+JS (200), security
  headers, CSRF rejection (403) and `/demo/` disabled (404); a real OpenRouter
  chat over HTTP returned `source=llm`, `deterministic=false` and citation
  `billing/invoice.py:23-39`.
- **Tests (+2 → 229):** production settings guard and WhiteNoise middleware
  verified in a clean subprocess.
- **Final gate:** `manage.py check` clean; `makemigrations --check --dry-run`
  clean; `migrate --check` clean; `node --check` clean (13 modules);
  `manage.py test` → **`Ran 229 tests … OK`**.
- **Remaining deviations:** Docker Compose itself could not be launched here
  (no Docker daemon); the gunicorn/WhiteNoise production path it wraps was
  verified directly. SQLite/eager Celery remain the local defaults.

## 12. Richer project documentation (Phase 11, 2026-12-29)

- **Narrative sections:** project-scope LLM drafting now requests exact
  headings — Short description, Purpose and problem solved, Key features, Who
  benefits, Typical use cases, How it works, Getting started and usage — with a
  project-scope `max_tokens` floor of 2600. Prompt rules require grounding in
  structural facts + evidence, label inferences, forbid invented features/users,
  require `[chunk:<id>]` citations, and require "Not stated in the repository
  evidence." where evidence is missing.
- **Evidence selection:** project scope uses `k=10` with a query built from
  project name, description, summary and documentation terms; README/docs chunks
  (source files of kind document, prioritised readme/docs paths) are prepended
  to retrieval results so they survive `LLM_EVIDENCE_CHAR_BUDGET`. Project
  description is passed as verified metadata.
- **Verified facts preserved:** deterministic `_project_facts_block` (Repository
  at a glance, language breakdown, module structure, key components, API
  endpoints, dependencies, limitations, source references) is appended after
  the LLM narrative; model citations are validated against retrieved chunks and
  fabricated ids rejected as before.
- **Deterministic mode:** `_project_doc` opens with a Project summary containing
  the project description and a README/documentation excerpt (or a clear
  no-docs note), then the deterministic facts tables.
- **Live verification:** real OpenRouter call on `billing-service` rev2 produced
  all 7 narrative sections + tables (6,606 chars, 28 valid citations,
  `deterministic=false`); unsupported use-case/getting-started sections said
  "Not stated in the repository evidence."
- **Tests (+1 → 230):** summary/README excerpt deterministic test and expanded
  mocked LLM assertions (outline headings, grounding rules, README evidence,
  token budget, preserved tables/references).
- **Final gate:** `manage.py check` clean; `makemigrations --check --dry-run`
  clean; `migrate --check` clean; `node --check` clean; `manage.py test` →
  **`Ran 230 tests … OK`**. No templates/static changed (standalone export
  unchanged).

## 13. Public About DevInsight page (Phase 12, 2026-12-29)

- **Route and shell:** added public `/about/` (`projects:about`, GET/HEAD,
  no login, zero DB queries), rendered through `templates/base_workspace.html`
  with anonymous-safe navigation: project switcher, workspace groups and
  sign-out form are hidden for signed-out visitors, who see Sign in / Create
  account links, an Account group, a sidebar footer and a brand link back to
  `/about/`. Signed-in visitors keep the full workspace shell and see the
  About nav item active.
- **Page content:** `templates/about.html` + `static/css/about.css` cover what
  DevInsight is (digital twin, four agents, memory/history), the ingestion →
  static parsing → snapshot vector index → exploration/agent workflow, all nine
  workspace modules, typical uses, and privacy/isolation/grounding guarantees
  (static analysis only, owner-scoped 404 isolation, optional default-off LLM,
  validated citations and explicit evidence gaps). The `/demo/` link is gated
  by `DEMO_UI_ENABLED`, and no demo files/tests were changed.
- **Links and tests:** About links added to the sidebar (all shell pages),
  login and register pages, and sidebar footer. `tests/test_pages.py` gains
  four tests (anonymous 0-query content, demo-link gating, auth-page links,
  signed-in links/sidebar) → **234 tests**.
- **Final gate:** `manage.py check` clean; `makemigrations --check --dry-run`
  clean; `migrate --check` clean; `node --check` clean (13 modules); 53/53
  templates compile in both main and standalone export; **`Ran 234 tests …
  OK`**. Standalone export `templates/`/`static/` synced (except its
  export-only `templates/demo/projects.html`).
