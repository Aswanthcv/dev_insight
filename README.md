# DevInsight — AI-powered software intelligence platform

DevInsight ingests a repository (ZIP upload, folder upload or a public GitHub
URL), builds a **Digital Twin** (files, symbols, dependency graph, semantic
chunks, embeddings) and runs four **grounded AI agents** over that snapshot:

| Section | What it does |
|---|---|
| **Overview** | Real snapshot metrics: languages, symbols by kind, largest files, commits, provenance and limitations. |
| **Explorer** | Lazy file tree + escaped, line-numbered source viewer with symbol list and "explain this file" action. |
| **Digital Twin** | Files, symbols, relationships, dependencies, commits and unresolved-reference tables with a node inspector. |
| **Architecture** | Layered SVG graph with pan/zoom, node detail panel and an accessible relationship table. |
| **Documentation Centre** | Documentation Agent output persisted per snapshot and scope (project / file / symbol / API reference), Markdown + download, plus inline Code Understanding explanations for file and symbol documents. Project docs include narrative sections (description, purpose, key features, beneficiaries, use cases, how it works, getting started) grounded in README/docs evidence, with deterministic module/component/API/dependency tables always appended. |
| **Change Impact** | Change Impact Agent: direct and transitive dependents, evidence paths, risk, suggested tests and stated uncertainty. |
| **AI Chatbot** | Repository QA Agent over retrieval with verified file/line citations and an explicit insufficient-evidence answer. |
| **Organizational Memory** | Save / edit / search / tag / archive decisions, scoped to the project and used by agents as *recorded decisions*. |
| **Project Settings** | Metadata, snapshot history, re-index, cleanup records and name-confirmed deletion. |

Everything rendered comes from the database. No fabricated metrics, no
invented citations, no frontend framework and no Node build step.

## Feature scope

DevInsight is intentionally limited to the capabilities below; new product
features should not be added outside this boundary.

**Core pipeline**

1. **Project input** — upload a project folder/archive or provide a GitHub repository URL.
2. **Ingestion and parsing** — scan the project for source files, documentation, APIs, dependencies, classes, functions, imports, function calls, commit history and project metadata.
3. **Digital Twin** — structured files, folders, classes, functions and relationships, a dependency/architecture graph, and semantic embeddings used as the central knowledge representation.
4. **Multi-agent AI processing** — four specialised agents coordinated by the orchestration engine:
   - **Documentation Agent** — project, file, class, function and API documentation.
   - **Code Understanding Agent** — explains source code, components and their relationships.
   - **Change Impact Analysis Agent** — analyses a proposed modification, its affected components and produces a Change Impact Report. *Kept in scope.*
   - **Repository QA Agent** — project-specific chatbot using retrieval-augmented generation over the Digital Twin and vector store.
5. **Organizational Memory** — record, search and retrieve decisions and project knowledge, which can also ground chatbot answers.

**Dashboard sections (the only user-facing product sections)**

1. Project Overview
2. Project Explorer
3. Digital Twin
4. Documentation Centre
5. Architecture Visualization
6. Change Impact Analysis
7. AI Chatbot
8. Organizational Memory

**Allowed supporting surfaces** (utilities, not additional product features):
authentication, project list/switcher, ingestion/job status, Project settings
(metadata, re-index, snapshot history and name-confirmed deletion), the
public `/about/` overview page describing DevInsight's workflow and safeguards,
the clearly-labelled sample-data preview at `/demo/` with its UI kit and
read-only Add project walkthrough, navigation chrome (collapsible groups,
pinned projects, command palette, breadcrumbs, prev/next pagers), and Django
admin.

**Out of scope** — do not add new agents, dashboard sections or adjacent
products such as analytics dashboards, notifications, issue trackers, team
collaboration, code editing/PR generation, CI/CD or deployment tooling.
Described features should stay within the behaviour listed above.

## Workspace UI and routes

