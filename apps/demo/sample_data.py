"""Sample data for the UI preview.

Nothing in this module touches the database or the live project models. Every
value here is illustrative, clearly labelled in the interface as sample data,
and exists only to let the UI be reviewed without authentication or backend
writes. Later phases replace these values with real view context screen by
screen while keeping the same templates and components.
"""
from __future__ import annotations

SAMPLE_USER = {
    "name": "Alex Morgan",
    "email": "alex@devinsight.local",
    "initials": "AM",
}

SAMPLE_PROJECTS: list[dict] = [
    {
        "id": "billing-service",
        "name": "Billing Service",
        "initials": "BS",
        "description": (
            "Invoice, tax and reporting modules for a Python and "
            "JavaScript repository."
        ),
        "source": "github.com/acme/billing-service",
        "status": "ready",
        "status_label": "Ready",
        "status_tone": "success",
        "status_class": "ok",
        "snapshot": "Revision 3",
        "updated": "Updated 2 hours ago",
        "languages": ["Python", "JavaScript"],
        "file_count": 12,
        "symbol_count": 36,
        "edge_count": 64,
        "is_featured": True,
    },
    {
        "id": "mobile-gateway",
        "name": "Mobile Gateway",
        "initials": "MG",
        "description": (
            "Kotlin and TypeScript services behind a mobile API, with a new build in progress."
        ),
        "source": "Uploaded folder · mobile-gateway",
        "status": "processing",
        "status_label": "Rebuilding",
        "status_tone": "accent",
        "status_class": "accent",
        "snapshot": "Revision 2 · previous snapshot live",
        "updated": "Updated 12 minutes ago",
        "languages": ["Kotlin", "TypeScript"],
        "file_count": 44,
        "symbol_count": 190,
        "edge_count": 270,
        "is_featured": False,
    },
    {
        "id": "design-notes",
        "name": "Design Notes",
        "initials": "DN",
        "description": (
            "A new project waiting for its first repository to be connected."
        ),
        "source": "Not connected",
        "status": "draft",
        "status_label": "Draft",
        "status_tone": "neutral",
        "status_class": "neutral",
        "snapshot": "No snapshot yet",
        "updated": "Created yesterday",
        "languages": [],
        "file_count": 0,
        "symbol_count": 0,
        "edge_count": 0,
        "is_featured": False,
    },
]

PROJECT_BY_ID = {project["id"]: project for project in SAMPLE_PROJECTS}

# Icons shipped in static/icons/sprite.svg, listed for the UI kit.
ICON_NAMES: list[str] = [
    "layout-grid",
    "folder-tree",
    "network",
    "blocks",
    "file-text",
    "file-code",
    "git-branch",
    "message-square",
    "bookmark",
    "sliders",
    "search",
    "plus",
    "filter",
    "menu",
    "x",
    "chevron-down",
    "chevron-right",
    "chevron-left",
    "arrow-right",
    "arrow-left",
    "folder",
    "folder-open",
    "upload",
    "github",
    "refresh",
    "trash",
    "download",
    "copy",
    "external-link",
    "check",
    "alert-triangle",
    "info",
    "play",
    "more-horizontal",
    "clock",
    "lock",
    "layers",
    "panel-left",
    "sun",
    "moon",
    "command",
    "sparkles",
    "star",
    "pin",
    "compass",
    "keyboard",
    "arrow-up-right",
    "chevron-up",
    "zap",
    "rocket",
]

