# DevInsight — Master implementation prompt

Act as a senior Django engineer, software architect, AI engineer and UI designer. Build a working repository-aware software intelligence platform named DevInsight. Implement the application, not merely a plan or mockup. Read every Markdown reference in this directory before coding. Treat them as the requirements baseline. Inspect existing files before modifying them; preserve unrelated work.

## Non-negotiable constraints
- Use Python 3.12, Django 5.2 LTS, server-rendered Django templates, semantic HTML5, custom CSS and vanilla JavaScript. No React, Vue, Angular, Next.js, SPA, Tailwind, Bootstrap or Node build pipeline. D3.js and Highlight.js may be used as locally served, pinned libraries.
- Use a modular Django monolith, PostgreSQL in production, SQLite for local development, ChromaDB for embeddings, NetworkX for graph analysis, Python AST and Tree-sitter for parsing, GitPython for Git metadata, Celery and Redis for production background jobs. Provide an explicitly configured synchronous development mode.
- Use a configurable LLM adapter and Sentence Transformers embeddings. Keep credentials in environment variables. Never claim an AI operation succeeded if no provider is configured. Provide useful deterministic analysis without an LLM and label it accordingly.
- No fabricated repository metrics, relationships, citations, documentation, reports or chat answers. No hardcoded dashboard data outside explicitly labeled fixtures. Every feature must operate on the selected project snapshot.
- Design a restrained, human-designed developer tool according to UI_DESIGN.md. Avoid generic AI dashboard styling.

## Product workflow
1. Register or sign in, create a project by uploading a ZIP archive of a folder, selecting a directory through a supported browser, or entering a public GitHub repository URL. Private repositories are out of scope for the initial release.
2. Validate input and queue ingestion. Show real processing stages, progress, errors and retry options.
3. Extract supported source files, docs, manifests and available Git history. Parse symbols, imports, calls, routes and dependencies without executing repository code.
4. Build a versioned Digital Twin consisting of relational entities, typed graph edges and searchable semantic chunks. Record unresolved references and analysis limitations.
5. Expose project overview, file explorer, Digital Twin, documentation centre, architecture visualization, change impact analysis, repository chatbot and organizational memory.
6. Coordinate four specialized agents using an explicit orchestration service. Retrieve evidence before generation, validate structured output and persist results with source references.
7. Allow re-indexing and project deletion. Keep snapshot versions consistent and remove associated files, vectors and derived data when deleting.

## Implementation procedure
- First inspect the workspace and write IMPLEMENTATION_PLAN.md with milestones, assumptions and acceptance criteria. Then implement milestones in order; do not stop after planning.
- Create Django project config and apps: accounts, projects, ingestion, digital_twin, intelligence, memory and dashboard. Keep views thin, use forms for validation and services for business logic. Avoid circular dependencies.
- Implement models, migrations, permissions, URL namespaces, templates, static assets, ingestion services, retrieval and graph services, agent services, background tasks and tests.
- Build one end-to-end vertical slice (upload -> parse -> graph -> explorer -> grounded question) before expanding features. Follow ARCHITECTURE.md, AI_AGENTS.md and UI_DESIGN.md.
- Use real Django forms, CSRF protection, accessible controls, pagination, meaningful empty states and error handling. Use same-origin JSON endpoints only where interactive UI needs them.
- Create requirements.txt with compatible pinned dependencies, .env.example, .gitignore, README.md, Docker Compose for PostgreSQL/Redis and optional deployment services, and a small original demo repository fixture. Do not commit secrets or generated vector stores.
- Document setup on Windows and Linux/macOS, migration commands, worker startup, embedding model download, provider configuration, tests and limitations. Include a no-LLM development workflow.
- Run Django system checks, migrations and tests. Exercise the demo ingestion and key pages. Fix failures rather than hiding them. Report any checks that cannot be run and why.
- Maintain PROGRESS.md as implementation proceeds, distinguishing completed, partial and unimplemented work. Do not claim completion until ACCEPTANCE.md is satisfied or explicitly report outstanding items.

## Definition of done
A developer can start the app from documented commands, sign in, ingest a real repository, inspect actual files and relationships, generate grounded documentation, ask repository-specific questions, evaluate a proposed change and save/retrieve design decisions. All project resources are isolated by ownership. The application works without a frontend build step. Deliver runnable code, tests and documentation, not screenshots alone.