Every live page is rendered through the shared workspace shell
(`templates/base_workspace.html`): project-aware sidebar, project switcher,
breadcrumbs, active navigation, mobile drawer, command palette, toasts, native
dialog/drawer primitives and job polling. It shares the responsive design
system and vanilla-JS helpers with the sample-data `/demo/` preview. Auth pages
use `base_auth.html`; the old `base.html` shell is retired. No frontend
framework or Node build step is used. The public `/about/` page reuses the
same shell with anonymous-safe navigation (sign-in/create-account links
instead of the project switcher and sign-out form) and does not query the
database.

| Route | Page |
|---|---|
| `/` (also `/projects/`) | Projects list (cards, status, running-job polling, failed-cleanup retry) |
| `/about/` | Public About DevInsight overview (GET/HEAD, no login, zero DB queries, linked from the sidebar and auth pages) |
| `/new/` (also `/projects/new/`) | Add project (ZIP, folder upload or public GitHub URL) |
| `/projects/<project_id>/overview/` | Overview (ready / processing / failed / draft states) |
| `/projects/<project_id>/explorer/` | Explorer (lazy tree, source viewer, symbols, explain file) |
| `/projects/<project_id>/twin/` | Digital Twin tables and node inspector |
| `/projects/<project_id>/architecture/` | Architecture graph, filters, node detail and relationship table |
| `/projects/<project_id>/documentation/` | Documentation Centre (generate/regenerate, citations, download) |
| `/projects/<project_id>/impact/` | Change Impact compose form and saved reports |
| `/projects/<project_id>/chat/` | AI Chatbot sessions, citations and source drawer |
| `/projects/<project_id>/memory/` | Organizational Memory (search, tags, status, dialogs, archive/restore) |
| `/<project_id>/settings/` (also `/projects/<project_id>/settings/`) | Project settings (metadata, snapshots, re-index, cleanup retry, delete) |
| `/demo/` | Sample-data-only UI preview (GET-only, no login, zero DB queries) |

Failed cleanup records (storage, vectors or database deletion) are listed with a
**Retry cleanup** action in Project settings and on the Projects page. Orphaned
records left after a project row is gone can also be retried from the CLI with
`python manage.py retry_cleanup` (optionally `--id <record-uuid>`).

---

## 1. Prerequisites

- **Python 3.12 or 3.13** (this workspace runs 3.13.5)
- **Git** on `PATH` (required only for GitHub ingestion and git history capture)
- ~2 GB free RAM: `sentence-transformers` loads a PyTorch model
- Optional for production: **PostgreSQL 16**, **Redis 7**, **Docker** + Compose

## 2. Setup (Windows and Linux/macOS)

```bash
# 1. virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# 2. dependencies (pinned)
pip install -r requirements.txt

# 3. environment (optional — every value has a working default)
copy .env.example .env        # Windows
cp .env.example .env          # Linux/macOS

# 4. database
python manage.py migrate

# 5. run
python manage.py runserver
```

Open <http://127.0.0.1:8000/> and register, or seed a demo account (below).

### Environment variables

All settings are read from the environment (or `.env`); `.env.example` lists
every key with its default. The ones you are most likely to change:

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | dev key | Set a random value in production. |
| `DJANGO_DEBUG` | `True` | `False` in production. |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated hosts. |
| `POSTGRES_DB` | *(empty)* | Empty → SQLite; set → PostgreSQL. |
| `DEVINSIGHT_DATA_ROOT` | `./data` | Private source/snapshot storage. |
| `CELERY_TASK_ALWAYS_EAGER` | `True` | `True` = synchronous dev ingestion; `False` + Redis = real workers. |
| `EMBEDDING_PROVIDER` | `sentence-transformers` | `hashing` = deterministic offline embedder. |
| `VECTOR_BACKEND` | `chroma` | `local` = NumPy store, no ChromaDB service. |
| `LLM_PROVIDER` | `disabled` | `openai-compatible` + `LLM_BASE_URL`/`LLM_API_KEY`/`LLM_MODEL` to enable an LLM (all three required). |
| `DJANGO_STATIC_ROOT` | `./staticfiles` | Destination for `collectstatic`; served by WhiteNoise under gunicorn. |
| `AI_RATE_LIMIT_PER_MINUTE` | `30` | Per-user, per-agent-task limit. |
| `QA_MIN_RELEVANCE` | `0.25` | Minimum retrieval score before a QA answer is claimed. |

