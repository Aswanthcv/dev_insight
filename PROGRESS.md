# DevInsight — Progress Log

Status legend: **done** (implemented + tested) · **partial** · **not started**

Last updated: 2026-12-28

---

## Milestone status (mapped to `IMPLEMENTATION_PLAN.md`)

| Milestone | Status | Evidence |
|---|---|---|
| **M1** Django foundation, auth, models, navigation | **done** | `config/` settings (env-driven), 7 apps, all migrations applied, register/login/logout, sidebar/topbar design system (`static/css/*`, `templates/base.html`) |
| **M2** Ingestion pipeline (ZIP / folder / GitHub) | **done** | 8-stage pipeline `apps/ingestion/services/pipeline.py`, staging validation, AST + Tree-sitter parsers, manifests, git history, job stages/retry, atomic activation |
| **M3** Digital Twin, Explorer, Overview, Architecture | **done** | persisted graph entities, NetworkX analysis layer, Explorer tree/viewer, Overview metrics, Digital Twin tables, layered SVG architecture view |
| **M4** Chunking, embeddings, retrieval, citations | **done** | symbol-aware chunks, Sentence Transformers + hashing fallback, ChromaDB + local NumPy fallback, hybrid retrieval, citation validator |
| **M5** Agents, orchestration, documentation, chat, impact | **done** | 4 agents, `run_agent` dispatcher, `AgentRun` audit rows, provider adapter (disabled/openai-compatible), persisted docs, chat sessions, impact reports |
| **M6** Memory, re-index, deletion, hardening | **done** | memory CRUD/search/tag/archive, re-index reuse, deletion removes rows + storage + vectors with `CleanupRecord`, ownership/CSRF/rate limits |
| **M7** Verification, accessibility, docs, deployment | **done** | 117 tests, README, `.env.example`, `.gitignore`, pinned `requirements.txt`, Dockerfile + Compose, demo command, this log |
| **M8** UI-first redesign + live adoption (phase 5) | **done** | Sample-data preview of all 9 sections in `/demo/`, shared `static/css/workspace.css` + `static/js/workspace.js`, live Overview and Project settings on `templates/base_workspace.html` with real data, forms, dialogs and job polling; 174 tests pass |

---

## Verification results (actual, 2026-12-18)

| Command | Result |
|---|---|
| `python manage.py check` | `System check identified no issues (0 silenced).` |
| `python manage.py makemigrations --check --dry-run` | `No changes detected` |
| `python manage.py migrate` | 9 app migrations applied, then `No migrations to apply.` |
| `python manage.py test` | **`Ran 117 tests … OK`** (54–142s depending on machine load) |
| `python manage.py load_demo` | `Project 'billing-service' ingested (status=ready, job=succeeded)` |
| `python manage.py runserver` (port 8010) | served login + all sections during the browser smoke pass |
| Browser: live GitHub ingest (`https://github.com/pallets/itsdangerous`) | HTTPS clone, all 8 stages → `READY`: 46 files, 159 symbols, 208 embedded chunks, 234 nodes / 339 edges, 100 real commits (107.5s pipeline) |
| Browser: delete of that GitHub project | redirected with success, no 500; source tree with read-only `.git` pack files, rows and vector collection all removed; Chroma left with only the demo collections |

### Test suite breakdown

| Module | Tests | Status |
|---|---|---|
| `tests/test_ingestion.py` | 26 | pass |
| `tests/test_agents.py` | 23 | pass |
| `tests/test_pages.py` | 13 | pass |
| `tests/test_security.py` | 16 | pass |
| `tests/test_projects.py` | 14 | pass |
| `tests/test_memory.py` | 10 | pass |
| `tests/test_access.py` | 8 | pass |
| `tests/test_git.py` | 5 | pass |
| `tests/test_javascript.py` | 2 | pass |
| **Total** | **117** | **pass** |

---

## Work completed (chronological)

1. **Spec review** — read `MASTER_PROMPT`, `ARCHITECTURE`, `AI_AGENTS`, `UI_DESIGN`,
   `ACCEPTANCE`; wrote `IMPLEMENTATION_PLAN.md` (milestones, decisions, deviations).