# Navigation groups for a project workspace. Tuple fields:
# (section key, label, icon name, phase that builds the full screen)
NAV_GROUPS: list[dict] = [
    {
        "label": "Workspace",
        "tone": "coral",
        "items": [
            {"key": "overview", "label": "Overview", "icon": "layout-grid", "phase": 2, "tone": "coral"},
            {"key": "explorer", "label": "Explorer", "icon": "folder-tree", "phase": 3, "tone": "amber"},
            {"key": "twin", "label": "Digital twin", "icon": "network", "phase": 3, "tone": "teal"},
            {"key": "architecture", "label": "Architecture", "icon": "blocks", "phase": 3, "tone": "violet"},
        ],
    },
    {
        "label": "Intelligence",
        "tone": "violet",
        "items": [
            {"key": "documentation", "label": "Documentation", "icon": "file-text", "phase": 4, "tone": "pink"},
            {"key": "impact", "label": "Change impact", "icon": "git-branch", "phase": 4, "tone": "coral"},
            {"key": "chat", "label": "Ask repository", "icon": "message-square", "phase": 4, "tone": "blue"},
        ],
    },
    {
        "label": "Knowledge",
        "tone": "amber",
        "items": [
            {"key": "memory", "label": "Memory", "icon": "bookmark", "phase": 4, "tone": "amber"},
        ],
    },
    {
        "label": "Manage",
        "tone": "teal",
        "items": [
            {"key": "settings", "label": "Project settings", "icon": "sliders", "phase": 2, "tone": "teal"},
        ],
    },
]

SECTION_ORDER = [
    "overview",
    "explorer",
    "twin",
    "architecture",
    "documentation",
    "impact",
    "chat",
    "memory",
    "settings",
]

SCREENS: dict[str, dict] = {
    "overview": {
        "title": "Overview",
        "eyebrow": "Project workspace",
        "icon": "layout-grid",
        "phase": 2,
        "description": (
            "A calm, scannable summary of the repository: what changed, what "
            "the snapshot contains, and where to go next."
        ),
        "planned": [
            "Outcome-first summary with snapshot, source and freshness in one header",
            "Six clearly ranked metrics with plain-language explanations",
            "Language composition, recent commits and source provenance",
            "Limitations and technical details kept available without crowding the page",
        ],
    },
    "explorer": {
        "title": "Explorer",
        "eyebrow": "Code navigation",
        "icon": "folder-tree",
        "phase": 3,
        "description": (
            "Read the repository without leaving the workspace: browsable "
            "files, readable source and the symbols that matter."
        ),
        "planned": [
            "Searchable file tree with clear language and file-type icons",
            "Syntax-highlighted code viewer with stable line targets",
            "Symbol panel and an Explain-this-file side drawer",
            "Mobile pane switch instead of squeezing three columns onto small screens",
        ],
    },
    "twin": {
        "title": "Digital twin",
        "eyebrow": "Repository model",
        "icon": "network",
        "phase": 3,
        "description": (
            "Inspect the structured model behind the workspace: files, symbols, "
            "relationships, dependencies and captured commits."
        ),
        "planned": [
            "Entity tabs with counts and a focused search and filter toolbar",
            "Clean data tables built for long paths and technical values",
            "Row inspector drawer with evidence and plain-language context",
            "Useful empty states when a snapshot has no commits or dependencies",
        ],
    },
    "architecture": {
        "title": "Architecture",
        "eyebrow": "System map",
        "icon": "blocks",
        "phase": 3,
        "description": (
            "See how modules connect, follow dependencies and understand "
            "which relationships are verified and which are uncertain."
        ),
        "planned": [
            "Full-width graph with zoom, fit-to-view and search controls",
            "Edge filters and a legible legend that does not rely on colour alone",
            "Node inspector drawer and an accessible relationship table fallback",
            "A deliberate small-screen reading mode for the graph",
        ],
    },
    "documentation": {
        "title": "Documentation",
        "eyebrow": "Documentation centre",
        "icon": "file-text",
        "phase": 4,
        "description": (
            "Read generated project, file and symbol documentation with every "
            "claim connected back to its source."
        ),
        "planned": [
            "Document library grouped by scope with search",
            "Comfortable long-form reading layout with an in-page contents list",
            "Generate and regenerate actions moved into a focused dialog",
            "Citation chips with inline source views beside a readable citation map",
        ],
    },
    "impact": {
        "title": "Change impact",
        "eyebrow": "Change planning",
        "icon": "git-branch",
        "phase": 4,
        "description": (
            "Describe a proposed change and review the files, symbols and "
            "tests that may be affected, with evidence and stated uncertainty."
        ),
        "planned": [
            "Guided target picker with suggested targets and a clear scope choice",
            "A dedicated report view with risk, direct effects and downstream effects",
            "Evidence paths, files to review and suggested tests in separate sections",
            "Uncertainty and limits shown as a first-class part of the result",
        ],
    },
    "chat": {
        "title": "Ask repository",
        "eyebrow": "Grounded questions",
        "icon": "message-square",
        "phase": 4,
        "description": (
            "Ask questions about the project and get answers grounded in the "
            "active snapshot, with sources you can open and check."
        ),
        "planned": [
            "Collapsible conversation history and a focused reading column",
            "Example questions that teach useful ways to ask",
            "Inline source citations, loading states and a clear insufficient-evidence state",
            "A mobile-first composer and the same full experience at every width",
        ],
    },
    "memory": {
        "title": "Memory",
        "eyebrow": "Organisational knowledge",
        "icon": "bookmark",
        "phase": 4,
        "description": (
            "Keep the decisions, context and trade-offs that explain why the "
            "code looks the way it does."
        ),
        "planned": [
            "Search, status filter and tag chips in one coherent toolbar",
            "Readable decision cards and a calm detail view",
            "Focused create and edit forms with helpful guidance",
            "A clear note on when agents can use memory entries as evidence",
        ],
    },
    "settings": {
        "title": "Project settings",
        "eyebrow": "Manage project",
        "icon": "sliders",
        "phase": 2,
        "description": (
            "Manage project details, review snapshot history and handle "
            "re-indexing and deletion safely."
        ),
        "planned": [
            "Clear sections for general details, snapshots, history and danger zone",
            "Snapshot timeline that makes the active revision obvious",
            "Re-index and retry actions with plain-language consequences",
            "A deliberate confirmation dialog for destructive actions",
        ],
    },
}