### Database and Redis

- **Development default:** SQLite at `data/db.sqlite3` and eager Celery
  (`CELERY_TASK_ALWAYS_EAGER=True`) — no external services needed.
- **PostgreSQL:** set `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`,
  `POSTGRES_HOST`, `POSTGRES_PORT`; `settings.py` switches automatically.
- **Redis + workers:** set `CELERY_TASK_ALWAYS_EAGER=False`,
  `CELERY_BROKER_URL=redis://localhost:6379/0` and run:

```bash
celery -A config worker --loglevel=info
```

In eager mode ingestion runs inline in the request (a daemon thread keeps the
UI responsive), so no worker is required.

## 3. Demo workflow

```bash
python manage.py load_demo
# Created user 'demo' (password 'demo-passw0rd!') and ingested
# fixtures/demo_project → /projects/<uuid>/overview/
```

Manual equivalent: **Add project → ZIP upload** and select an archive built
from `fixtures/demo_project/`:

```bash
cd fixtures
python -m zipfile -c demo_project.zip demo_project
```

The fixture contains Python modules with imports/functions/classes
(`billing/*.py`), JavaScript (`web/*.js`), a `requirements.txt`,
`package.json` and a `README.md`, so counts, symbols, graph edges, chunk
citations and language composition all have known ground truth.

## 4. Commands

```bash
python manage.py check                     # system checks
python manage.py makemigrations --check --dry-run   # no missing migrations
python manage.py migrate                   # apply migrations
python manage.py test                      # full test suite (234 tests)
python manage.py test tests.test_agents    # one module
python manage.py load_demo                 # seed demo data
python manage.py runserver                 # dev server
celery -A config worker --loglevel=info    # production worker
```

**Verification results (this workspace, 2026-12-29):**

| Command | Result |
|---|---|
| `python manage.py check` | `System check identified no issues (0 silenced)` |
| `python manage.py makemigrations --check --dry-run` | `No changes detected` |
| `python manage.py migrate --check` | Exited 0; no pending migrations |
| `python manage.py test` | `Ran 234 tests … OK` |
| `node --check static/js/*.js` | Clean for all 13 modules |
| Template compilation | 53/53 templates compile in both DevInsight and the standalone export |
| Live ingestion/lifecycle acceptance | Folder upload, unsafe-folder rejection, public GitHub clone, re-index to rev2, settings save and exact-name delete cleanup → **34/34** checks; post-reindex section/API sweep → **40/40** |

Headless-Chrome/CDP browser sweeps additionally verified the live workspace at
1440/768/360 (final parity 127/127, live acceptance 123/123) with no horizontal
overflow, console exceptions or failed requests. See `PROGRESS.md` for the
full chronological log and Phase 6–7 acceptance evidence.

## 5. Configuration guides

### Embeddings (download on first use)

`EMBEDDING_PROVIDER=sentence-transformers` downloads
`sentence-transformers/all-MiniLM-L6-v2` (~90 MB) from Hugging Face on first
run. Set `HF_HOME`/`TRANSFORMERS_CACHE` to control the cache location, or set
`EMBEDDING_PROVIDER=hashing` for a fully offline, deterministic embedder
(retrieval quality is lower and the UI labels it as degraded). The provider,
model name and dimension actually used are recorded on every snapshot; changing
them requires a **re-index**.

### External LLM (optional, privacy relevant)

With `LLM_PROVIDER=disabled` (default) **no repository text leaves the
machine**: agents run deterministic, clearly-labelled analysis and the UI shows
"no LLM configured". To enable generation, set `LLM_PROVIDER=openai-compatible`
and supply all three of `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL` (model IDs
are endpoint-specific). Example for **OpenRouter**:

```env
LLM_PROVIDER=openai-compatible
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_API_KEY=sk-or-v1-...
LLM_MODEL=openai/gpt-4o-mini    # exact ID from https://openrouter.ai/models
```