2. **Scaffold** — `config/` (settings with `.env` loader, celery, urls, wsgi/asgi,
   storage), 7 apps, models for every entity in ARCHITECTURE.md, migrations created
   and applied.
3. **Ingestion** — staging + validation (size/count/traversal/symlink/secret rules),
   extractors (ZIP, folder, GitHub clone), parsers (Python `ast`, Tree-sitter JS/TS,
   manifests, markdown), chunking, embeddings, vector indexing, git history, metrics,
   atomic snapshot activation, retry/re-index reuse.
4. **Intelligence** — embedding providers, vector-store facade (ChromaDB/local),
   hybrid retrieval, citation validation, provider adapter, 4 agents, orchestration
   with rate limiting and `AgentRun` audit rows.
5. **Interfaces** — thin views + forms for all 9 sections, JSON APIs for tree/file/
   graph/node/search, job polling endpoints, chat AJAX endpoint.
6. **Design system** — `tokens.css` / `base.css` / `components.css` / `pages.css`,
   `base.html` + `base_auth.html`, vanilla JS modules (`app`, `job`, `project_new`,
   `settings`, `explorer`, `architecture`, `citations`, `documentation`, `impact`,
   `chat`).
7. **Tests** — 117 tests across 9 modules (see table above).
8. **Delivery** — `README.md`, `.env.example`, `.gitignore`, pinned
   `requirements.txt`, `Dockerfile`, `docker-compose.yml`, `load_demo` management
   command, this progress log.

---

## Fixes made during verification (worth knowing)

- **Browser smoke pass found a real 403:** `CSRF_COOKIE_HTTPONLY=True` made every
  AJAX POST (chat, explain) fail with `CSRF token missing`, invisible to the Django
  test client. The cookie is now readable by JS, `DI.csrfToken()` falls back to a
  rendered hidden field, and `chat.js` sends `X-CSRFToken`. Regression test:
  `CsrfTests.test_csrf_cookie_is_readable_by_javascript`.
- **ChromaDB multi-key filters** must be wrapped in `$and`; a flat
  `{"project_id": ..., "snapshot_id": ...}` raised `Expected where to have exactly
  one operator`, silently disabling semantic search (retrieval degraded to keyword
  matching). `_chroma_where()` now normalises the filter.
- **Doubled symbol qualification:** both parsers prepended the module name while the
  scope stack already held module-qualified names, producing
  `billing.invoice.billing.invoice.Invoice.total`. Fixed in `python_parser.py`
  (`_qual`) and `javascript_parser.py` (`qual`); the demo project was re-indexed.
- **`ReferenceError: currentProjectId is not defined`** — the Explorer's
  "Explain this file" citation links called a helper that only existed in
  `architecture.js`, so the answer was replaced by an error box. `DI.projectId()`
  now lives in `app.js` and both modules use it; `tests/test_javascript.py`
  statically checks that no module calls a helper defined only in another page's
  script (verified by mutation: reintroducing the call fails the suite).
- **Live GitHub acceptance test found a deletion crash:** deleting a project
  ingested from GitHub raised `IntegrityError: NOT NULL constraint failed:
  projects_cleanuprecord.collection`. Two causes: git pack files are read-only
  on Windows, so `shutil.rmtree` failed halfway (orphaning the stored source),
  and the failure recorder then passed `collection=None` into a NOT NULL column,
  turning a trackable cleanup failure into a 500 with no record of the debris.
  `services/fsutil.py::rmtree_force()` clears read-only attributes and retries;
  `_record_cleanup_failure()` coerces the value and can never propagate.
  Regression tests: read-only source removal, cleanup failure tracked instead
  of raised, staging cleanup of read-only leftovers (all verified by mutation).
- Sidebar links required a project id → links are now project-aware and fall back
  to the project list when no project is selected (`templates/base.html`).
- `IngestionJob` has no `updated_at`; `retry_job()` was passing it in
  `update_fields` and crashed on retry — removed.
