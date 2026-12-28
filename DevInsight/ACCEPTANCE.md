# Implementation milestones and acceptance checks

## Milestones
1. Scaffold Django, settings, authentication, project models, templates and navigation.
2. Secure ZIP/directory and public GitHub ingestion, job progress, storage, parsing and tests.
3. Snapshot graph, Explorer, Overview, Digital Twin and architecture visualization.
4. Chunking, embeddings, vector indexing, retrieval and citation validation.
5. Orchestration and all four agents, documentation, chat and impact interfaces.
6. Organizational memory, re-indexing, deletion and production hardening.
7. End-to-end verification, accessibility, setup docs and deployment configuration.

## Required acceptance tests
- Register/login/logout; unauthenticated and cross-owner requests cannot access project resources.
- Upload a small original Python fixture with imports, functions, classes and a dependency manifest. Confirm counts, symbols, graph edges and line ranges match the fixture.
- Ingest a public GitHub repo when network is available; handle unavailable network honestly. Test Git integration with mocks/local fixtures without enabling arbitrary local URLs in production.
- Reject malicious ZIP paths, symlinks, oversized inputs and invalid URLs. Confirm source is never executed.
- Confirm real job stages, failure/retry, and successful snapshot activation. Failed re-index preserves old active snapshot.
- Explorer displays escaped source and citations navigate to correct lines. Graph filters and node details work.
- Documentation and code explanations reference actual source. With provider disabled, clearly show deterministic output or configuration requirement.
- Chat retrieves correct project evidence; unrelated questions receive an insufficient-evidence response. Reject invented citations and cross-project retrieval.
- Impact analysis finds expected direct/transitive dependents in a known fixture, handles cycles and reports uncertainty.
- Save, edit, search and archive a memory entry; verify retrieval respects project scope and archived status.
- Deletion removes project data, stored source and vectors, with cleanup failures tracked.
- All eight dashboard sections work with real data and useful empty states. No frontend framework or Node build requirement.
- Run python manage.py check, python manage.py makemigrations --check --dry-run, python manage.py migrate and python manage.py test (or documented pytest equivalent). Run browser smoke tests if tooling is available. Record actual results.

## Delivery documentation
README must include prerequisites, virtualenv setup, dependency installation, environment variables, database and Redis setup, migrations, worker and server commands, demo workflow, test commands, security assumptions and known limitations. Explain static analysis coverage, external LLM privacy, embedding download requirements and production resource needs. Keep requirements pinned and document any deviations from this specification.
