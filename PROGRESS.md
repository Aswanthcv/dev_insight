# DevInsight — Progress Log

Status legend: **done** (implemented + tested) · **partial** · **not started**

Last updated: 2026-12-29

---

## Milestone status (mapped to `IMPLEMENTATION_PLAN.md`)

| Milestone | Status | Evidence |
|---|---|---|
| **M1** Django foundation, auth, models, navigation | **done** | `config/` settings (env-driven), 7 apps, all migrations applied, register/login/logout, shared workspace shell `templates/base_workspace.html` + `base_auth.html` and design system (`static/css/*`) |
| **M2** Ingestion pipeline (ZIP / folder / GitHub) | **done** | 8-stage pipeline `apps/ingestion/services/pipeline.py`, staging validation, AST + Tree-sitter parsers, manifests, git history, job stages/retry, atomic activation |
| **M3** Digital Twin, Explorer, Overview, Architecture | **done** | persisted graph entities, NetworkX analysis layer, Explorer tree/viewer, Overview metrics, Digital Twin tables, layered SVG architecture view |
| **M4** Chunking, embeddings, retrieval, citations | **done** | symbol-aware chunks, Sentence Transformers + hashing fallback, ChromaDB + local NumPy fallback, hybrid retrieval, citation validator |
| **M5** Agents, orchestration, documentation, chat, impact | **done** | 4 agents, `run_agent` dispatcher, `AgentRun` audit rows, provider adapter (disabled/openai-compatible), persisted docs, chat sessions, impact reports |
| **M6** Memory, re-index, deletion, hardening | **done** | memory CRUD/search/tag/archive, re-index reuse, deletion removes rows + storage + vectors with `CleanupRecord`, ownership/CSRF/rate limits |
| **M7** Verification, accessibility, docs, deployment | **done** | 208 tests, README, `.env.example`, `.gitignore`, pinned `requirements.txt`, Dockerfile + Compose, demo command, this log |
| **M8** UI-first redesign + live adoption (phase 5) | **done** | Sample-data preview of all 9 sections in `/demo/`, shared `static/css/workspace.css` + `static/js/workspace.js`, live parity for all eight workspace sections with real data, forms, dialogs, drawers and job polling; 208 tests pass |
| **M9** Release hardening + live acceptance (phase 6) | **done** | README/IMPLEMENTATION_PLAN reconciled, real ZIP project driven end-to-end through all sections (HTTP 62/62, headless Chrome 123/123 at 1440/768/360), export synced, final gate 208 tests pass |
| **M10** Ingestion-source + lifecycle acceptance (phase 7) | **done** | Live folder upload, unsafe-path rejection, public GitHub clone, re-index to rev2, settings update, exact-name delete cleanup; acceptance **34/34**, post-reindex pages/APIs **40/40**, 208 tests pass |
| **M11** Requirements audit and gap fixes (phase 8) | **done** | Spec-route aliases, retryable cleanup UI/command, embedding provider/model mismatch guard, API-reference availability, Documentation Centre explain integration, external-LLM privacy banners, config budgets; **219 tests pass** |
| **M12** Real LLM (OpenRouter/OpenAI-compatible) integration (phase 9) | **done** | Explicit endpoint/key/model config, strict chat errors (no silent extractive fallback), LLM-assisted all four agents with validated citations, offline test-suite isolation, mocked LLM integration tests, live OpenRouter QA verified; **227 tests pass** |
| **M13** Final working web hardening (phase 10) | **done** | Live real-LLM web flow + browser **126/126** at 1440/768/360; WhiteNoise static serving, strict secret guard, `.dockerignore` (keeps `.env` out of images), Compose env forwarding/strict empty LLM defaults/healthcheck; production gunicorn + `DEBUG=False` smoke with real OpenRouter chat; **229 tests pass** |
| **M14** Richer project documentation (phase 11) | **done** | Project docs add description/purpose/key features/beneficiaries/use cases/how it works/getting started narrative from README+description evidence (2600+ token budget), deterministic facts/tables always appended, deterministic Project summary + README excerpt, grounded-text rules; live OpenRouter generation verified; **230 tests pass** |
| **M15** Public About DevInsight page (phase 12) | **done** | Public `/about/` route rendered through anonymous-safe workspace shell with sign-in/create-account navigation, workflow/modules/privacy/grounding sections, demo link gated by `DEMO_UI_ENABLED`, sidebar and auth-page links, responsive `about.css`; **234 tests pass** |

---

## Verification results (actual, 2026-12-29)