OpenAI directly uses `LLM_BASE_URL=https://api.openai.com/v1` with an OpenAI key
and model ID; local servers such as Ollama/vLLM use their own `/v1` URL. Keep
the real key only in the git-ignored `.env` (or deployment environment).

When `LLM_PROVIDER=openai-compatible` is selected but incomplete, or the
provider call fails, **chat shows a configuration/provider error** and never
silently substitutes extractive answers. Documentation, Code Understanding and
Change Impact keep their deterministic structural output and state the LLM
failure in their limitations; Change Impact's narrative is optional. The test
suite forces LLM mode off so a developer `.env` with a real key never triggers
network calls from tests.

**Richer project documentation:** when an LLM is configured, project-scope
documentation adds narrative sections — short description, purpose and problem
solved, key features, who benefits, typical use cases, how it works, and getting
started/usage — synthesised from README/documentation chunks, the project
description, docstrings, routes and manifests. Claims must cite validated
evidence; unsupported sections say "Not stated in the repository evidence" and
inferences are labelled. The deterministic repository tables and source
references are always appended, so model prose never drops structural facts.
Without an LLM, the deterministic document includes a Project summary with the
project description and a README excerpt. For best results, fill the project
description in Settings and include a `README.md` describing purpose, audience
and usage.

Privacy: only the retrieved evidence chunks (bounded by
`LLM_EVIDENCE_CHAR_BUDGET`) are sent to that endpoint, quoted as data inside a
sanitised prompt wrapper. Uploaded code is never executed, never logged and
never sent anywhere else. Memory entries are included only as recorded
decisions. When an external provider is configured, the Add project form,
Explorer, Documentation Centre, Change Impact and AI Chatbot pages display a
banner naming the provider, model and endpoint so data leaving the machine is
disclosed before generation.

### Static analysis coverage

| Language | Parser | Coverage |
|---|---|---|
| Python | stdlib `ast` | symbols, imports, calls, inheritance, decorators, line ranges |
| JavaScript / TypeScript | Tree-sitter (`tree-sitter-javascript`) | symbols, imports, calls; recorded as partial where the grammar cannot resolve a construct |
| Other text languages | lexical fallback | files are indexed, chunked and searchable; a snapshot limitation records the parser gap |
| Manifests | `requirements.txt`, `pyproject.toml`, `setup.py`, `package.json` | package + version constraints → dependency nodes |
| Markdown / docs | `markdown` + `bleach` | indexed as documents, sanitised on render |
| Git history | `GitPython` | commits, authors, timestamps when a `.git` directory exists |

## 6. Production with Docker Compose

```bash
cp .env.example .env          # set DJANGO_SECRET_KEY, passwords, hosts
docker compose up --build     # PostgreSQL + Redis + web + worker
```

`docker-compose.yml` runs migrations on web start; the worker consumes
`ingestion.run_ingestion_job` from Redis while the web process (gunicorn, 3
workers) serves HTTP. Static files are collected at image build time and served
by WhiteNoise, so no separate nginx/static volume is required. `.dockerignore`
keeps `.env`, `venv/`, `data/` and other local artefacts out of the image.
The web service healthcheck probes `/accounts/login/`.

Production notes:

- In production (`DJANGO_DEBUG=False`) the app refuses to start with a
  placeholder/weak `DJANGO_SECRET_KEY`; generate a random 32+ character value.
- Terminate TLS in front of the app and set `DJANGO_SECURE_SSL_REDIRECT=True`,
  `DJANGO_SESSION_COOKIE_SECURE=True`, `DJANGO_CSRF_COOKIE_SECURE=True` and
  `DJANGO_SECURE_HSTS_SECONDS=31536000`. Compose forwards these variables,
  `DEVINSIGHT_DEMO_UI` and the LLM/embedding/retrieval budgets from `.env`.
- Compose defaults `LLM_BASE_URL` and `LLM_MODEL` to empty (like settings), so
  enabling `LLM_PROVIDER=openai-compatible` requires all three LLM values
  explicitly; it never injects a hidden provider/model.
- `DEVINSIGHT_DATA_ROOT` must be a persistent volume shared by `web` and
  `worker` (the compose file mounts `appdata` on both).