- Chat view passed `_message_payload()` without the `project` argument — fixed.
- `validate_citations()` raised `ValidationError` on a malformed chunk id (an
  LLM could produce one) — malformed ids are now rejected as invalid citations.
- Added a **QA relevance floor** (`QA_MIN_RELEVANCE`): chunks scoring below the
  floor are not treated as evidence, so unrelated questions get the explicit
  insufficient-evidence answer instead of a confident guess. The floor is raised
  to `0.40` in test mode because the hashing embedder has a higher baseline
  similarity than the sentence-transformer model.
- Secret-file rules extended with `secrets.yaml` / `secrets.yml` / `secrets.toml`.
- Eager ingestion now runs **inline under `manage.py test`**: the daemon-thread
  path contends for SQLite's shared in-memory cache and produced
  `database table is locked` errors in tests.
- Overview gained a **Largest source files** panel (real paths from the
  snapshot) — it also makes the "real data" requirement visible on first load.

---

## UI-first redesign (2026-12-27)

### Preview phases 1–4 (sample data only)
- `/demo/` hub, styleguide and all nine sections (Overview, Explorer, Digital Twin,
  Architecture, Documentation, Change impact, Ask repository, Memory, Project
  settings) rendered for the `billing-service`, `mobile-gateway` and `design-notes`
  sample projects.
- Preview views are `GET`-only, need no login and execute zero DB queries; every
  action stays client-side and is labelled "Preview mode".
- Shared visual layer: `static/css/ds.css` + `static/css/workspace.css` (shell,
  components, Overview/Settings and dialogs); `static/css/preview.css` keeps
  preview-only styles; `static/icons/sprite.svg` with `templates/includes/icon.html`.
- `tests/test_demo.py` + `tests/test_javascript.py`: 39 checks pass.

### Phase 5 — live workspace shell, Overview and Project settings
- `templates/base_workspace.html` + `static/js/workspace.js`: dark sidebar, project
  switcher (own projects only), real nav URLs, signed-in user, sign-out POST,
  server-message toasts, mobile drawer (Escape / scrim / focus trap), native dialogs,
  exact-name delete confirmation gating and job-status polling.
- `apps/projects/context_processors.py` enriches `workspace_projects`,
  `current_project` and `workspace_user` for the shell; the `demo` namespace and
  anonymous requests still receive empty workspace data.
- `apps/projects/presentation.py` maps real snapshots/jobs into view models (status,
  pipeline steps, metrics, limits, provenance) without business-logic changes;
  `apps/dashboard/views.py` (Overview) and `apps/projects/views.py::project_settings`
  build their context from it.
- Live `templates/dashboard/overview.html`: ready, processing (with/without active
  snapshot), failed (with/without active snapshot) and draft onboarding states; real
  re-index dialog, inline retry POST form, live polling, metrics, languages, commits,
  largest source files, provenance, limitations and quick links.
- Live `templates/projects/settings.html` + `templates/projects/includes/`
  (`reindex-dialog.html`, `retry-dialog.html`, `delete-dialog.html`): real
  `ProjectSettingsForm` with CSRF + inline field errors, snapshot timeline (`revN`
  badges, statuses), ingestion history (latest 12 jobs, re-index chips, per-job retry
  only when allowed), cleanup failures, disabled re-index/delete while a job is
  active, danger zone with exact-name delete dialog.
- Un-migrated pages (project list/new, Explorer, Twin, Architecture, Documentation,
  Impact, Chat, Memory) stay on the old `base.html` and old CSS/JS untouched.
- Existing behaviour preserved: cross-owner 404 (never 403), CSRF enforcement,
  anonymous redirects and all POST endpoints.

### Verification (2026-12-27)
- `python manage.py check` → 0 issues; `node --check static/js/workspace.js` → clean.
- `python manage.py test` → **`Ran 174 tests … OK`** (154 prior + 20 new in
  `tests/test_workspace_views.py`).