| Command | Result |
|---|---|
| `python manage.py check` | `System check identified no issues (0 silenced).` |
| `python manage.py makemigrations --check --dry-run` | `No changes detected` |
| `python manage.py migrate --check` | Exited 0; no pending migrations |
| `python manage.py test` | **`Ran 234 tests … OK`** (final gate after phase 12) |
| `node --check static/js/*.js` | Clean for all 13 modules |
| Template compilation | 53/53 compile in DevInsight and standalone export |
| Live acceptance (2026-12-29) | ZIP-ingested fixture project `ready` rev1: 12 files / 36 symbols / 64 edges / 41 chunks; docs generated, impact report ready, chat session with 5 citations + 5 sources persisted, memory entry created/archived/restored/filtered |
| Browser: headless Chrome/CDP | final live-workspace sweep **127/127**, Memory parity **65/65**, real-project acceptance **123/123** across 1440/768/360; 0 overflow/console/network errors |
| Final real-LLM web acceptance (2026-12-29) | Temp fresh DB: ZIP upload → ingestion → real OpenRouter docs/explain/impact/chat + memory + settings flow; browser **126/126** across 1440/768/360 (12 pages, 0 overflow/console/network errors); all four agents LLM-assisted (`deterministic=false`) |
| Production web smoke (gunicorn, `DEBUG=False`) | `collectstatic` 152 files; login/overview/static CSS+JS via WhiteNoise 200; security headers + CSRF 403 (missing token); `/demo/` 404; real OpenRouter chat OK with citation `billing/invoice.py:23-39` |
| Richer documentation live check (2026-12-29) | Real OpenRouter generation on `billing-service` rev2 (rolled back): 7 narrative sections + deterministic tables, 28 valid citations, `deterministic=false`, unsupported sections honestly marked "Not stated in the repository evidence." |
| About page (2026-12-29) | Anonymous GET `/about/` 200 with **0 DB queries**; headless Chrome render at 1440 and 390; authenticated/sidebar and login/register links; `/demo/` untouched and green |
| Live ingestion/lifecycle (Phase 7) | Folder upload, unsafe-folder rejection, public GitHub clone, re-index to rev2, settings update, delete cleanup → **34/34**; post-reindex pages/APIs → **40/40** |
| Export sync | `/home/aswanth/Downloads/OSMIUM/devinsight_ui` templates/static mirror live including About page and styles (except export-only `templates/demo/projects.html`); export `manage.py check` clean |

Historical results (2026-12-18): `manage.py load_demo` ingested `billing-service`
(status `ready`), and a live public GitHub ingest
(`https://github.com/pallets/itsdangerous`) completed all 8 stages → 46 files,
159 symbols, 208 chunks, 234 nodes / 339 edges, 100 commits; delete removed all
rows, storage and vectors.

### Test suite breakdown

| Module | Tests | Status |
|---|---|---|
| `tests/test_ingestion.py` | 26 | pass |
| `tests/test_agents.py` | 33 | pass |
| `tests/test_demo.py` | 40 | pass |
| `tests/test_workspace_views.py` | 48 | pass |
| `tests/test_pages.py` | 17 | pass |
| `tests/test_security.py` | 18 | pass |
| `tests/test_projects.py` | 25 | pass |
| `tests/test_memory.py` | 10 | pass |
| `tests/test_access.py` | 8 | pass |
| `tests/test_git.py` | 7 | pass |
| `tests/test_javascript.py` | 2 | pass |
| **Total** | **234** | **pass** |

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

### Phase 1 — live workspace shell migration + functional pass (2026-12-28)
- Migrated every live page to `base_workspace.html`: project list/new,
  Overview, Explorer, Digital twin, Architecture, Documentation, Change impact,
  Ask repository, Memory list/form/detail, auth, error pages and includes.
  Added shared `static/js/live.js` helper (`DI.csrfToken`, `DI.projectId`,
  `DI.api`, `DI.qs`, `DI.qsa`, `DI.toast`, `DI.confirmSubmit`, `DI.poll`),
  shell `aria-current` markers, section breadcrumbs and live styling in
  `workspace.css` / `playful.css`. Retired `templates/base.html` and
  `static/{css/tokens,base,components,pages}.css`,
  `static/js/{app,job,settings}.js`.
- Fixed citation payloads: documentation/report citations are embedded as
  JSON in `data-citations` instead of Python reprs, so interactive citations
  parse in the browser. Added `test_documentation_and_report_citation_attributes_are_json`.
- Fixed the Add project folder flow end to end: `directory_files` now accepts
  all files from a browser folder picker (`MultipleFileField`), the client
  mirrors `webkitRelativePath` into `directory_paths` (hidden JSON) so the
  server preserves nested paths and rejects traversal, duplicates and unsafe
  paths, and failed validation clears staged bytes. Tests cover folder
  ingestion, unsafe-relative-path rejection and staging cleanup.
- Browser QA passed for project creation via folder upload, job polling to
  `Ready`, Explorer tree, Settings delete dialog and toast, plus auth/error
  layout at 1440/390. Export `/home/aswanth/Downloads/OSMIUM/devinsight_ui`
  synced (templates/static, preserving its demo-hub callout customization).
- Verification: full suite **183 tests OK**; `manage.py check` clean;
  `node --check` clean on all live JS; export `manage.py check` clean and
  49/49 templates compile.

### Live parity pass: Digital Twin, Architecture, Explorer (2026-12-28)
- **Digital Twin**: added a snapshot summary strip (revision, entity counts,
  parser coverage, created timestamp, parser version), live row counts on each
  tab, and a native drawer inspector for every table row. Rows expose
  `data-twin-inspect` / `data-twin-row` buttons (keyboard reachable); the
  inspector renders badges, facts, evidence/signature sections and an Explorer
  deep link from the JSON payload embedded via `json_script` in
  `apps/digital_twin/presentation.py`, `views.py`, `templates/digital_twin/twin.html`
  and `static/js/twin.js`.