- ChromaDB persists under `DEVINSIGHT_CHROMA_DIR` in the same volume.
- Budget: 2 vCPU / 4 GB RAM is comfortable for a small team; the embedding
  model adds ~1 GB RSS per worker, so scale workers horizontally rather than
  raising concurrency on one box.

## 7. Security assumptions

- **Ownership:** every project-scoped endpoint resolves the project for the
  current user; foreign resources return **404, never 403** (no existence
  oracle). Verified across pages and JSON APIs in `tests/test_access.py`.
- **Archives:** size, expanded-size, file-count and per-file limits; path
  traversal, absolute paths, drive letters, symlinks and unsafe members are
  rejected before extraction; secret-looking files (`.env*`, `id_rsa*`,
  `*.pem`, `secrets.yaml`, …) are excluded from indexing and recorded as a
  limitation.
- **GitHub:** HTTPS `https://github.com/…` only — credentials in the URL,
  other hosts, look-alike hosts, query/fragment and deep `/tree/…` paths are
  rejected; clone uses an argument array (no shell), `GIT_TERMINAL_PROMPT=0`,
  no submodule recursion and a hard timeout.
- **No code execution:** uploaded content is read as bytes only — never
  imported, never run, never rendered unescaped.
- **CSRF** on every state-changing form, **HTML escaping** by default,
  **bleach-sanitised Markdown** for generated documents, **no `innerHTML`**
  with raw repository text in the browser code.
- **Credentials** come from environment variables only; `.env` is
  git-ignored and never read into the repository.
- **Rate limiting:** per-user, per-agent-task (`AI_RATE_LIMIT_PER_MINUTE`),
  with a clear "rate limit reached" message instead of a silent failure.
- **Cross-project isolation:** vector collections are named per snapshot and
  every query carries mandatory `project_id`/`snapshot_id` metadata filters;
  chat, search and citations are snapshot-scoped (tests assert this).

## 8. Known limitations and deviations

1. **Python 3.13 instead of 3.12** — 3.12 is not installed in this
   workspace; Django 5.2 LTS supports both and all pins work on 3.12/3.13.
2. **No local PostgreSQL/Redis** — verified flows run on SQLite + eager
   Celery; Compose provides the production services (documented, not executed
   in this environment).
3. **Browser smoke checks are not part of the automated test suite** — every
   endpoint and flow is covered by the Django test client (234 tests), and the
   UI was exercised with headless Chrome/CDP at 1440/768/360 during
   development; no Playwright suite is bundled.
4. **Private repositories are out of scope** (per MASTER_PROMPT); only public
   GitHub repositories are cloned, and only over HTTPS.
5. **Tree-sitter covers JavaScript/TypeScript**; other languages are browsable
   and searchable but get a parser-limitation note on the snapshot.
6. **Deterministic mode is not a large language model.** Without a configured
   provider, documentation/impact/chat answers are built from the evidence
   itself (quoted chunks, graph traversal) and labelled as such — the UI never
   presents them as model-generated prose.
7. **Embedding model download requires network** on first use; the hashing
   fallback keeps the platform fully usable offline.
8. **`docker compose` was not executed** in this environment (no Docker
   daemon), so the Compose file is provided as configuration, not as a
   verified run. The production web path it wraps was verified directly with
   gunicorn + `DJANGO_DEBUG=False` + WhiteNoise + `collectstatic` and a real
   OpenRouter chat request.
9. **Spec-compatible route aliases** — the canonical project-list and add-project
   routes remain `/` and `/new/` (existing links, tests and the README workflow);
   `/projects/`, `/projects/new/` and `/projects/<project_id>/settings/` are also
   served to match `ARCHITECTURE.md`.
10. **Playful illustrated styling** — `static/css/playful.css` and the bundled
    SVG illustrations add a warmer visual layer than the restrained baseline in
    `UI_DESIGN.md`. This was an intentional user-directed change (2026-12-28);
    layout, responsive behaviour, accessibility and controls remain unchanged.