# Phase 2 workspace data: the full Overview and Project settings screens for
# each lifecycle state. Quick links only carry a section key here; the view
# resolves them to preview URLs so the data never hard-codes a route.
WORKSPACES: dict[str, dict] = {
    "billing-service": {
        "overview": {
            "state": "ready",
            "headline": "Revision 3 is ready",
            "summary": (
                "The active snapshot finished analysing two hours ago. The workspace "
                "is serving Revision 3, with documentation and grounded answers "
                "available for this snapshot."
            ),
            "facts": [
                {"icon": "layers", "label": "Revision 3 · active"},
                {"icon": "clock", "label": "Completed today, 09:12"},
                {"icon": "github", "label": "github.com/acme/billing-service"},
            ],
            "active_job": None,
            "live_notice": None,
            "metrics_title": "Snapshot metrics",
            "metrics_sub": "Six ranked numbers that summarise what Revision 3 contains.",
            "metrics": [
                {
                    "label": "Files",
                    "value": "12",
                    "note": "11 source files and 1 document were analysed.",
                },
                {
                    "label": "Symbols",
                    "value": "36",
                    "note": "Functions, classes and constants, indexed across 48 chunks.",
                },
                {
                    "label": "Graph edges",
                    "value": "64",
                    "note": "Relationships between 26 nodes in the digital twin.",
                },
                {
                    "label": "Dependencies",
                    "value": "14",
                    "note": "12 resolved and 2 left unresolved — kept visible for review.",
                    "tone": "warn",
                },
                {
                    "label": "Commits",
                    "value": "18",
                    "note": "Captured from the repository's git history.",
                },
                {
                    "label": "Weak components",
                    "value": "1",
                    "note": "Found in 4.2 seconds of pipeline time.",
                },
            ],
            "languages_title": "Language composition",
            "languages_sub": "Measured by file size in Revision 3.",
            "languages": [
                {"name": "Python", "meta": "8 files · 28.4 KB", "share": 66},
                {"name": "JavaScript", "meta": "3 files · 11.2 KB", "share": 26},
                {"name": "Markdown", "meta": "1 file · 3.1 KB", "share": 8},
            ],
            "frameworks": ["Django", "Stripe API", "Vanilla JS"],
            "commits": [
                {
                    "sha": "a3f9c21e",
                    "subject": "Apply tax per line item instead of invoice total",
                    "author": "Maya Iyer",
                    "when": "2 hours ago",
                },
                {
                    "sha": "7c41b0d8",
                    "subject": "Add Stripe webhook handler for failed payments",
                    "author": "Arjun Nair",
                    "when": "Yesterday",
                },
                {
                    "sha": "e82d5f04",
                    "subject": "Extract invoice rounding into a helper",
                    "author": "Maya Iyer",
                    "when": "2 days ago",
                },
                {
                    "sha": "1b6a9c73",
                    "subject": "Document tax rules for regional invoices",
                    "author": "Lena Fischer",
                    "when": "3 days ago",
                },
                {
                    "sha": "d05e7a19",
                    "subject": "Initial billing module and report renderer",
                    "author": "Arjun Nair",
                    "when": "Last week",
                },
            ],
            "commits_empty": None,
            "provenance": [
                {"label": "Active snapshot", "value": "Revision 3"},
                {"label": "Parser", "value": "2.4.0", "mono": True},
                {"label": "Embeddings", "value": "all-MiniLM-L6-v2"},
                {"label": "Vector index", "value": "pgvector · 48 chunks"},
                {"label": "Completed", "value": "Today, 09:12"},
            ],
            "limitations": [
                "Dynamic imports in web/app.js are inferred rather than verified by static analysis.",
                "Files under static/vendor/ are skipped, including legacy_report.js.",
                "2 of 14 dependencies could not be resolved to a symbol.",
            ],
            "quick_links": [
                {
                    "section": "explorer",
                    "icon": "folder-tree",
                    "title": "Explorer",
                    "sub": "12 files in Revision 3",
                },
                {
                    "section": "twin",
                    "icon": "network",
                    "title": "Digital twin",
                    "sub": "36 symbols · 64 edges",
                },
                {
                    "section": "documentation",
                    "icon": "file-text",
                    "title": "Documentation",
                    "sub": "4 generated documents",
                },
                {
                    "section": "impact",
                    "icon": "git-branch",
                    "title": "Change impact",
                    "sub": "2 reports",
                },
                {
                    "section": "chat",
                    "icon": "message-square",
                    "title": "Ask repository",
                    "sub": "Answers grounded in Revision 3",
                },
                {
                    "section": "memory",
                    "icon": "bookmark",
                    "title": "Memory",
                    "sub": "4 active · 1 archived",
                },
            ],
        },
        "settings": {
            "record": [
                {"label": "Project ID", "value": "prj_7f3a9c2e", "mono": True},
                {"label": "Created", "value": "22 Dec 2026, 10:14"},
                {"label": "Last updated", "value": "Today, 09:12"},
                {"label": "Owner", "value": "Alex Morgan"},
            ],
            "source_type": "GitHub repository",
            "source_value": "github.com/acme/billing-service",
            "source_hint": "The source is fixed for this project. Add a new project to connect a different repository or archive.",
            "limits": [
                {"label": "Active snapshot", "value": "Revision 3"},
                {"label": "Parser", "value": "2.4.0", "mono": True},
                {"label": "Embeddings", "value": "all-MiniLM-L6-v2 · 384 dimensions"},
                {"label": "Vector index", "value": "pgvector · 48 chunks"},
            ],
            "limits_note": "Analysis is static — uploaded code is never executed.",
            "snapshots": [
                {
                    "revision": 3,
                    "status": "Active",
                    "status_class": "ok",
                    "state": "active",
                    "when": "Today, 09:12",
                    "meta": "12 files · 36 symbols · 64 edges · completed in 4.2s",
                    "note": "The workspace is serving this snapshot.",
                },
                {
                    "revision": 2,
                    "status": "Superseded",
                    "status_class": "neutral",
                    "state": "superseded",
                    "when": "Yesterday, 16:40",
                    "meta": "11 files · 33 symbols · 58 edges",
                },
                {
                    "revision": 1,
                    "status": "Superseded",
                    "status_class": "neutral",
                    "state": "superseded",
                    "when": "24 Dec, 11:05",
                    "meta": "9 files · 27 symbols · 44 edges",
                },
            ],
            "snapshots_empty": None,
            "jobs": [
                {
                    "stage": "Activating snapshot",
                    "status": "Succeeded",
                    "status_class": "ok",
                    "progress": "100%",
                    "finished": "Today, 09:12",
                    "is_reindex": True,
                },
                {
                    "stage": "Computing embeddings",
                    "status": "Succeeded",
                    "status_class": "ok",
                    "progress": "100%",
                    "finished": "Today, 09:11",
                    "is_reindex": True,
                },
                {
                    "stage": "Resolving references",
                    "status": "Succeeded",
                    "status_class": "ok",
                    "progress": "100%",
                    "finished": "Today, 09:11",
                    "is_reindex": True,
                },
                {
                    "stage": "Parsing source",
                    "status": "Succeeded",
                    "status_class": "ok",
                    "progress": "100%",
                    "finished": "Yesterday, 16:40",
                },
                {
                    "stage": "Staging input",
                    "status": "Succeeded",
                    "status_class": "ok",
                    "progress": "100%",
                    "finished": "Yesterday, 16:38",
                },
            ],
            "jobs_empty": None,
            "can_reindex": True,
            "reindex_hint": "",
        },
    },
    "mobile-gateway": {
        "overview": {
            "state": "processing",
            "headline": "Revision 2 is being built",
            "summary": (
                "Revision 1 stays live across the workspace until the new snapshot "
                "finishes. You can keep reading files, documentation and answers "
                "without waiting."
            ),
            "facts": [
                {"icon": "layers", "label": "Revision 1 live"},
                {"icon": "clock", "label": "Started 12 minutes ago"},
                {"icon": "upload", "label": "Uploaded folder · mobile-gateway"},
            ],
            "active_job": {
                "revision": 2,
                "stage": "Resolving references",
                "progress": 64,
                "message": "Linking imports across 48 files · 31 of 48 mapped",
                "started": "Started 12 minutes ago · attempt 1 of 3",
                "steps": [
                    {"label": "Upload received", "state": "done"},
                    {"label": "Enumerating files", "state": "done"},
                    {"label": "Parsing source", "state": "done"},
                    {"label": "Resolving references", "state": "active"},
                    {"label": "Building graph", "state": "todo"},
                    {"label": "Indexing vectors", "state": "todo"},
                    {"label": "Activating snapshot", "state": "todo"},
                ],
            },
            "live_notice": "Showing numbers from Revision 1, the previous snapshot. The workspace keeps serving it until Revision 2 is activated.",
            "metrics_title": "Revision 1 metrics",
            "metrics_sub": "The snapshot currently powering the workspace while Revision 2 builds.",
            "metrics": [
                {
                    "label": "Files",
                    "value": "44",
                    "note": "38 source files and 6 documents were analysed in Revision 1.",
                },
                {
                    "label": "Symbols",
                    "value": "190",
                    "note": "Functions, classes and interfaces across Kotlin and TypeScript.",
                },
                {
                    "label": "Graph edges",
                    "value": "270",
                    "note": "Relationships between 134 nodes in the digital twin.",
                },
                {
                    "label": "Dependencies",
                    "value": "12",
                    "note": "10 resolved and 2 left unresolved — kept visible for review.",
                    "tone": "warn",
                },
                {
                    "label": "Commits",
                    "value": "0",
                    "note": "Uploaded folders do not include git history.",
                    "tone": "muted",
                },
                {
                    "label": "Weak components",
                    "value": "3",
                    "note": "Found in 9.8 seconds of pipeline time.",
                },
            ],
            "languages_title": "Language composition",
            "languages_sub": "Measured by file size in Revision 1.",
            "languages": [
                {"name": "Kotlin", "meta": "20 files · 61.2 KB", "share": 45},
                {"name": "TypeScript", "meta": "18 files · 55.8 KB", "share": 41},
                {"name": "GraphQL", "meta": "4 files · 12.2 KB", "share": 9},
                {"name": "Markdown", "meta": "2 files · 6.8 KB", "share": 5},
            ],
            "frameworks": ["Ktor", "Exposed", "Apollo GraphQL"],
            "commits": [],
            "commits_empty": {
                "title": "No git history captured",
                "text": "This project was uploaded as a folder, so commits are not available. Revision 2 will not add them.",
            },
            "provenance": [
                {"label": "Live snapshot", "value": "Revision 1"},
                {"label": "Parser", "value": "2.4.0", "mono": True},
                {"label": "Embeddings", "value": "all-MiniLM-L6-v2"},
                {"label": "Vector index", "value": "pgvector · 196 chunks"},
                {"label": "Completed", "value": "Yesterday, 18:20"},
            ],
            "limitations": [
                "Generated Kotlin sources under build/ are skipped.",
                "GraphQL schema links are inferred from field names, not verified.",
                "Commit history is unavailable because the source is an uploaded folder.",
            ],
            "quick_links": [
                {
                    "section": "explorer",
                    "icon": "folder-tree",
                    "title": "Explorer",
                    "sub": "44 files in Revision 1",
                },
                {
                    "section": "twin",
                    "icon": "network",
                    "title": "Digital twin",
                    "sub": "190 symbols · 270 edges",
                },
                {
                    "section": "documentation",
                    "icon": "file-text",
                    "title": "Documentation",
                    "sub": "3 generated documents",
                },
                {
                    "section": "impact",
                    "icon": "git-branch",
                    "title": "Change impact",
                    "sub": "1 report",
                },
                {
                    "section": "chat",
                    "icon": "message-square",
                    "title": "Ask repository",
                    "sub": "Answers grounded in Revision 1",
                },
                {
                    "section": "memory",
                    "icon": "bookmark",
                    "title": "Memory",
                    "sub": "2 active · 1 archived",
                },
            ],
        },
        "settings": {
            "record": [
                {"label": "Project ID", "value": "prj_4c81e0a7", "mono": True},
                {"label": "Created", "value": "20 Dec 2026, 15:02"},
                {"label": "Last updated", "value": "12 minutes ago"},
                {"label": "Owner", "value": "Alex Morgan"},
            ],
            "source_type": "Uploaded folder",
            "source_value": "mobile-gateway/ (uploaded copy)",
            "source_hint": "Re-indexing reuses the stored copy of the uploaded folder.",
            "limits": [
                {"label": "Active snapshot", "value": "Revision 1 (live)"},
                {"label": "Building", "value": "Revision 2 · 64%"},
                {"label": "Parser", "value": "2.4.0", "mono": True},
                {"label": "Embeddings", "value": "all-MiniLM-L6-v2 · 384 dimensions"},
                {"label": "Vector index", "value": "pgvector · 196 chunks"},
            ],
            "limits_note": "Analysis is static — uploaded code is never executed.",
            "snapshots": [
                {
                    "revision": 2,
                    "status": "Building",
                    "status_class": "accent",
                    "state": "building",
                    "when": "Started 12 minutes ago",
                    "meta": "48 files discovered · Resolving references · 64%",
                    "note": "Revision 1 stays live until this build finishes.",
                    "progress": 64,
                },
                {
                    "revision": 1,
                    "status": "Active",
                    "status_class": "ok",
                    "state": "active",
                    "when": "Yesterday, 18:20",
                    "meta": "44 files · 190 symbols · 270 edges",
                    "note": "The workspace reads from this snapshot while Revision 2 builds.",
                },
            ],
            "snapshots_empty": None,
            "jobs": [
                {
                    "stage": "Resolving references",
                    "status": "Running",
                    "status_class": "accent",
                    "progress": "64%",
                    "finished": "In progress",
                    "running": True,
                    "is_reindex": True,
                    "attempts": 1,
                },
                {
                    "stage": "Parsing source",
                    "status": "Succeeded",
                    "status_class": "ok",
                    "progress": "100%",
                    "finished": "12 minutes ago",
                    "is_reindex": True,
                },
                {
                    "stage": "Staging input",
                    "status": "Succeeded",
                    "status_class": "ok",
                    "progress": "100%",
                    "finished": "13 minutes ago",
                    "is_reindex": True,
                },
                {
                    "stage": "Computing embeddings",
                    "status": "Failed",
                    "status_class": "danger",
                    "progress": "42%",
                    "finished": "Yesterday, 18:19",
                    "failed": True,
                    "attempts": 3,
                    "error": "Embedding provider timed out after 3 attempts.",
                },
            ],
            "jobs_empty": None,
            "can_reindex": False,
            "reindex_hint": "A build is already running and Revision 1 stays live until it finishes",
        },
    },
    "design-notes": {
        "overview": {
            "state": "draft",
            "headline": "Build the first snapshot",
            "summary": (
                "Design Notes has no source yet. Connect a GitHub repository or "
                "upload an archive to build the first snapshot; the workspace switches "
                "on as soon as analysis finishes."
            ),
            "facts": [
                {"icon": "folder", "label": "No source connected"},
                {"icon": "clock", "label": "Created yesterday"},
                {"icon": "lock", "label": "Draft project"},
            ],
            "active_job": None,
            "live_notice": None,
            "setup_title": "What happens next",
            "setup_steps": [
                {
                    "icon": "upload",
                    "title": "1. Add a source",
                    "text": "Paste a public GitHub URL, or upload a ZIP archive or folder. Source code is analysed statically and never executed.",
                },
                {
                    "icon": "network",
                    "title": "2. Build the model",
                    "text": "Files are enumerated, parsed and linked into a digital twin, then chunked and indexed for search.",
                },
                {
                    "icon": "layers",
                    "title": "3. Open the workspace",
                    "text": "Overview metrics, explorer, documentation, change impact and grounded chat switch on for the new snapshot.",
                },
            ],
        },
        "settings": {
            "record": [
                {"label": "Project ID", "value": "prj_9d2b6f13", "mono": True},
                {"label": "Created", "value": "26 Dec 2026, 17:40"},
                {"label": "Last updated", "value": "Yesterday"},
                {"label": "Owner", "value": "Alex Morgan"},
            ],
            "source_type": "Not connected",
            "source_value": "No source connected",
            "source_hint": "Connect a source from the Overview before analysis can start.",
            "limits": [
                {"label": "Active snapshot", "value": "None yet"},
                {"label": "Parser", "value": "—"},
                {"label": "Embeddings", "value": "—"},
                {"label": "Vector index", "value": "—"},
            ],
            "limits_note": "Limits appear here once the first snapshot is built.",
            "snapshots": [],
            "snapshots_empty": {
                "title": "No snapshots yet",
                "text": "Once a source is connected, each analysis run appears here with its files, symbols and status.",
            },
            "jobs": [],
            "jobs_empty": {
                "title": "No ingestion runs yet",
                "text": "Pipeline stages and retries are recorded here after the first source is connected.",
            },
            "can_reindex": False,
            "reindex_hint": "Connect a source before re-indexing",
        },
    },
}