- **Architecture**: added a legend with node/link counts, edge-type filter
  checkboxes with counts + Apply/Clear (at least one type required, with toast
  validation), zoom in/out/fit/reset toolbar, updated SVG `<title>`/`<desc>`
  per render, balanced multi-column layout, accessible node detail panel,
  mobile node cards with empty state, and SVG pixel-zoom inside a scrollable
  frame with drag panning and Ctrl+scroll zoom (refit on resize until the user
  zooms). `api_graph` now returns all snapshot nodes (including isolated
  package nodes) plus filtered edges, keeping query results with neighbours, so
  legend counts match the rendered graph. Markup/JS in
  `templates/digital_twin/architecture.html` and `static/js/architecture.js`.
- **Explorer**: added a mobile Files / Code / Detail pane switcher, copy-path
  button (Clipboard API with textarea fallback + toast), and symbol links that
  jump/highlight their line range, scroll it into view, update Position and the
  URL hash without a reload; server-rendered `id="L10"` / `class Invoice` and
  all existing explain/citation hooks are preserved (`templates/digital_twin/explorer.html`,
  `static/js/explorer.js`).
- Added shared live CSS for Twin summary/drawer/table helpers, Architecture
  legend/toolbar/zoom/mobile cards/edge tones, Explorer switcher/copy/flash and
  reduced-motion rules in `static/css/workspace.css`; Twin tabs now shrink or
  scroll inside their container on small screens.
- Tests: added `LiveDigitalTwinParityTests` covering Twin summary/tab
  counts/inspector payload, edge evidence sections, Architecture legend,
  filters, SVG text, graph API node/filter/search shape, and Explorer pane /
  copy / symbol hooks. Full suite **186 tests OK**; `manage.py check` clean;
  `node --check` clean on every `static/js/*.js`; browser QA **41/41** at
  1440/768/390 (inspector open/close/Escape, zoom/fit/reset, search, module
  filter, mobile cards + empty state, edge filter query, copy-path clipboard +
  toast, symbol jump, pane switching, no overflow/console/network errors).
  Full live-page responsive sweep clean (expected closed off-canvas sidebar and
  test-only settings path). Export `/home/aswanth/Downloads/OSMIUM/devinsight_ui`
  synced (templates/static, preserving its `demo/projects.html` hub
  customization); `manage.py check` clean and 49/49 templates compile in both.

### GitHub project-input failure clarity (2026-12-28)
- Corrected the Add project GitHub hint: it now states that only public
  `https://github.com/owner/repo` repositories are cloned and that private
  repositories should be downloaded as ZIP and uploaded instead. The previous
  hint incorrectly implied credentials were read from environment variables.