11. **Embedding-mismatch protection** — semantic search verifies the snapshot's
    recorded provider, model and dimension against the active embedder; a
    mismatch skips semantic results with an explicit re-index note instead of
    comparing incompatible vectors. Changing the provider/model still requires
    a re-index to restore semantic search.

## 9. Repository layout

```
config/          settings (env-driven), urls, celery, wsgi/asgi
apps/
  accounts/      registration, login, logout (Django auth views)
  projects/      project CRUD, jobs, re-index, deletion, access helpers
  ingestion/     8-stage pipeline, parsers, chunking, git history, staging
  digital_twin/  files, symbols, graph, dependencies, chunks + services
  intelligence/  embeddings, vector store, retrieval, citations,
                 providers, 4 agents, orchestration, views
  memory/        organisational memory CRUD/search/archive
  dashboard/     overview metrics
templates/       server-rendered Django templates: workspace shell, 8 sections,
                 About page, auth pages and the /demo/ preview
static/css/      design-system tokens/components + workspace shell, About and parity styles
static/js/       vanilla JS modules (no framework, no build step)
tests/           234 tests: ingestion, agents, demo preview, pages, access,
                 memory, projects, security, git, javascript, workspace views
fixtures/demo_project/  known-good demo repository
DevInsight/      reference specification documents
```

**Standalone UI export:** the sibling `devinsight_ui/` project (when present)
mirrors `templates/` and `static/` with its own minimal settings and
`manage.py check`. Sync those two directories when changing UI files, keeping
its export-only `templates/demo/projects.html` customization intact.

## 10. Test suite

`python manage.py test` runs 234 tests (about 20–60 seconds depending on
machine load):

| Module | Tests | Covers |
|---|---|---|
| `tests/test_ingestion.py` | 26 | pipeline success, symbols/edges/evidence, deps, chunks, metrics, embeddings, re-index, traversal/symlink/empty/bad-zip rejection, GitHub URL rules |
| `tests/test_agents.py` | 33 | all four agents, citations, insufficient evidence, cross-project isolation, cycles, chat, provider privacy note, embedding-metadata mismatch, mocked LLM integration for every agent (model/evidence prompt, validated citations, provider/config errors without extractive fallback), richer project-documentation outline + README-backed summary |
| `tests/test_demo.py` | 40 | `/demo/` hub, styleguide and all nine sections are sample-data-only, GET-only, no login and zero DB queries |
| `tests/test_workspace_views.py` | 48 | live workspace shell/Overview/Settings states and actions; Explorer, Digital Twin, Architecture, Documentation (API reference + explain action), Change Impact, Chat and Memory parity; AJAX, CSRF, validation and ownership contracts |
| `tests/test_pages.py` | 17 | every section renders for the owner, metrics, explorer/tree/graph APIs, login required; public `/about/` content, demo-link gating, sidebar/auth links and zero-query anonymous render |
| `tests/test_access.py` | 8 | cross-owner 404s (never 403), file content, document download, snapshot-scoped search |
| `tests/test_memory.py` | 10 | create/edit/search/tag/archive, escaping, cross-project 404 |
| `tests/test_projects.py` | 25 | create from ZIP/folder, traversal rejection, job status, re-index, retry, spec-route aliases, deletion of rows + storage, read-only source removal, tracked cleanup failures and retry, external-LLM privacy banner |
| `tests/test_security.py` | 18 | CSRF enforcement, HTML escaping, secret-file skipping, rate limits, error pages, auth flow, production placeholder-secret rejection and WhiteNoise static middleware |
| `tests/test_git.py` | 7 | local clone mechanics, clone failure, honest network errors, public-only GitHub URL validation, failed re-index keeps the active snapshot |
| `tests/test_javascript.py` | 2 | JS module call-graph sanity: no module calls a helper that only exists in another page's script |

Test mode is detected in `settings.py` (`manage.py test`) and switches to
hashing embeddings, the local vector store, a temp `DATA_ROOT`, a high rate
limit and `LLM_PROVIDER=disabled`, so the suite is offline, fast, never calls a
configured paid LLM and never touches your data directory. LLM integration tests
opt in with `override_settings` and a mocked HTTP layer.