- Browser QA against the seeded `demo` user / `billing-service` (headless Chrome via
  CDP): 37/37 checks at 360/768/1440 — shell, switcher, mobile drawer, toasts,
  dialogs, delete gating, invalid/valid settings POSTs, re-index/retry/delete forms,
  job polling and ready/building/failed/draft states; 0 horizontal overflow,
  0 console exceptions, 0 network errors.
- Preview regression after shared CSS extraction: `tests.test_demo` +
  `tests.test_javascript` 39/39 OK; all preview views remain GET-only and DB-free.

---

## Playful UI pass (2026-12-28)

User-directed restyle of the Preview `/demo/` experience plus the live Overview and
Project settings screens; all other live pages and every backend flow are unchanged.

- **Warm playful layer** — `static/css/playful.css` loads last from
  `templates/base_workspace.html` and `templates/demo/base.html`. It overrides tokens
  with warm cream surfaces, coral/amber/teal accents (indigo kept for primary
  actions), a deep-blue sidebar with a purple tint, rounder cards/inputs, softer
  shadows and subtle hover-lift / floating micro-motion (disabled under
  `prefers-reduced-motion`).
- **Original illustrations** — six hand-authored SVGs in `static/img/`
  (`illustration-hero.svg`, `illustration-onboarding.svg`, `illustration-ai.svg`,
  `illustration-architecture.svg`, `illustration-memory.svg`,
  `illustration-empty.svg`). `tools.generate_image` was unavailable
  (`Invalid credential`), so these are original vector art in the same palette.
  Used on the hub hero (with floating status chips), draft onboarding cards, chat
  empty state, architecture/memory asides and empty settings lists.
- **Icons** — `static/icons/sprite.svg` gained `command`, `sparkles`, `star`, `pin`,
  `compass`, `keyboard`, `arrow-up-right`, `chevron-up`, `zap`, `rocket`; every name
  is mirrored in `apps/demo/sample_data.py::ICON_NAMES` and covered by the styleguide.
- **Navigation shell** — collapsible sidebar groups (`<details data-nav-group>` with
  colored icon chips; state in `localStorage` `di-nav-groups`, active group always
  opens), pinned/recent project switcher (`[data-pin-project]`, `di-pinned-projects`),
  shared command palette (`templates/includes/command-palette.html`,
  `static/js/shell.js`, Ctrl/Cmd+K or `.pv-topsearch`/`.pv-jump`) filtering projects,
  navigation and recent pages (`di-recent-pages`), and richer breadcrumb pills.
- **Pagers** — live Overview ↔ Project settings and all nine built demo screens
  (`templates/demo/includes/pager.html`) gained prev/next section links.
- **Constraints preserved** — no backend logic or query changes; `/demo/` views stay
  GET-only sample data with zero DB queries; live POST forms (settings save, re-index,
  job retry, exact-name delete), CSRF, anonymous redirects and 404 cross-owner
  isolation untouched. Other live pages still use the old `base.html` assets.

### Verification (2026-12-28)
- `node --check static/js/shell.js` → clean; `python manage.py check` → 0 issues.
- `python manage.py test` → **`Ran 174 tests … OK`**.
- Headless-Chrome CDP QA: 33/33 checks at 390/1440 and 11/11 drawer/overflow checks at
  360/768/1440 — palette keyboard open/filter/escape, nav-group persistence, pin
  toggling, hero/empty/spot illustrations, pagers, live palette with Recent group,
  zero horizontal overflow, zero uncaught exceptions or console errors.
- Test review 2026-12-28: no regressions in `tests.test_javascript`,
  `tests.test_demo`, `tests.test_workspace_views`.

---

## Feature scope lock (2026-12-28)

The product specification was confirmed as the source of truth for scope and
Change Impact remains in scope (Agent C and dashboard section 6). The earlier
exploratory plan to remove Change Impact was cancelled before any files were
changed; the agent, views, URLs, templates, sample data, styles, scripts, tests
and navigation entry are intact.

Locked scope (also recorded in `README.md` → **Feature scope**):

- **Core pipeline:** project input (folder/archive upload or GitHub URL) →
  ingestion and parsing → Digital Twin (files, symbols, graph, embeddings) →
  four agents (Documentation, Code Understanding, Change Impact Analysis,
  Repository QA) → Organizational Memory → dashboard.