- Improved `clone_github()` failure handling: GitHub authentication/not-found
  errors now surface an actionable message ("repository not found or private;
  only public GitHub repositories can be cloned; make it public or upload a
  ZIP/folder instead") instead of the raw Git stderr. Other clone errors remain
  sanitised, with URLs replaced by `[url]`.
- Tests cover the public-only hint, private/missing repository error mapping,
  URL sanitisation, and destination cleanup. No private-repository credentials
  or new sources were added; project scope is unchanged.
- Verification: full suite **189 tests OK**; `manage.py check` clean; export
  templates synced and its `manage.py check` clean.

### Documentation Centre live parity (2026-12-28)
- Replaced the single-document generate panel with the full live library:
  grouped **Project / Files / Symbols / API / Other** documents, live
  `Showing X of Y documents` count, search across titles, scopes, status,
  Markdown and citations, no-match empty state with focused **Clear search**,
  and server-rendered `?doc=<id>` fallback selection with URL updates on click.
  Panels show scope, status, deterministic/revision badges, target, updated
  time, citation count, real **Download .md** link, Explorer target deep link
  and **Regenerate** action.
- Added `render_document()` in `apps/intelligence/rendering.py` using
  Python-Markdown's `toc` extension with document-prefixed heading ids, keeping
  `render_markdown()` intact. Added `apps/intelligence/documentation_presentation.py`
  for grouped view models, sanitised body/TOC, citation metadata, search text,
  status/updated labels and Explorer links. Updated `apps/intelligence/views.py`
  to merge existing document targets with snapshot file/symbol options.
- Native `<dialog>` generation form posts real `action=generate|regenerate`,
  `scope` and `target` fields through the existing CSRF-protected view and
  validation/storage path. Dialog pre-fills scope/target on Regenerate and
  disables inactive target selects. Preserved no-snapshot onboarding, empty
  library and failed-document error states plus the initial
  `id="doc-body" data-citations="..."` hook. Citation renderer now decorates
  every document panel/map and wraps long citation labels without overflow.
- Tests: added `LiveDocumentationParityTests` covering library hooks/search
  data/grouping/counts, prefixed heading anchors + TOC, target/citation links,
  `?doc=` selection, failed document state, real generate/regenerate POSTs and
  validation, empty/no-snapshot states. Full suite **193 tests OK**;
  `manage.py check` clean; `node --check` clean on every `static/js/*.js`;
  browser QA **20/20** at 1440/768/360 (search/no-match/clear, panel switching,
  URL fallback, generate + regenerate POSTs, download endpoint, citation maps,
  TOC anchors, Escape close, no console/network/overflow issues). Export
  `/home/aswanth/Downloads/OSMIUM/devinsight_ui` synced (templates/static,
  preserving `demo/projects.html`); `manage.py check` clean and 49/49 templates
  compile in both projects.

### Change Impact live parity (2026-12-29)
- Added `apps/intelligence/impact_presentation.py` to turn persisted
  `ImpactReport.findings` JSON and snapshot metadata into the demo-parity
  view model: target location/Explorer link, qualitative risk + reason,
  direct and transitive cards with verification/risk badges, evidence path
  steps, grouped affected files, suggested tests, uncertainty and explicit
  analysis limits (`max_depth`, `truncated`, `cycles_detected`,
  `edges_traversed`). Symbol qualified names stored as synthetic `file_path`
  values in findings are resolved to real snapshot files/lines so Explorer
  links and suggested-test rows point at actual source files.
- Rebuilt `templates/intelligence/impact.html` with the live compose card
  (`data-impact-root`, form, file/symbol segmented toggle, target/change/depth
  fields, status live region, snapshot-populated datalists) and inline saved
  report tabs/panels. Example buttons and report tabs come only from existing
  reports on the active snapshot (no demo fixture IDs); `?report=<id>` selects
  the active panel server-side. Empty-snapshot and no-snapshot onboarding
  states are preserved.
- Added the shared report card partial
  `templates/intelligence/includes/impact_report_card.html` used by both the
  inline impact panels and the standalone report page. The standalone
  `templates/intelligence/impact_report.html` keeps the exact
  `id="report-citations" data-citations="..."` hook, `#citation-map`, and
  validated reference links.
- Rewrote `static/js/impact.js` to handle kind toggling with matching
  datalist/placeholder/hint, sample prefill, tab switching + URL updates,
  client validation with live status, and real CSRF form submission to the
  existing `change_impact` agent/POST workflow (redirecting to the new
  report). Clicking a saved report tab pre-fills the compose form.
- Appended adaptable demo-parity `pv-ci-*` styles and responsive/reduced-motion
  rules to `static/css/workspace.css`.
- Tests: added `LiveImpactParityTests` covering compose hooks, real snapshot
  datalists, saved-report tabs/panels + `?report=` selection, resolved
  file/line links, truthful risk/evidence/limits details, real POST report
  creation + validation failures, empty/no-snapshot states, and cross-owner
  404 isolation. Full suite **197 tests OK**; `manage.py check` clean;
  `node --check` clean on every `static/js/*.js`; browser QA **29/29** at
  1440/768/360 (tab switch/URL, sample prefill, kind toggle, client
  validation, real report POST, citation hook/map, no overflow/clipping or
  console errors). Export `/home/aswanth/Downloads/OSMIUM/devinsight_ui`
  synced (templates/static, preserving `demo/projects.html`); `manage.py check`
  clean and 50/50 templates compile in both projects.

### AI Chatbot / Ask repository live parity (2026-12-29)
- Added `apps/intelligence/chat_presentation.py` to build the live chat view
  model from persisted `ChatSession`/`ChatMessage` rows: session summaries and
  transcripts, status labels/notes (answered, insufficient evidence, error),
  safe Markdown answers with inline `[chunk:id]` markers turned into
  clickable citation buttons, enriched citations, and snapshot-derived example
  questions. No demo fixture identifiers or scripted answers are used.
- Added `SourceRegistry` for snapshot-scoped source previews: citation file
  excerpts are read only from the active snapshot storage with path-traversal,
  missing-file and binary guards; memory citations resolve to real project
  memory entries with detail links. Unsafe or foreign paths produce no
  excerpt or Explorer link.
- Updated the live chat view to prefetch ordered session messages, render the
  demo-parity view model server-side, support `?session=<id>` selection, and
  return exact `user_message`/`message` payloads plus session summary and new
  source-registry entries from the real AJAX `repository_qa` flow. Legacy
  response fields (`meta` dict, `citations`, `content`, `status`, `html`) are
  preserved; validation, CSRF and cross-owner 404 isolation are unchanged.
- Rebuilt `templates/intelligence/chat.html` and added
  `templates/intelligence/includes/chat_message.html` and
  `source-drawer.html`: conversation history sidebar (progressive-enhancement
  links, history toggle), session-scoped transcripts, live empty state with
  real example questions, composer, `chat-data` JSON payload, and accessible
  source drawer with code-line excerpts and Explorer/memory links. No-snapshot
  onboarding and all existing live chat hooks/IDs are preserved.
- Rewrote `static/js/chat.js` for session switching with URL updates, new
  conversations, responsive history toggle (closed initially at <=980px and
  after selection at <=720px), composer auto-resize, Enter/Shift+Enter,
  optimistic user + typing states, real CSRF AJAX submission, citation/source
  drawer handling (file excerpts and memory entries), and error states.
  Appended adaptive demo-parity `pv-chat-*`/`pv-msg*`/`pv-cite`/
  `pv-source-*`/drawer styles and responsive/reduced-motion rules to
  `static/css/workspace.css`.
- Tests: added `LiveChatParityTests` covering parity hooks/payload/session
  transcripts/examples, inline and source-chip citations, snapshot-scoped
  excerpts, memory citations, unsafe/escaped content, `?session=` selection,
  empty/no-snapshot states, real AJAX POST persistence/citations/follow-up,
  validation, and cross-owner isolation. Full suite **201 tests OK**;
  `manage.py check` clean; `node --check` clean on every `static/js/*.js`;
  browser QA **39/39** at 1440/768/360 (overflow, history toggle, session
  switching, new conversation, example prefill, real AJAX send/citations,
  reload persistence, source drawer file excerpt + Explorer link, insufficient
  evidence callout, draft onboarding, no console/network errors). Export
  `/home/aswanth/Downloads/OSMIUM/devinsight_ui` synced (templates/static,
  preserving `demo/projects.html`); 52/52 templates compile in both projects.

### Organizational Memory live parity (2026-12-29)
- Added `apps/memory/presentation.py` to convert real `MemoryEntry` rows
  into the demo-parity view model and JSON payload: entries with tags, author,
  status/toggle labels, decision summary, retrieval note and detail/edit/archive
  URLs, plus whole-project counts, tag counts, search text, revision label and
  draft/ready state. No demo fixture IDs or content are used.
- Updated `apps/memory/views.py` to return `?format=json` and CSRF-protected
  AJAX JSON responses for create/edit/archive/restore (validation errors as 400
  with field errors, ownership still 404), while preserving the existing
  progressive-enhancement full-page forms/routes and server-rendered list.
- Rebuilt `templates/memory/list.html` with the demo-parity layout: draft
  onboarding (no snapshot and no entries), no-snapshot-with-entries notice,
  snapshot metadata, search/status/tag filter toolbar with live counts, memory
  cards (tags/author/status/edit/archive), empty-filter and empty-total states,
  agent-notes aside, detail drawer, create/edit form dialog and embedded
  `memory-data` JSON.
- Added `static/js/memory.js`: live client filtering over the JSON endpoint with
  URL updates, status/tag/clear controls, card rendering, detail drawer, create
  and edit form validation/loading/error states, real CSRF AJAX
  archive/restore, toasts and progressive-enhancement fallbacks.
- Appended demo-parity `pv-memory-*` and drawer/form styles plus responsive and
  reduced-motion rules to `static/css/workspace.css`. Fixed shared
  `.pv-head-actions` flex wrapping so page-header actions never overflow at
  360px (found by the final responsive sweep).
- Tests: added `LiveMemoryParityTests` covering real entries/counts/tags and
  `memory-data`, search/status/tag filters and invalid-filter fallback,
  `?format=json`, CSRF-protected AJAX create/edit/archive/restore, validation
  messages, draft onboarding, snapshot-ready empty state,
  no-snapshot-with-entries state, escaping and cross-owner 404 isolation.
  Full suite **208 tests OK**; `manage.py check` clean;
  `makemigrations --check --dry-run` clean; `node --check` clean on every
  `static/js/*.js`; browser QA **65/65** at 1440/768/360 (filters, counts,
  detail drawer, edit handoff, client validation, real create/edit, archive and
  restore, persistence, draft states, no overflow/console/network errors).
  Export `/home/aswanth/Downloads/OSMIUM/devinsight_ui` synced (templates/static,
  preserving `demo/projects.html`).

### Phase 5 — final verification (2026-12-29)
- Full suite: **`Ran 208 tests … OK`**, including untouched `/demo/` and
  JavaScript call-resolution contracts, all live parity suites, CSRF,
  ownership isolation, auth and ingestion tests. `manage.py check` clean;
  `makemigrations --check --dry-run` reports `No changes detected`.
- Static checks: `node --check` clean on every `static/js/*.js`; 52/52 templates
  compile in both DevInsight and the standalone export.
- Headless-Chrome final sweep: **127/127** checks at 1440/768/360 across the
  live Projects list, Add project, Overview, Explorer, Digital twin,
  Architecture, Documentation Centre, Change Impact, AI Chatbot, Organizational
  Memory, Project settings, draft Overview and draft Memory — correct headings
  and roots, no error states, no horizontal overflow, no runtime/console/network
  errors, plus desktop interaction smoke for the Explorer tree, Twin inspector,
  Architecture graph, Documentation search, Change Impact compose form, chat
  composer and Memory cards.
- Export `/home/aswanth/Downloads/OSMIUM/devinsight_ui` synced for `templates/`
  and `static/`; the only remaining template difference is the export-specific
  `templates/demo/projects.html`; export `manage.py check` clean, 52/52
  templates compile and JS syntax is clean.
- Scope and constraints preserved: feature scope unchanged (no new agents or
  sections), `/demo/` files and tests untouched/green, public-only GitHub clone
  plus ZIP/folder upload, CSRF/ownership isolation, and existing live test
  hooks/contracts intact.

### Phase 6 — release hardening & live acceptance (2026-12-29)
- Reconciled documentation: `README.md` now lists current workspace routes,
  shared shell, 208-test breakdown, `/demo/` preview, standalone export notes
  and refreshed verification/limitations; `IMPLEMENTATION_PLAN.md` marks all
  live sections migrated, retires the stale "un-migrated pages" note and adds
  the final verification/acceptance record.
- Live acceptance used a temporary QA database (`/tmp/opencode/phase6.sqlite3`)
  and server on `127.0.0.1:8766`, isolated from project data:
  - uploaded `fixtures/demo_project` as a ZIP through the real `/new/` form as
    a fresh user; pipeline completed `ready` rev1 with 12 files, 36 symbols,
    64 edges and 41 chunks;
  - generated project documentation via POST (persisted `GeneratedDocument`,
    `#doc-body` with citations, Markdown download);
  - ran Change Impact for `billing.tax.apply_tax` via POST (`ImpactReport`
    ready; report page exposes `#report-citations` and Explorer links);
  - asked “How is an invoice total calculated?” via CSRF AJAX chat POST (5
    citations, 5 sources, session persisted and re-rendered on reload);
  - created, searched/JSON-filtered, archived and restored a real memory entry;
  - HTTP acceptance sweep: **62/62** checks across all pages, APIs and
    artifacts.
  - Headless-Chrome CDP sweep on that real project across Projects, Add
    project, Overview, Explorer, Digital Twin, Architecture, Documentation,
    Change Impact compose + saved report, Chat session, Memory + drawer and
    Settings at 1440/768/360: **123/123**, no horizontal overflow, console
    errors or failed requests.
- Export `/home/aswanth/Downloads/OSMIUM/devinsight_ui` re-verified/synced;
  only export-specific `templates/demo/projects.html` differs; export
  `manage.py check` clean and 52/52 templates compile.
- Final verification gate re-run: `manage.py check` clean,
  `makemigrations --check --dry-run` → `No changes detected`,
  `migrate --check` clean, all 13 `static/js/*.js` pass `node --check`,
  52/52 templates compile in both projects, and full suite reports
  **`Ran 208 tests … OK`**.
- Reviewed and committed the accumulated Phase 2–6 working-tree changes as a
  single release commit (after validating no unrelated/out-of-scope files).

### Phase 7 — ingestion-source & lifecycle acceptance (2026-12-29)
- Isolated temporary QA database (`/tmp/opencode/phase7.sqlite3`) and server
  on `127.0.0.1:8767`; fresh `phase7` user; no product code changes required.
- **Folder upload:** submitted all 12 `fixtures/demo_project` files as
  multipart folder upload with JSON relative paths; project reached `ready`
  rev1 with 12 files, 36 symbols, 64 edges, 41 chunks and preserved paths such
  as `billing/invoice.py`. A second live upload with `directory_paths` set to
  `["../escape.py"]` was rejected with a form error and created no project.
- **Public GitHub ingestion:** live `POST /new/` with
  `https://github.com/pallets/itsdangerous` cloned over HTTPS and completed all
  8 stages to `ready` rev1; snapshot contained real files, symbols, graph
  edges, chunks and commit history, with `source_url` recorded correctly.
- **Re-index lifecycle:** `POST /<id>/reindex/` produced rev2, preserved rev1,
  kept active snapshot at rev2 with identical counts (12 files / 36 symbols /
  64 edges), and rendered the two-revision timeline in settings. Generated a
  documentation artifact on rev2 and swept all live pages + tree/graph APIs
  against rev2 → **40/40** checks.
- **Settings:** `POST /<id>/settings/` renamed the folder project to
  `folder-service-v2` and persisted the new description with success toast.
- **Deletion cleanup:** wrong confirmation name was rejected with the project
  still present; exact-name delete of the GitHub project removed project,
  snapshot, source rows and storage tree, left no unresolved `CleanupRecord`,
  and removed it from the project list.
- Phase 7 live acceptance result: **34/34** checks passed.
- Post-phase verification gate re-run after docs-only edits: `manage.py check`
  clean, `makemigrations --check --dry-run` → `No changes detected`,
  `migrate --check` clean, full suite **`Ran 208 tests … OK`**.
- Documentation-only follow-up committed separately.

### Phase 8 — requirements audit and gap fixes (2026-12-29)
- Re-read the five specification documents and walked the full codebase
  (settings, URLs, providers, orchestration, embeddings/vector store,
  retrieval/citations, agents, ingestion/parsers, services, models, views,
  templates/CSS/JS and tests).
- **Fixes applied:**
  - `RetrievalService._semantic` now guards against embedding provider/model/dimension
    changes (not just dimension), returning the existing re-index note; retrieval
    selection honours `RETRIEVAL_MAX_CONTEXT_CHARS`, agent evidence honours
    `LLM_EVIDENCE_CHAR_BUDGET`, QA history honours `CHAT_HISTORY_LIMIT`, and graph
    caps honour `GRAPH_MAX_NODES`.
  - Cleanup records are now genuinely retryable: `owner` FK + backfill migration,
    `retry_cleanup_record()` for storage/vector/database, **Retry cleanup**
    buttons in Project settings and Projects list (CSRF POSTs), and a
    `manage.py retry_cleanup [--id <uuid>]` command for orphaned records.
  - Added spec route aliases `/projects/`, `/projects/new/` and
    `/projects/<id>/settings/` while keeping `/` and `/new/` canonical.
  - Enabled `api` documentation scope whenever the snapshot has parsed route
    nodes; API docs persist with scope `api`; `GeneratedDocument.Scope` updated
    and migration added.
  - Integrated Code Understanding into Documentation Centre: file/symbol docs
    expose **Explain** calling `api-explain` with grounded explanation and
    citation links rendered safely in `documentation.js`.
  - Added external-LLM privacy note in `OpenAICompatibleProvider.info()` and
    provider banner on Add project and Explorer (already on Documentation,
    Change Impact, Chatbot); disabled mode states content stays local.
  - Updated README/IMPLEMENTATION_PLAN deviations (route aliases, playful styling)
    and test counts.
- **Final gate:** `manage.py check` clean; `makemigrations --check --dry-run` →
  `No changes detected`; `migrate --check` clean; `node --check` clean on all 13
  JS modules; `manage.py test` → **`Ran 219 tests … OK`**. `/demo/` untouched;
  export synced (only export-only `templates/demo/projects.html` differs).

### Phase 9 — real LLM integration (OpenRouter/OpenAI-compatible, 2026-12-29)
- `.env` configured by the operator with `LLM_PROVIDER=openai-compatible`,
  `LLM_BASE_URL=https://openrouter.ai/api/v1`, `LLM_MODEL=openai/gpt-4o-mini`
  (key stays only in git-ignored `.env`). Key + credit + model checks passed.
- **Provider/config hardening:** `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`
  are all required and have empty defaults; `OpenAICompatibleProvider.info()`
  lists missing settings; a selected incomplete provider no longer degrades to
  `DisabledProvider`. `AgentContext.deterministic` is true only when
  `LLM_PROVIDER=disabled`, so chat reports `Provider not configured` instead of
  silently returning extractive answers. Provider errors preserve
  `provider`/`deterministic=False` in `AgentResult` and `AgentRun`.
- **Truthful agent labels:** Documentation, Code Understanding and Change Impact
  only mark output LLM-assisted when the draft/narrative actually succeeded;
  failures keep deterministic output with a stated limitation (impact narrative
  stays optional).
- **Test isolation:** `TESTING` forces `LLM_PROVIDER=disabled` and clears
  base/key/model, so a developer `.env` with a real key never triggers network
  calls or costs during `manage.py test`.
- **Mocked LLM-path tests (+8):** chat request model/evidence prompt and
  citation validation (fabricated citation rejected), chat provider error with
  no extractive fallback, incomplete config error, cross-project prompt
  isolation, Documentation/Code Understanding/Change Impact LLM paths, and
  impact LLM failure fallback.
- **Live verification:** real OpenRouter call through the chat view on the
  `billing-service` snapshot rev2 (rolled-back transaction) returned an
  OpenAI-written answer citing `billing/invoice.py:23-39` and `34-35`
  (`source=llm`, `provider=openai-compatible`, `deterministic=false`).

### Phase 10 — final working web hardening (2026-12-29)
- **Live real-LLM web flow:** on a fresh temp DB (`/tmp/opencode/final_web*`,
  separate SQLite + data root, real `.env` OpenRouter key), logged in, uploaded
  the demo ZIP through `/new/`, waited for ingestion, generated documentation
  (LLM), called explain (LLM), created an impact report (LLM narrative), asked
  chat (LLM, citations), created a memory entry and saved settings. All four
  agents returned `provider=openai-compatible`, `deterministic=false`.
- **Browser acceptance:** headless Chrome/CDP at 1440/768/360 against that
  live server — **126/126**: all 12 pages render with markers, no horizontal
  overflow, no console/page errors, no failed requests; real UI chat submit
  replaced the typing placeholder with a grounded LLM answer + source chips;
  explorer tree, twin inspector, architecture SVG, doc citations, impact
  citations and memory drawer all interactive. (The first run's 3 failures were
  the test harness counting the typing placeholder; wait condition fixed.)
- **Production fixes:**
  - Added `whitenoise==6.12.0` + `WhiteNoiseMiddleware`; static files collected
    by Dockerfile are served by gunicorn without nginx. `STATIC_ROOT` is
    env-overridable via `DJANGO_STATIC_ROOT`.
  - Added `.dockerignore` excluding `.env`, `.env.*` (except `.env.example`),
    `venv/`, `data/`, `staticfiles/`, git and caches so the real API key is
    never baked into an image.
  - Hardened the production secret guard: when `DEBUG=False`, reject
    placeholders (`dev-insecure`, `change-me`, `changeme`, `replace-me`) and
    secrets under 32 characters, not just the `dev-insecure` prefix.
  - Docker Compose: forward TLS cookie/HSTS envs, `DEVINSIGHT_DEMO_UI`, LLM
    budgets/model/temperature, embedding model/dim; changed `LLM_BASE_URL`
    and `LLM_MODEL` defaults to empty (no hidden OpenAI defaults); gave the
    worker consistent `DJANGO_DEBUG`/`DJANGO_SECRET_KEY` env; added web
    healthcheck against `/accounts/login/`.
  - Added `staticfiles/` to `.gitignore`.
- **Production smoke:** `collectstatic` (152 files) + gunicorn 2 workers,
  `DJANGO_DEBUG=False`, temp static root, fresh random secret: login 200,
  static CSS/JS 200 (`text/css` / JS), security headers present, `/demo/` 404,
  missing-CSRF chat POST 403, and a real OpenRouter chat request returned
  `source=llm`/`deterministic=false` with `billing/invoice.py:23-39` citation.
- **Tests (+2 → 229):** `ProductionSettingsTests` verify placeholder secret
  rejection and acceptance of a random secret with WhiteNoise middleware in a
  clean subprocess.
- **Final gate:** check clean, no missing migrations, `node --check` clean
  (13 modules), **229 tests OK**.

### Phase 11 — richer project documentation (2026-12-29)
- **Project doc outline:** with a configured LLM, `_llm_draft` now asks for
  exact Markdown sections: Short description, Purpose and problem solved, Key
  features, Who benefits, Typical use cases, How it works, Getting started and
  usage. Prompt requires evidence citations, labels inferences, and says "Not
  stated in the repository evidence." for unsupported sections; project scope
  uses `max_tokens >= 2600` (instead of the global 1200 cap).
- **Evidence:** project-scope retrieval query includes name/description plus
  documentation terms with `k=10`; README/docs chunks are prepended so they
  survive the evidence character budget (matched by source document kind, not
  chunk kind). The project description is also passed as verified metadata.
- **Facts preserved:** `_project_facts_block` builds the deterministic
  Repository at a glance/language/module/components/API/dependencies/limitations/
  source-reference tables. LLM narrative is composed with these verified tables
  appended, so model prose never drops structural facts or source references;
  chunk citations remain validated against retrieved evidence and fabricated
  ids are rejected.
- **Deterministic fallback:** `_project_doc` now starts with a Project summary
  containing the project description and a README/documentation excerpt (or an
  explicit note when no docs exist), followed by the same facts tables.
- **Live verification:** real OpenRouter generation on `billing-service` rev2
  returned all seven narrative headings plus deterministic tables, 6,606 chars,
  28 valid citations, `deterministic=false`; sections without evidence
  (use cases, getting started) honestly said "Not stated in the repository
  evidence."
- **Tests (+1 → 230):** deterministic summary/README excerpt test; mocked LLM
  test now asserts all required headings, grounding/inference rules, README
  evidence `file="README.md"`, `max_tokens >= 2600`, and appended deterministic
  tables/source references.
- **Final gate:** check clean, no missing migrations, `node --check` clean
  (13 modules), **230 tests OK**.

### Phase 12 — public About DevInsight page (2026-12-29)
- **Public route:** `/about/` (`projects:about`, GET/HEAD via `require_safe`)
  renders `templates/about.html` without login and without database queries.
  It reuses the workspace shell; signed-out visitors get account links
  (Sign in / Create account) instead of the project switcher, workspace nav and
  sign-out form. The brand link points to `/about/` for anonymous visitors and
  `/` for signed-in users.
- **Content:** grounded overview of what DevInsight is, how the ingestion →
  static parsing → snapshot vector index → exploration/agent workflow runs,
  all nine workspace modules (Overview, Explorer, Digital Twin, Architecture,
  Documentation, Change Impact, Ask repository, Memory, Project settings), who
  it is for, and privacy/isolation/grounding guarantees (no code execution,
  owner-scoped 404 isolation, optional default-off LLM with validated
  citations, explicit evidence gaps). The `/demo/` sample preview link is shown
  only when `DEMO_UI_ENABLED=True`.
- **Discoverability and styling:** added the About nav item (active state,
  command-palette entry) to the sidebar and About links on login/register and
  the sidebar footer; added `static/css/about.css` with responsive card, step,
  module and split-panel layouts at 1440/390; no changes to `templates/demo/`
  or `apps/demo/`.
- **Tests (+4 → 234):** `AboutPageTests` cover anonymous 200/content/zero
  queries, demo link gating, login/register links, and signed-in workspace
  links plus sidebar link on the Projects page.
- **Standalone UI export:** synced `templates/` and `static/` (including
  `about.html` and `about.css`) while keeping export-only
  `templates/demo/projects.html` intact; export `manage.py check` clean.
- **Final gate:** check clean, no missing migrations, `node --check` clean
  (13 modules), 53/53 templates compile, **`Ran 234 tests … OK`**.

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
---

## Next steps (if work continues)

1. Optional: Playwright smoke suite for the 9 sections at 360/768/1440 widths.
2. Optional: pytest + `pytest-django` wrapper (the Django runner is already the
   documented path).
3. Optional: seed command variants (empty project, failed job) for demos of
   empty/error states.

Live public GitHub ingestion was verified on 2026-12-29 (Phase 7) against
`https://github.com/pallets/itsdangerous`.