- **Product sections (8):** Project Overview, Project Explorer, Digital Twin,
  Documentation Centre, Architecture Visualization, Change Impact Analysis,
  AI Chatbot, Organizational Memory.
- **Allowed supporting utilities:** authentication, project list/switcher,
  ingestion/job status, Project settings (metadata, re-index, snapshots,
  name-confirmed delete), clearly-labelled `/demo/` preview + UI kit, navigation
  chrome (collapsible groups, pins, command palette, breadcrumbs, pagers) and
  Django admin.
- **Out of scope:** new agents, new dashboard sections, analytics,
  notifications, issue trackers, collaboration, code editing/PR generation,
  CI/CD or deployment tooling.

Verification of the lock: Change Impact routes, agent, templates and tests are
present; `python manage.py test` remains **174 tests OK** (no removal applied).

---

## Demo Add project walkthrough (2026-12-28)

- **New preview route** — `GET /demo/add-project/` (`demo:add-project`,
  `apps/demo/views.py::add_project`) renders with **zero DB queries**, is
  disabled with the rest of `/demo/`, and rejects unsafe methods with 405.
- **New page** — `templates/demo/add_project.html` mirrors the live **Source
  and metadata** form: project name, optional description, the three accepted
  sources (**ZIP archive**, **Folder upload**, **GitHub repository**) with
  source-specific fields and rules, the four-step ingestion pipeline and a
  clearly labelled sample-only result state. Limits are read from
  `INGEST_MAX_UPLOAD_BYTES` and `INGEST_MAX_FILES`; rules cover `.zip` only,
  compressed size, 5,000-file cap, folder re-archiving, public HTTPS GitHub
  URL shape and shared archive safety checks.
- **Interactive, read-only** — `static/js/demo.js::initAddProject` switches
  source panels, validates sample fields (including GitHub URL rules and
  `.zip` extension), fills sample details for all three sources, simulates
  completion and resets. The form has no POST action and the simulation sends
  no network request, uploads or saves nothing.
- **Polished walkthrough UI** — gradient hero with the onboarding illustration
  and four-stage strip, numbered form sections, tone-coded source cards,
  dashed upload dropzones with live file-name states, a sample-result
  celebration card, an icon-led guidance aside and responsive layouts. The
  `.pv-add-*` / `.pv-source-*` styles live in `static/css/preview.css` and are
  self-contained so the live Add project page can reuse them when it moves to
  the workspace shell.
- **Discoverability** — Add project is linked from the demo sidebar (hub and
  sample workspaces), project switcher menu, command palette, hub hero action
  and a hub project-input band listing all three sources. Module counts
  (`9 ready to review`, `SECTION_ORDER`, pagers) and all nine module screens
  are unchanged; Add project is a supporting utility, not a tenth module.
- **Tests** — two new tests in `tests/test_demo.py` cover the zero-query page
  and source content, hub/workspace links, plus extended signed-in, GET-only
  and disabled-preview coverage. `tests/test_javascript.py` passes with the
  new controller.
- **Verification** — `node --check static/js/demo.js` clean;
  `python manage.py check` → 0 issues; full suite **176 tests OK**; CDP QA
  29/29 at 1440px and 390px (source switching, validation, all three sample
  simulations with 0 network requests, reset, palette link, mobile drawer, no
  horizontal overflow, no console errors or exceptions).

### Change Impact demo simplification (2026-12-28)
- Rebuilt `templates/demo/screens/impact.html` into a calmer, answer-first
  layout: one full-width “Try a change” card with three numbered inputs and
  example chips, then an example-report selector and a single report card.
- The report now leads with a plain-language summary, three stats and a
  “Start here” list of direct dependents. Indirect effects, files, tests,
  evidence paths and analysis limits sit in five collapsed disclosures with
  counts and icon-led headers. Technical badges moved inside the limits fold.
- Removed the Previous / Next module pager from Change Impact in every state
  (draft, ready, processing). Other demo modules keep their own pagers.
- Updated `static/js/demo.js` copy for the friendlier CTA and target hints and
  replaced the old `.pv-impact-*` / `.pv-report*` CSS with a self-contained
  `.pv-ci-*` block, including responsive layouts down to 390px.
- Verification: full suite **176 tests OK**; CDP QA at 1440/1280/1024/768/390
  (no overflow, no pager, tab/example switching, validation, zero network
  writes, open disclosures, zero console/runtime errors).

### Production-copy pass on the demo UI (2026-12-28)
- Removed every visible sample / preview / demo awareness label from `/demo/`
  while keeping the app sample-backed, client-side only, GET-only and
  zero-database-query. The base shell, projects hub, Add project, fallback
  screen, all nine module screens and dialogs, the hidden design system page,
  `static/js/demo.js` toasts/statuses and the sample content modules now read as
  production copy: workspace owner `Alex Morgan`, neutral switcher/palette,
  `Revision 1 snapshot: …` notes, `Based on Revision N` chat metadata,
  `Reports` / `Report run`, `Source` drawer, and neutral disabled-action toasts.
- Internal identifiers and hooks (`sample_id`, `data-*`, `curated_note`,
  `scripted`, module names, routes, CSS classes) are unchanged;
  draft and processing states, the analysis notice, and live Change Impact /
  chat / provider code remain untouched.
- Tests: replaced awareness assertions with production-copy assertions and
  absence guards (new `test_demo_pages_hide_preview_and_sample_awareness_copy`),
  updated Revision 1 snapshot note assertions and sanitized design-system page
  coverage.
- Verification: full suite **177 tests OK**; `manage.py check` clean;
  `node --check static/js/demo.js` clean; CDP QA **147/147** across every demo
  page and the design system page (desktop 1440 + 1280/1024/768/390 no-overflow
  sweep; zero network requests on Add project, settings dialogs, Explorer, Twin,
  Architecture, Documentation, Chat, Change Impact, Memory and design-system
  interactions; no console or runtime errors).

### Quick-navigation pager removal (2026-12-28)
- Removed the Previous / Next module navigation cards from every demo module
  screen (Overview, Explorer, Digital twin, Architecture, Documentation, Chat,
  Memory, Settings — Change impact already had none), the demo fallback screen
  and the live Overview / Settings pages. Deleted the now-unused
  `templates/demo/includes/pager.html`; navigation continues via the sidebar,
  project switcher and command palette. Table pagination in Digital twin and
  Architecture is unchanged.
- Tests: every demo module render assertion now also guards against
  `class="pv-pager` and the `Module pages` nav label. Full suite **177 tests
  OK**; seeded pages verified to contain zero pager markup.

---

## Known issues / open items

- **Docker Compose is not executed here** (no Docker daemon in this
  environment); it is provided as reviewed configuration only.
- **Browser automation is not part of the suite** — pages are covered by the
  Django test client; a manual smoke pass was done against `runserver`.
- **Sentence-transformers needs ~1 GB RAM**; on a memory-constrained machine the
  first encode can fail with a native allocation error. The service degrades to
  the labelled hashing embedder when Python-level failures occur; a hard native
  abort (process-level OOM) is the operator's cue to add memory or switch
  `EMBEDDING_PROVIDER=hashing`.
- **Tree-sitter coverage is JS/TS only**; other languages are indexed with an
  explicit parser-limitation note on the snapshot.
- Nothing is committed to git yet (workspace is not a git repository).

---

## Next steps (if work continues)

1. Migrate the remaining live pages to `base_workspace.html` + `workspace.css/js`
   (project list/new, Explorer, Digital Twin, Architecture, Documentation, Change
   impact, Ask repository, Memory), then retire the old `base.html` assets.
2. Optional: Playwright smoke suite for the 9 sections at 360/768/1440 widths.
3. Optional: pytest + `pytest-django` wrapper (the Django runner is already the
   documented path).
4. Optional: seed command variants (empty project, failed job) for demos of
   empty/error states.
5. `git init` + first commit when the workspace should become a repository.
