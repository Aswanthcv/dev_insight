"""Assemble Phase 3 preview contexts from the sample file sets.

``phase3_data`` / ``phase3_mobile`` hold the illustrative source files. This
module adds the relationships, symbolic model, dependencies, commits and
architecture graph, then shapes them into the context dictionaries that the
Explorer, Digital twin and Architecture templates and their small vanilla-JS
controllers expect. It never imports Django models or touches the database.
"""
from __future__ import annotations

from .phase3_data import (
    BILLING_FILES,
    EDGE_TYPE_META,
    EDGE_TYPES,
)
from .phase3_mobile import MOBILE_FILES

NODE_KIND_LABELS = {
    "file": "File",
    "symbol": "Symbol",
    "package": "Package",
    "external": "External package",
    "unresolved": "Unresolved reference",
    "route": "Route",
}
NODE_KIND_ORDER = ["route", "file", "symbol", "package", "external", "unresolved"]

VERIFICATION_LABELS = {
    "verified": "Verified",
    "inferred": "Inferred",
    "unresolved": "Unresolved",
}
VERIFICATION_ORDER = ["verified", "inferred", "unresolved"]
VERIFICATION_BADGE = {"verified": "ok", "inferred": "warn", "unresolved": "danger"}
VERIFICATION_NOTES = {
    "verified": "A direct reference was found in the parsed source of this snapshot.",
    "inferred": "No direct statement was found; the link is inferred from naming or usage patterns.",
    "unresolved": "A reference exists in the code, but the target could not be resolved inside this snapshot.",
}

DEPENDENCY_ECOSYSTEMS = {
    "pypi": "PyPI",
    "npm": "npm",
    "maven": "Maven",
}
DEPENDENCY_KINDS = {"runtime": "Runtime", "dev": "Development"}
DEPENDENCY_STATUSES = {"resolved": "Resolved", "unresolved": "Unresolved"}

SNAPSHOT_TOTALS = {
    "billing-service": {
        "revision": "Revision 3",
        "files": 12,
        "symbols": 36,
        "edges": 64,
        "nodes": 26,
        "dependencies": 14,
        "commits": 18,
        "file_kinds": "11 source files and 1 document",
        "locale": "en-GB",
    },
    "mobile-gateway": {
        "revision": "Revision 1",
        "files": 44,
        "symbols": 190,
        "edges": 270,
        "nodes": 134,
        "dependencies": 12,
        "commits": 0,
        "file_kinds": "38 source files and 6 documents",
        "locale": "en-GB",
    },
}

MOBILE_LIVE_NOTICE = {
    "title": "Revision 1 is live while Revision 2 builds",
    "text": (
        "Revision 2 is 64% complete (Resolving references). This screen keeps "
        "serving Revision 1 until the new snapshot is activated."
    ),
}

# --------------------------------------------------------------------------- #
# Billing Service architecture graph (26 nodes, 64 edges)
# --------------------------------------------------------------------------- #

_BILLING_NODES_RAW = [
    {
        "id": "route-invoice-create", "label": "Invoices · create",
        "sublabel": "POST /invoices/create/", "kind": "route",
        "file": "billing/urls.py", "lines": "9", "x": 120, "y": 130,
        "summary": "Create endpoint mapped to billing.invoice.calculate_total in billing/urls.py.",
        "why": "This is the route clients call before any invoice exists; web/api.js posts to it when saving a draft.",
    },
    {
        "id": "route-monthly-report", "label": "Monthly report",
        "sublabel": "GET /reports/monthly/", "kind": "route",
        "file": "billing/urls.py", "lines": "11", "x": 120, "y": 230,
        "summary": "Read endpoint that returns reporting.build_monthly_report for the selected month.",
        "why": "Used by the reporting screen and by clients requesting a monthly summary.",
    },
    {
        "id": "route-stripe-webhook", "label": "Stripe webhook",
        "sublabel": "POST /webhooks/stripe/", "kind": "route",
        "file": "billing/urls.py", "lines": "12", "x": 120, "y": 470,
        "summary": "Webhook endpoint that delegates to billing.stripe_webhook.stripe_webhook.",
        "why": "Receives Stripe payment events; a failure here can leave an invoice status behind.",
    },
    {
        "id": "entry-init-billing-page", "label": "initBillingPage()",
        "sublabel": "web/app.js", "kind": "symbol",
        "file": "web/app.js", "lines": "39-47", "x": 120, "y": 670,
        "summary": "Browser controller that loads one invoice and paints the invoice table.",
        "why": "The entry point of the web client; it coordinates web/api.js and web/cart.js.",
    },
    {
        "id": "entry-save-invoice", "label": "saveInvoice()",
        "sublabel": "web/api.js", "kind": "symbol",
        "file": "web/api.js", "lines": "20-25", "x": 120, "y": 790,
        "summary": "Client wrapper that POSTs a draft invoice to /invoices/create/.",
        "why": "Maps directly to the invoice-create route and serialises the cart state.",
    },
    {
        "id": "file-urls", "label": "urls.py", "sublabel": "billing",
        "kind": "file", "file": "billing/urls.py", "lines": "", "x": 400, "y": 110,
        "summary": "Billing route table wiring handlers to URL paths.",
        "why": "Small file, but every HTTP entry point passes through it.",
    },
    {
        "id": "file-invoice", "label": "invoice.py", "sublabel": "billing",
        "kind": "file", "file": "billing/invoice.py", "lines": "", "x": 400, "y": 190,
        "summary": "Invoice draft object, discounts and the calculate_total entry point.",
        "why": "Core pricing logic; changes here affect every total in the service.",
    },
    {
        "id": "file-tax", "label": "tax.py", "sublabel": "billing",
        "kind": "file", "file": "billing/tax.py", "lines": "", "x": 400, "y": 270,
        "summary": "Regional tax rates and Decimal tax calculation.",
        "why": "Isolates regional rules so rates can change independently of invoicing.",
    },
    {
        "id": "file-models", "label": "models.py", "sublabel": "billing",
        "kind": "file", "file": "billing/models.py", "lines": "", "x": 400, "y": 360,
        "summary": "Django models for customers and persisted invoices, plus the LineItem helper.",
        "why": "Owns the stored shapes that other modules import.",
    },
    {
        "id": "file-rounding", "label": "rounding.py", "sublabel": "billing",
        "kind": "file", "file": "billing/rounding.py", "lines": "", "x": 400, "y": 450,
        "summary": "Deterministic half-up Decimal rounding and money formatting.",
        "why": "Shared by invoice and tax so totals never disagree by a cent.",
    },
    {
        "id": "file-reporting", "label": "reporting.py", "sublabel": "billing",
        "kind": "file", "file": "billing/reporting.py", "lines": "", "x": 400, "y": 540,
        "summary": "Monthly report aggregation and Postgres queries.",
        "why": "Read-only reporting path; depends on invoice and tax helpers for totals.",
    },
    {
        "id": "file-stripe-webhook", "label": "stripe_webhook.py", "sublabel": "billing",
        "kind": "file", "file": "billing/stripe_webhook.py", "lines": "", "x": 400, "y": 630,
        "summary": "Stripe signature verification and failed-payment handler.",
        "why": "The only inbound integration point for payment events.",
    },
    {
        "id": "file-web-app", "label": "app.js", "sublabel": "web",
        "kind": "file", "file": "web/app.js", "lines": "", "x": 400, "y": 720,
        "summary": "Browser controller for the invoice screen.",
        "why": "Starts the client flow and renders invoice rows.",
    },
    {
        "id": "file-web-cart", "label": "cart.js", "sublabel": "web",
        "kind": "file", "file": "web/cart.js", "lines": "", "x": 400, "y": 795,
        "summary": "Client-side cart helpers that persist draft lines.",
        "why": "Estimates the cart total in the browser before the server recalculates it.",
    },
    {
        "id": "file-web-api", "label": "api.js", "sublabel": "web",
        "kind": "file", "file": "web/api.js", "lines": "", "x": 400, "y": 860,
        "summary": "Fetch wrapper for the billing API.",
        "why": "Single place where the browser talks to Django routes.",
    },
    {
        "id": "sym-invoice", "label": "class Invoice", "sublabel": "billing/invoice.py",
        "kind": "symbol", "file": "billing/invoice.py", "lines": "13-26", "x": 700, "y": 130,
        "summary": "In-memory draft with customer, currency, lines and issued date.",
        "why": "Keeps draft assembly separate from the persisted InvoiceRecord model.",
    },
    {
        "id": "sym-apply-discount", "label": "apply_discount()", "sublabel": "billing/invoice.py",
        "kind": "symbol", "file": "billing/invoice.py", "lines": "29-32", "x": 700, "y": 210,
        "summary": "Returns new line items with discounted unit prices.",
        "why": "Discounting happens before tax, so tax is calculated on the discounted amount.",
    },
    {
        "id": "sym-calculate-total", "label": "calculate_total()", "sublabel": "billing/invoice.py",
        "kind": "symbol", "file": "billing/invoice.py", "lines": "35-41", "x": 700, "y": 295,
        "summary": "Applies an optional discount, adds tax and rounds once to two decimals.",
        "why": "The single server-side total calculation used by invoices, reports and webhooks.",
    },
    {
        "id": "sym-round-half-up", "label": "round_half_up()", "sublabel": "billing/rounding.py",
        "kind": "symbol", "file": "billing/rounding.py", "lines": "6-9", "x": 700, "y": 380,
        "summary": "Quantizes a number to two decimal places with ROUND_HALF_UP.",
        "why": "Deterministic money rounding shared by invoice and tax code.",
    },
    {
        "id": "sym-calculate-tax", "label": "calculate_tax()", "sublabel": "billing/tax.py",
        "kind": "symbol", "file": "billing/tax.py", "lines": "36-42", "x": 700, "y": 465,
        "summary": "Calculates tax for an amount using the regional rate and rounds half-up.",
        "why": "Returns Decimal zero for non-positive amounts; unknown regions raise TaxRuleError.",
    },
    {
        "id": "sym-rate-for-region", "label": "rate_for_region()", "sublabel": "billing/tax.py",
        "kind": "symbol", "file": "billing/tax.py", "lines": "28-33", "x": 700, "y": 550,
        "summary": "Looks up a two-letter region code in the static RATES table.",
        "why": "The only place region codes are normalised before tax calculation.",
    },
    {
        "id": "sym-build-monthly-report", "label": "build_monthly_report()", "sublabel": "billing/reporting.py",
        "kind": "symbol", "file": "billing/reporting.py", "lines": "29-48", "x": 700, "y": 640,
        "summary": "Queries invoices for a month, groups by region and returns totals with tax.",
        "why": "The report endpoint's handler; raises when no invoices exist for the month.",
    },
    {
        "id": "sym-stripe-webhook", "label": "stripe_webhook()", "sublabel": "billing/stripe_webhook.py",
        "kind": "symbol", "file": "billing/stripe_webhook.py", "lines": "51-59", "x": 700, "y": 740,
        "summary": "Verifies the Stripe signature, constructs the event and dispatches it.",
        "why": "HTTP entry point for Stripe; CSRF-exempt and POST-only.",
    },
    {
        "id": "pkg-billing", "label": "billing package", "sublabel": "billing/__init__.py",
        "kind": "package", "file": "billing/__init__.py", "lines": "", "x": 1000, "y": 110,
        "summary": "Python package grouping the invoice, tax, reporting, model, rounding and URL modules.",
        "why": "Shows how the server modules belong together and what they pull in.",
    },
    {
        "id": "unresolved-legacy-tax", "label": "legacy_tax_tables", "sublabel": "unresolved reference",
        "kind": "unresolved", "file": "billing/tax.py", "lines": "40", "x": 1000, "y": 430,
        "summary": "A global referenced by calculate_tax() that no module defines.",
        "why": "Kept visible as an unresolved link so a reviewer can decide whether it is dead code.",
    },
    {
        "id": "ext-stripe", "label": "stripe SDK", "sublabel": "external · PyPI",
        "kind": "external", "file": "", "lines": "", "x": 1000, "y": 680,
        "summary": "Third-party Stripe SDK used to construct verified webhook events.",
        "why": "External runtime dependency, pinned as stripe 11.2.0 in requirements.txt.",
    },
]

_BILLING_EDGE_DEFS = [
    # CONTAINS (17)
    ("pkg-billing", "file-invoice", "CONTAINS", "verified", "billing/__init__.py exports invoice helpers as part of the billing package."),
    ("pkg-billing", "file-tax", "CONTAINS", "verified", "billing/tax.py belongs to the billing package."),
    ("pkg-billing", "file-reporting", "CONTAINS", "verified", "billing/reporting.py belongs to the billing package."),
    ("pkg-billing", "file-stripe-webhook", "CONTAINS", "verified", "billing/stripe_webhook.py belongs to the billing package."),
    ("pkg-billing", "file-models", "CONTAINS", "verified", "billing/models.py belongs to the billing package."),
    ("pkg-billing", "file-rounding", "CONTAINS", "verified", "billing/rounding.py belongs to the billing package."),
    ("pkg-billing", "file-urls", "CONTAINS", "verified", "billing/urls.py belongs to the billing package."),
    ("file-invoice", "sym-invoice", "CONTAINS", "verified", "billing/invoice.py:13 defines class Invoice."),
    ("file-invoice", "sym-calculate-total", "CONTAINS", "verified", "billing/invoice.py:35 defines calculate_total()."),
    ("file-invoice", "sym-apply-discount", "CONTAINS", "verified", "billing/invoice.py:29 defines apply_discount()."),
    ("file-tax", "sym-calculate-tax", "CONTAINS", "verified", "billing/tax.py:36 defines calculate_tax()."),
    ("file-tax", "sym-rate-for-region", "CONTAINS", "verified", "billing/tax.py:28 defines rate_for_region()."),
    ("file-rounding", "sym-round-half-up", "CONTAINS", "verified", "billing/rounding.py:6 defines round_half_up()."),
    ("file-reporting", "sym-build-monthly-report", "CONTAINS", "verified", "billing/reporting.py:29 defines build_monthly_report()."),
    ("file-stripe-webhook", "sym-stripe-webhook", "CONTAINS", "verified", "billing/stripe_webhook.py:51 defines stripe_webhook()."),
    ("file-web-app", "entry-init-billing-page", "CONTAINS", "verified", "web/app.js:39 defines initBillingPage()."),
    ("file-web-api", "entry-save-invoice", "CONTAINS", "verified", "web/api.js:20 defines saveInvoice()."),
    # IMPORTS (14)
    ("file-invoice", "file-models", "IMPORTS", "verified", "billing/invoice.py:6 imports InvoiceRecord and LineItem from .models."),
    ("file-invoice", "file-rounding", "IMPORTS", "verified", "billing/invoice.py:7 imports round_half_up from .rounding."),
    ("file-invoice", "file-tax", "IMPORTS", "verified", "billing/invoice.py:8 imports calculate_tax from .tax."),
    ("file-tax", "file-rounding", "IMPORTS", "verified", "billing/tax.py:5 imports round_half_up from .rounding."),
    ("file-reporting", "file-invoice", "IMPORTS", "verified", "billing/reporting.py:10 imports calculate_total from .invoice."),
    ("file-reporting", "file-tax", "IMPORTS", "verified", "billing/reporting.py:11 imports calculate_tax from .tax."),
    ("file-stripe-webhook", "file-invoice", "IMPORTS", "verified", "billing/stripe_webhook.py:13 imports calculate_total from .invoice."),
    ("file-stripe-webhook", "file-models", "IMPORTS", "verified", "billing/stripe_webhook.py:14 imports InvoiceRecord from .models."),
    ("file-urls", "file-reporting", "IMPORTS", "verified", "billing/urls.py:5 imports the reporting module."),
    ("file-urls", "file-stripe-webhook", "IMPORTS", "verified", "billing/urls.py:5 imports the stripe_webhook module."),
    ("file-urls", "file-invoice", "IMPORTS", "verified", "billing/urls.py:6 imports calculate_total from .invoice."),
    ("file-web-app", "file-web-api", "IMPORTS", "verified", "web/app.js:3 imports fetchInvoice from ./api.js."),
    ("file-web-app", "file-web-cart", "IMPORTS", "verified", "web/app.js:4 imports recalculateCart and addLineItem from ./cart.js."),
    ("file-web-cart", "file-web-api", "IMPORTS", "verified", "web/cart.js:3 imports saveInvoice from ./api.js."),
    # DEFINES_ROUTE (3)
    ("file-urls", "route-invoice-create", "DEFINES_ROUTE", "verified", 'billing/urls.py:9 path("invoices/create/", calculate_total, name="invoice-create").'),
    ("file-urls", "route-monthly-report", "DEFINES_ROUTE", "verified", 'billing/urls.py:11 path("reports/monthly/", reporting.build_monthly_report, name="monthly-report").'),
    ("file-urls", "route-stripe-webhook", "DEFINES_ROUTE", "verified", 'billing/urls.py:12 path("webhooks/stripe/", stripe_webhook.stripe_webhook, name="stripe-webhook").'),
    # CALLS (13)
    ("route-invoice-create", "sym-calculate-total", "CALLS", "verified", "billing/urls.py:9 wires the route directly to calculate_total."),
    ("route-monthly-report", "sym-build-monthly-report", "CALLS", "verified", "billing/urls.py:11 wires the route to reporting.build_monthly_report."),
    ("route-stripe-webhook", "sym-stripe-webhook", "CALLS", "verified", "billing/urls.py:12 wires the route to stripe_webhook.stripe_webhook."),
    ("entry-save-invoice", "route-invoice-create", "CALLS", "inferred", "web/api.js:21 POSTs to /invoices/create/, matching the invoice-create route path."),
    ("sym-calculate-total", "sym-apply-discount", "CALLS", "verified", "billing/invoice.py:38 calls apply_discount() when a discount is set."),
    ("sym-calculate-total", "sym-calculate-tax", "CALLS", "verified", "billing/invoice.py:40 calls calculate_tax(subtotal, region)."),
    ("sym-calculate-total", "sym-round-half-up", "CALLS", "verified", "billing/invoice.py:41 calls round_half_up(total, 2)."),
    ("sym-calculate-tax", "sym-rate-for-region", "CALLS", "verified", "billing/tax.py:40 calls rate_for_region(region)."),
    ("sym-calculate-tax", "sym-round-half-up", "CALLS", "verified", "billing/tax.py:42 calls round_half_up(amount * rate, 2)."),
    ("sym-build-monthly-report", "sym-calculate-total", "CALLS", "verified", "billing/reporting.py:25 calls calculate_total(row['items'], row['region']) per row."),
    ("sym-build-monthly-report", "sym-calculate-tax", "CALLS", "verified", "billing/reporting.py:35 calls calculate_tax(sum(totals.values()))."),
    ("sym-stripe-webhook", "sym-calculate-total", "CALLS", "inferred", "Transitive call through dispatch_event() and handle_failed_payment() to recalculate the failed invoice."),
    ("sym-invoice", "sym-calculate-total", "CALLS", "verified", "billing/invoice.py:26 Invoice.total() calls calculate_total(self.lines)."),
    # DEPENDS_ON (7)
    ("file-stripe-webhook", "ext-stripe", "DEPENDS_ON", "verified", "billing/stripe_webhook.py:7 imports stripe; requirements.txt pins stripe 11.2.0."),
    ("sym-stripe-webhook", "ext-stripe", "DEPENDS_ON", "verified", "billing/stripe_webhook.py:57 calls stripe.Webhook.construct_event()."),
    ("pkg-billing", "ext-stripe", "DEPENDS_ON", "verified", "requirements.txt declares stripe as a runtime dependency of the service."),
    ("file-web-api", "route-invoice-create", "DEPENDS_ON", "verified", "web/api.js:21 saveInvoice() posts to /invoices/create/."),
    ("file-web-api", "route-monthly-report", "DEPENDS_ON", "inferred", "No direct caller for /reports/monthly/ exists in the snapshot; link inferred from matching route names."),
    ("entry-init-billing-page", "file-web-cart", "DEPENDS_ON", "verified", "web/app.js:4 imports recalculateCart from cart.js."),
    ("entry-init-billing-page", "file-web-api", "DEPENDS_ON", "verified", "web/app.js:3 imports fetchInvoice from api.js."),
    # REFERENCES (10)
    ("sym-calculate-tax", "unresolved-legacy-tax", "REFERENCES", "unresolved", "billing/tax.py:40 reads legacy_tax_tables, which no module in the snapshot defines."),
    ("file-reporting", "file-models", "REFERENCES", "verified", "billing/reporting.py:31 selects region and items from the invoices table."),
    ("sym-build-monthly-report", "file-models", "REFERENCES", "verified", "billing/reporting.py:31 queries the invoices table backed by InvoiceRecord."),
    ("file-urls", "pkg-billing", "REFERENCES", "verified", "billing/urls.py:4 imports relative modules from the billing package."),
    ("file-web-cart", "entry-save-invoice", "REFERENCES", "verified", "web/cart.js:3 imports saveInvoice from api.js, the module that defines it."),
    ("sym-invoice", "file-models", "REFERENCES", "verified", "billing/invoice.py:23 constructs LineItem from billing/models.py."),
    ("route-invoice-create", "file-invoice", "REFERENCES", "verified", "billing/urls.py:9 resolves calculate_total from billing/invoice.py."),
    ("route-monthly-report", "file-reporting", "REFERENCES", "verified", "billing/urls.py:11 resolves reporting.build_monthly_report from billing/reporting.py."),
    ("route-stripe-webhook", "file-stripe-webhook", "REFERENCES", "verified", "billing/urls.py:12 resolves stripe_webhook.stripe_webhook from billing/stripe_webhook.py."),
    ("file-stripe-webhook", "sym-calculate-total", "REFERENCES", "verified", "billing/stripe_webhook.py:39 handle_failed_payment() returns calculate_total(invoice.items)."),
]

assert len(_BILLING_NODES_RAW) == 26
assert len(_BILLING_EDGE_DEFS) == 64


def _edges_with_meta(node_list, edge_defs):
    nodes = {node["id"]: node for node in node_list}
    edges = []
    for index, (source, target, edge_type, verification, evidence) in enumerate(edge_defs):
        source_node = nodes[source]
        target_node = nodes[target]
        meta = EDGE_TYPE_META.get(edge_type, {
            "key": edge_type, "label": edge_type.title(), "verb": edge_type.lower().replace("_", " "),
        })
        edges.append({
            "id": f"e{index + 1}",
            "source": source,
            "target": target,
            "type": edge_type,
            "type_label": meta["label"],
            "verb": meta["verb"],
            "source_label": source_node["label"],
            "source_kind": source_node["kind"],
            "source_kind_label": NODE_KIND_LABELS[source_node["kind"]],
            "target_label": target_node["label"],
            "target_kind": target_node["kind"],
            "target_kind_label": NODE_KIND_LABELS[target_node["kind"]],
            "verification": verification,
            "verification_label": VERIFICATION_LABELS[verification],
            "verification_class": VERIFICATION_BADGE[verification],
            "evidence": evidence,
        })
    return edges


BILLING_NODES = [dict(node, kind_label=NODE_KIND_LABELS[node["kind"]]) for node in _BILLING_NODES_RAW]
BILLING_EDGES = _edges_with_meta(BILLING_NODES, _BILLING_EDGE_DEFS)

# --------------------------------------------------------------------------- #
# Mobile Gateway architecture graph (curated subset: 12 nodes, 14 edges)
# --------------------------------------------------------------------------- #

_MOBILE_NODES_RAW = [
    {
        "id": "m-file-store", "label": "sessionStore.ts", "sublabel": "web/src",
        "kind": "file", "file": "web/src/sessionStore.ts", "lines": "", "x": 130, "y": 130,
        "summary": "Client-side session store: loads sessions, starts new ones and notifies listeners.",
        "why": "Holds the browser's view of sessions; calls the API client for network work.",
    },
    {
        "id": "m-file-api-client", "label": "apiClient.ts", "sublabel": "web/src",
        "kind": "file", "file": "web/src/apiClient.ts", "lines": "", "x": 130, "y": 320,
        "summary": "Typed fetch wrapper for the gateway API.",
        "why": "The only browser module that knows the API base path and request headers.",
    },
    {
        "id": "m-file-graphql", "label": "session.graphql", "sublabel": "schema",
        "kind": "file", "file": "schema/session.graphql", "lines": "", "x": 130, "y": 500,
        "summary": "GraphQL schema for sessions, including the Query and Mutation types.",
        "why": "The contract between mobile clients and the gateway.",
    },
    {
        "id": "m-file-schema", "label": "Schema.kt", "sublabel": "gateway/graphql",
        "kind": "file", "file": "gateway/graphql/Schema.kt", "lines": "", "x": 450, "y": 120,
        "summary": "Kotlin resolver class bound to a SessionController.",
        "why": "Translates GraphQL fields into controller calls.",
    },
    {
        "id": "m-file-controller", "label": "SessionController.kt", "sublabel": "gateway/api",
        "kind": "file", "file": "gateway/api/SessionController.kt", "lines": "", "x": 450, "y": 310,
        "summary": "In-memory session controller plus the sessionRoutes helper.",
        "why": "Owns create, find and revoke operations for sessions.",
    },
    {
        "id": "m-file-session", "label": "Session.kt", "sublabel": "gateway/domain",
        "kind": "file", "file": "gateway/domain/Session.kt", "lines": "", "x": 450, "y": 500,
        "summary": "Domain enum SessionState and immutable data class Session.",
        "why": "Shared vocabulary for session state across the service.",
    },
    {
        "id": "m-sym-resolver", "label": "sessionResolver()", "sublabel": "Schema.kt",
        "kind": "symbol", "file": "gateway/graphql/Schema.kt", "lines": "6-9", "x": 780, "y": 90,
        "summary": "Returns a session id by delegating to SessionController.findSession().",
        "why": "Read path for the GraphQL query.",
    },
    {
        "id": "m-sym-create", "label": "createSession()", "sublabel": "SessionController.kt",
        "kind": "symbol", "file": "gateway/api/SessionController.kt", "lines": "10-15", "x": 780, "y": 260,
        "summary": "Creates an active session with a random UUID and stores it in memory.",
        "why": "Write path shared by sessionRoutes() and the GraphQL mutation.",
    },
    {
        "id": "m-sym-session", "label": "class Session", "sublabel": "Session.kt",
        "kind": "symbol", "file": "gateway/domain/Session.kt", "lines": "9-16", "x": 780, "y": 430,
        "summary": "Immutable session value with id, userId, state and createdAt.",
        "why": "Copied rather than mutated when state changes.",
    },
    {
        "id": "m-unresolved-auth", "label": "legacyAuthGuard", "sublabel": "unresolved reference",
        "kind": "unresolved", "file": "web/src/apiClient.ts", "lines": "", "x": 780, "y": 580,
        "summary": "A guard referenced by the API client that no analysed file defines.",
        "why": "Marked unresolved so the missing auth check can be reviewed.",
    },
    {
        "id": "m-ext-apollo", "label": "Apollo Client", "sublabel": "external · npm",
        "kind": "external", "file": "", "lines": "", "x": 1030, "y": 150,
        "summary": "GraphQL client declared in package.json.",
        "why": "External runtime dependency for GraphQL transport.",
    },
    {
        "id": "m-ext-ktor", "label": "Ktor", "sublabel": "external · Maven",
        "kind": "external", "file": "", "lines": "", "x": 1030, "y": 420,
        "summary": "Kotlin server framework used by GatewayApplication.",
        "why": "External runtime dependency pinned in build.gradle.kts.",
    },
]

_MOBILE_EDGE_DEFS = [
    ("m-file-schema", "m-file-graphql", "IMPORTS", "verified", "Schema.kt implements the types declared in session.graphql."),
    ("m-file-schema", "m-sym-resolver", "CONTAINS", "verified", "gateway/graphql/Schema.kt:6 defines sessionResolver()."),
    ("m-file-schema", "m-sym-session", "CONTAINS", "verified", "Schema.kt returns Session values defined in Session.kt."),
    ("m-file-controller", "m-file-session", "IMPORTS", "verified", "SessionController.kt:3-4 imports Session and SessionState."),
    ("m-file-controller", "m-sym-create", "CONTAINS", "verified", "gateway/api/SessionController.kt:10 defines createSession()."),
    ("m-file-session", "m-sym-session", "CONTAINS", "verified", "gateway/domain/Session.kt:9 defines data class Session."),
    ("m-sym-resolver", "m-sym-session", "REFERENCES", "verified", "sessionResolver() returns the id of a Session found by the controller."),
    ("m-sym-resolver", "m-sym-create", "CALLS", "verified", "createSessionResolver() calls controller.createSession()."),
    ("m-sym-create", "m-sym-session", "CALLS", "verified", "createSession() constructs a new Session()."),
    ("m-file-controller", "m-ext-ktor", "DEPENDS_ON", "verified", "gateway/Application.kt imports io.ktor.server.* for the routes."),
    ("m-file-store", "m-file-api-client", "IMPORTS", "verified", "web/src/sessionStore.ts:1 imports createSession and request from ./apiClient."),
    ("m-file-store", "m-file-graphql", "REFERENCES", "inferred", "sessionStore types mirror fields in session.graphql; no direct import exists."),
    ("m-file-api-client", "m-ext-apollo", "DEPENDS_ON", "verified", "package.json declares apollo-client 3.11.8 for web/src."),
    ("m-file-api-client", "m-unresolved-auth", "DEPENDS_ON", "unresolved", "web/src/apiClient.ts references legacyAuthGuard, which is not defined in Revision 1."),
]

assert len(_MOBILE_NODES_RAW) == 12
assert len(_MOBILE_EDGE_DEFS) == 14

MOBILE_NODES = [dict(node, kind_label=NODE_KIND_LABELS[node["kind"]]) for node in _MOBILE_NODES_RAW]
MOBILE_EDGES = _edges_with_meta(MOBILE_NODES, _MOBILE_EDGE_DEFS)

# --------------------------------------------------------------------------- #
# Dependencies and commits
# --------------------------------------------------------------------------- #

BILLING_DEPENDENCIES = [
    {"name": "django", "version": "5.1.4", "ecosystem": "pypi", "kind": "runtime", "status": "resolved", "used_by": "billing/models.py, billing/urls.py", "evidence": "Declared in requirements.txt and imported by models, urls and views.", "note": "Web framework used for models and URL routing."},
    {"name": "python-dateutil", "version": "2.9.0.post0", "ecosystem": "pypi", "kind": "runtime", "status": "resolved", "used_by": "billing/invoice.py, billing/reporting.py", "evidence": "requirements.txt pin; imported as dateutil in invoice.py and reporting.py.", "note": "Parses stored ISO dates and adds calendar months for reports."},
    {"name": "psycopg", "version": "3.2.3", "ecosystem": "pypi", "kind": "runtime", "status": "resolved", "used_by": "billing/reporting.py", "evidence": "requirements.txt pin; imported at billing/reporting.py:5.", "note": "Postgres driver used by the monthly report query."},
    {"name": "stripe", "version": "11.2.0", "ecosystem": "pypi", "kind": "runtime", "status": "resolved", "used_by": "billing/stripe_webhook.py", "evidence": "requirements.txt pin; imported at billing/stripe_webhook.py:7.", "note": "Verifies and constructs Stripe webhook events."},
    {"name": "django-storages", "version": "1.14.4", "ecosystem": "pypi", "kind": "runtime", "status": "resolved", "used_by": "requirements.txt", "evidence": "Declared in requirements.txt; no direct import found in the analysed Python files.", "note": "Storage backend declared for deployment; not referenced directly yet."},
    {"name": "gunicorn", "version": "23.0.0", "ecosystem": "pypi", "kind": "runtime", "status": "resolved", "used_by": "requirements.txt", "evidence": "Declared in requirements.txt as the production WSGI server.", "note": "Deployment server; not imported by application code."},
    {"name": "whitenoise", "version": "6.7.0", "ecosystem": "pypi", "kind": "runtime", "status": "resolved", "used_by": "requirements.txt", "evidence": "Declared in requirements.txt for static file serving.", "note": "Serves static assets in production."},
    {"name": "pytest", "version": "8.3.3", "ecosystem": "pypi", "kind": "dev", "status": "resolved", "used_by": "requirements-dev.txt", "evidence": "Declared in requirements-dev.txt.", "note": "Test runner for the billing service."},
    {"name": "pytest-django", "version": "4.9.0", "ecosystem": "pypi", "kind": "dev", "status": "resolved", "used_by": "requirements-dev.txt", "evidence": "Declared in requirements-dev.txt.", "note": "Django fixtures and database helpers for pytest."},
    {"name": "ruff", "version": "0.7.1", "ecosystem": "pypi", "kind": "dev", "status": "resolved", "used_by": "requirements-dev.txt", "evidence": "Declared in requirements-dev.txt.", "note": "Linter and formatter."},
    {"name": "mypy", "version": "1.11.2", "ecosystem": "pypi", "kind": "dev", "status": "resolved", "used_by": "requirements-dev.txt", "evidence": "Declared in requirements-dev.txt.", "note": "Static type checker."},
    {"name": "coverage", "version": "7.6.1", "ecosystem": "pypi", "kind": "dev", "status": "resolved", "used_by": "requirements-dev.txt", "evidence": "Declared in requirements-dev.txt.", "note": "Line coverage measurement."},
    {"name": "legacy-billing-sdk", "version": "Not declared", "ecosystem": "pypi", "kind": "runtime", "status": "unresolved", "used_by": "billing/tax.py", "evidence": "Referenced through legacy_tax_tables in billing/tax.py but missing from requirements.txt.", "note": "Unresolved dependency retained for review; likely leftover from an older tax package."},
    {"name": "@acme/design-tokens", "version": "Not declared", "ecosystem": "npm", "kind": "runtime", "status": "unresolved", "used_by": "web/app.js", "evidence": "Theme token import mentioned in web comments but no package.json entry or installed module was found.", "note": "Unresolved client-side styling dependency; the client falls back to inline classes."},
]

MOBILE_DEPENDENCIES = [
    {"name": "ktor-server-core", "version": "2.3.12", "ecosystem": "maven", "kind": "runtime", "status": "resolved", "used_by": "gateway/Application.kt", "evidence": "build.gradle.kts declares io.ktor:ktor-server-core:2.3.12.", "note": "Core Ktor server APIs used to define modules and routes."},
    {"name": "ktor-server-netty", "version": "2.3.12", "ecosystem": "maven", "kind": "runtime", "status": "resolved", "used_by": "gateway/Application.kt", "evidence": "build.gradle.kts declares the Netty engine; imported at Application.kt:5.", "note": "Embedded server engine."},
    {"name": "kotlinx-coroutines-core", "version": "1.9.0", "ecosystem": "maven", "kind": "runtime", "status": "resolved", "used_by": "gateway/api/SessionController.kt", "evidence": "build.gradle.kts declares kotlinx-coroutines-core for suspendable handlers.", "note": "Coroutine runtime for asynchronous route handlers."},
    {"name": "apollo-client", "version": "3.11.8", "ecosystem": "npm", "kind": "runtime", "status": "resolved", "used_by": "web/src/apiClient.ts", "evidence": "package.json declares @apollo/client 3.11.8.", "note": "GraphQL client used by the web client transport."},
    {"name": "typescript", "version": "5.6.3", "ecosystem": "npm", "kind": "dev", "status": "resolved", "used_by": "package.json", "evidence": "package.json declares typescript as a devDependency.", "note": "Type checker for web/src."},
    {"name": "legacy-auth-sdk", "version": "Not declared", "ecosystem": "maven", "kind": "runtime", "status": "unresolved", "used_by": "web/src/apiClient.ts", "evidence": "legacyAuthGuard is referenced by apiClient.ts but no dependency or definition exists in Revision 1.", "note": "Unresolved dependency kept for review."},
]

BILLING_COMMITS = [
    {"sha": "a3f9c21e", "subject": "Apply tax per line item instead of invoice total", "author": "Maya Iyer", "when": "2 hours ago", "files_changed": 3, "insertions": 48, "deletions": 19, "message": "Move tax calculation into the line assembly path so mixed-rate invoices are correct. calculate_total now passes each discounted item through calculate_tax."},
    {"sha": "7c41b0d8", "subject": "Add Stripe webhook handler for failed payments", "author": "Arjun Nair", "when": "Yesterday", "files_changed": 4, "insertions": 126, "deletions": 3, "message": "Verify the Stripe signature, construct the event and dispatch invoice.payment_failed to handle_failed_payment(). Register the route in billing/urls.py."},
    {"sha": "e82d5f04", "subject": "Extract invoice rounding into a helper", "author": "Maya Iyer", "when": "2 days ago", "files_changed": 3, "insertions": 29, "deletions": 14, "message": "Replace ad-hoc rounding with round_half_up() in billing/rounding.py so invoice and tax use the same Decimal quantize rule."},
    {"sha": "1b6a9c73", "subject": "Document tax rules for regional invoices", "author": "Lena Fischer", "when": "3 days ago", "files_changed": 1, "insertions": 34, "deletions": 0, "message": "Expand the README with the module overview and explain that tax rates are keyed by two-letter region codes."},
    {"sha": "d05e7a19", "subject": "Initial billing module and report renderer", "author": "Arjun Nair", "when": "Last week", "files_changed": 9, "insertions": 612, "deletions": 0, "message": "Create the billing package, invoice draft object, tax table and the first monthly report builder for the billing service."},
    {"sha": "9f2c4b61", "subject": "Group monthly report totals by region", "author": "Lena Fischer", "when": "8 days ago", "files_changed": 2, "insertions": 41, "deletions": 12, "message": "summarise_invoices() now groups rows by region before totalling them, which keeps the report sections aligned with the tax table."},
    {"sha": "4a7e0c35", "subject": "Show currency symbol in report totals", "author": "Maya Iyer", "when": "9 days ago", "files_changed": 1, "insertions": 18, "deletions": 5, "message": "Add format_currency() with GBP, EUR and USD symbols for report totals."},
    {"sha": "c61d9e28", "subject": "Add client-side filter for invoice statuses", "author": "Priya Menon", "when": "11 days ago", "files_changed": 2, "insertions": 63, "deletions": 8, "message": "Bind the status select on the invoice screen and dispatch a billing:filter CustomEvent when the value changes."},
    {"sha": "b83f2a70", "subject": "Handle failed payments in webhook dispatch", "author": "Arjun Nair", "when": "12 days ago", "files_changed": 1, "insertions": 22, "deletions": 4, "message": "dispatch_event() routes invoice.payment_failed to handle_failed_payment(), which marks the record failed and recalculates the total."},
    {"sha": "2e5b7c94", "subject": "Guard unknown tax regions with TaxRuleError", "author": "Lena Fischer", "when": "14 days ago", "files_changed": 2, "insertions": 31, "deletions": 6, "message": "rate_for_region() raises TaxRuleError for codes outside the RATES table instead of silently falling back to the default rate."},
    {"sha": "f19a0d6c", "subject": "Round tax and invoice totals with Decimal", "author": "Maya Iyer", "when": "15 days ago", "files_changed": 2, "insertions": 44, "deletions": 27, "message": "Switch monetary calculations to Decimal and ROUND_HALF_UP to avoid binary floating-point drift in totals."},
    {"sha": "8d3c2f47", "subject": "Wire invoice create route to calculate_total", "author": "Arjun Nair", "when": "16 days ago", "files_changed": 2, "insertions": 24, "deletions": 2, "message": "Expose invoices/create/ in billing/urls.py and point it at calculate_total for the billing API."},
    {"sha": "6c0a1b52", "subject": "Add cart helpers for adding and removing lines", "author": "Priya Menon", "when": "18 days ago", "files_changed": 1, "insertions": 38, "deletions": 0, "message": "Create web/cart.js with addLineItem(), removeLineItem() and a display-only tax estimate."},
    {"sha": "71f4e8b9", "subject": "Fetch invoice JSON through a single API helper", "author": "Priya Menon", "when": "19 days ago", "files_changed": 1, "insertions": 27, "deletions": 0, "message": "Add web/api.js with request(), fetchInvoice() and saveInvoice() wrappers around fetch."},
    {"sha": "3b9d5c06", "subject": "Add Customer and InvoiceRecord models", "author": "Arjun Nair", "when": "21 days ago", "files_changed": 2, "insertions": 52, "deletions": 0, "message": "Introduce Django models for billing contacts and persisted invoice headers, storing line items in a JSON field."},
    {"sha": "e04f7a83", "subject": "Capture Stripe signature verification helper", "author": "Arjun Nair", "when": "22 days ago", "files_changed": 1, "insertions": 33, "deletions": 0, "message": "Add verify_signature() using HMAC-SHA256 and a constant-time compare before receiving live webhook deliveries."},
    {"sha": "5d2e9c41", "subject": "Pin parser and embedding dependencies", "author": "Lena Fischer", "when": "3 weeks ago", "files_changed": 2, "insertions": 26, "deletions": 1, "message": "Lock runtime and development requirements for the billing service."},
    {"sha": "a07b3d19", "subject": "Bootstrap billing project README and layout", "author": "Maya Iyer", "when": "3 weeks ago", "files_changed": 2, "insertions": 41, "deletions": 0, "message": "Add the README orientation notes and create the billing and web package folders."},
]

# --------------------------------------------------------------------------- #
# Payload builders
# --------------------------------------------------------------------------- #


def _explorer_file_payload(file_data: dict) -> dict:
    return {
        "id": file_data["path"],
        "path": file_data["path"],
        "name": file_data["name"],
        "dir": file_data["dir"],
        "language": file_data["language"],
        "lang": file_data["lang"],
        "langClass": file_data["lang_class"],
        "kind": file_data["kind"],
        "kindLabel": file_data["kind_label"],
        "size": file_data["size"],
        "lineCount": file_data["line_count"],
        "parseStatus": file_data["parse_status"],
        "parseLabel": file_data["parse_label"],
        "parseClass": file_data["parse_class"],
        "summary": file_data["summary"],
        "explainPoints": list(file_data["explain_points"]),
        "lines": list(file_data["lines"]),
        "symbols": [
            {
                "name": symbol["name"],
                "kindLabel": symbol["kind_label"],
                "start": symbol["start"],
                "end": symbol["end"],
                "signature": symbol["signature"],
                "doc": symbol["doc"],
            }
            for symbol in file_data["symbols"]
        ],
    }


def _tree_context(files: list[dict]) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for file_data in files:
        groups.setdefault(file_data["dir"], []).append(file_data)
    ordered = sorted([key for key in groups if key], key=str.lower)
    if "" in groups:
        ordered.append("")
    tree = []
    for directory in ordered:
        rows = []
        for file_data in sorted(groups[directory], key=lambda item: item["path"].lower()):
            search = " ".join(
                [file_data["path"], file_data["language"], file_data["kind_label"]]
                + [symbol["name"] for symbol in file_data["symbols"]]
            ).lower()
            rows.append({
                "path": file_data["path"],
                "name": file_data["name"],
                "lang": file_data["lang"],
                "lang_class": file_data["lang_class"],
                "line_count": file_data["line_count"],
                "symbol_count": len(file_data["symbols"]),
                "search": search,
            })
        tree.append({
            "key": directory or "root",
            "label": f"{directory}/" if directory else "Repository root",
            "files": rows,
        })
    return tree


def explorer_context(sample_id: str, urls: dict) -> dict:
    if sample_id == "design-notes":
        return {"state": "draft", "payload": None}
    if sample_id == "billing-service":
        files = BILLING_FILES
        totals = SNAPSHOT_TOTALS["billing-service"]
        state = "ready"
        live_notice = None
        curated_note = None
        revision_label = totals["revision"]
        default_path = "billing/invoice.py"
    else:
        files = MOBILE_FILES
        totals = SNAPSHOT_TOTALS["mobile-gateway"]
        state = "processing"
        live_notice = MOBILE_LIVE_NOTICE
        curated_note = (
            f"Showing {len(files)} of {totals['files']} files and "
            f"{sum(len(item['symbols']) for item in files)} of {totals['symbols']} symbols "
            "from Revision 1."
        )
        revision_label = "Revision 1 live · Revision 2 building (64%)"
        default_path = "gateway/api/SessionController.kt"

    payload_files = [_explorer_file_payload(item) for item in files]
    default_file = next(item for item in files if item["path"] == default_path)
    return {
        "state": state,
        "revision_label": revision_label,
        "file_total": totals["files"],
        "symbol_total": totals["symbols"],
        "curated": state == "processing",
        "curated_note": curated_note,
        "live_notice": live_notice,
        "tree": _tree_context(files),
        "default_file": default_file,
        "payload": {"defaultFile": default_path, "files": payload_files},
    }


def _dependency_rows(dependencies: list[dict]) -> list[dict]:
    rows = []
    for item in dependencies:
        rows.append({
            "name": item["name"],
            "version": item["version"],
            "ecosystem": item["ecosystem"],
            "ecosystem_label": DEPENDENCY_ECOSYSTEMS.get(item["ecosystem"], item["ecosystem"].title()),
            "kind": item["kind"],
            "kind_label": DEPENDENCY_KINDS.get(item["kind"], item["kind"].title()),
            "status": item["status"],
            "status_label": DEPENDENCY_STATUSES.get(item["status"], item["status"].title()),
            "status_class": "ok" if item["status"] == "resolved" else "warn",
            "used_by": item["used_by"],
            "evidence": item["evidence"],
            "note": item["note"],
        })
    return rows


def _commit_rows(commits: list[dict]) -> list[dict]:
    rows = []
    for item in commits:
        rows.append(dict(item))
    return rows


def _symbol_rows(files: list[dict]) -> list[dict]:
    rows = []
    for file_data in files:
        for symbol in file_data["symbols"]:
            rows.append({
                "name": symbol["name"],
                "qualified_name": symbol["qualified_name"],
                "kind": symbol["kind"],
                "kind_label": symbol["kind_label"],
                "file_path": symbol["file_path"],
                "start": symbol["start"],
                "end": symbol["end"],
                "line_range": f"{symbol['start']}–{symbol['end']}",
                "signature": symbol["signature"],
                "doc": symbol["doc"],
            })
    return rows


def _file_rows(files: list[dict]) -> list[dict]:
    rows = []
    for file_data in files:
        rows.append({
            "path": file_data["path"],
            "name": file_data["name"],
            "dir": file_data["dir"],
            "language": file_data["language"],
            "lang": file_data["lang"],
            "lang_class": file_data["lang_class"],
            "kind": file_data["kind"],
            "kind_label": file_data["kind_label"],
            "line_count": file_data["line_count"],
            "size": file_data["size"],
            "parse_status": file_data["parse_status"],
            "parse_label": file_data["parse_label"],
            "parse_class": file_data["parse_class"],
            "symbol_count": len(file_data["symbols"]),
            "summary": file_data["summary"],
            "explain_points": list(file_data["explain_points"]),
        })
    return rows


def _twin_payload(files, symbols, edges, dependencies, commits, explorer_url, architecture_url) -> dict:
    file_rows = _file_rows(files)
    return {
        "explorerUrl": explorer_url,
        "architectureUrl": architecture_url,
        "files": [
            {
                "path": item["path"], "name": item["name"], "language": item["language"],
                "kindLabel": item["kind_label"], "lineCount": item["line_count"],
                "size": item["size"], "parseLabel": item["parse_label"],
                "parseClass": item["parse_class"], "symbolCount": item["symbol_count"],
                "summary": item["summary"], "explainPoints": item["explain_points"],
                "explorerHref": f"{explorer_url}?file={item['path']}",
            }
            for item in file_rows
        ],
        "symbols": [
            {
                "name": item["name"], "qualifiedName": item["qualified_name"],
                "kind": item["kind"], "kindLabel": item["kind_label"],
                "filePath": item["file_path"], "lineRange": item["line_range"],
                "signature": item["signature"], "doc": item["doc"],
                "explorerHref": f"{explorer_url}?file={item['file_path']}&lines={item['start']}-{item['end']}",
            }
            for item in symbols
        ],
        "edges": [
            {
                "source": item["source"], "sourceLabel": item["source_label"],
                "sourceKindLabel": item["source_kind_label"], "target": item["target"],
                "targetLabel": item["target_label"], "targetKindLabel": item["target_kind_label"],
                "type": item["type"], "typeLabel": item["type_label"],
                "verb": item["verb"], "verification": item["verification"],
                "verificationLabel": item["verification_label"],
                "verificationClass": item["verification_class"],
                "evidence": item["evidence"],
            }
            for item in edges
        ],
        "dependencies": [
            {
                "name": item["name"], "version": item["version"],
                "ecosystem": item["ecosystem"], "ecosystemLabel": item["ecosystem_label"],
                "kind": item["kind"], "kindLabel": item["kind_label"],
                "status": item["status"], "statusLabel": item["status_label"],
                "statusClass": item["status_class"], "usedBy": item["used_by"],
                "evidence": item["evidence"], "note": item["note"],
            }
            for item in dependencies
        ],
        "commits": [
            {
                "sha": item["sha"], "subject": item["subject"], "author": item["author"],
                "when": item["when"], "filesChanged": item["files_changed"],
                "insertions": item["insertions"], "deletions": item["deletions"],
                "message": item["message"],
            }
            for item in commits
        ],
    }


def _filter_options(pairs: list[tuple[str, str]], all_label: str) -> list[dict]:
    options = [{"value": "all", "label": all_label}]
    seen = set()
    for value, label in pairs:
        if value in seen:
            continue
        seen.add(value)
        options.append({"value": value, "label": label})
    return options


def _build_tabs(files, symbols, edges, dependencies, commits, totals, payload, labels) -> list[dict]:
    """labels carries human copy and optional subset notes for one snapshot."""
    file_rows = []
    for index, item in enumerate(_file_rows(files)):
        file_rows.append({
            "ref": f"files:{index}",
            "filter": item["lang_class"],
            "search": " ".join([item["path"], item["language"], item["kind_label"], item["parse_label"], item["summary"]]).lower(),
            "path": item["path"], "language": item["language"], "lang_class": item["lang_class"],
            "kind_label": item["kind_label"], "line_count": item["line_count"],
            "size": item["size"], "parse_label": item["parse_label"],
            "parse_class": item["parse_class"], "symbol_count": item["symbol_count"],
        })

    symbol_rows = []
    for index, item in enumerate(symbols):
        symbol_rows.append({
            "ref": f"symbols:{index}",
            "filter": item["kind"],
            "search": " ".join([item["name"], item["qualified_name"], item["kind_label"], item["file_path"], item["signature"], item["doc"]]).lower(),
            "name": item["name"], "qualified_name": item["qualified_name"],
            "kind_label": item["kind_label"], "file_path": item["file_path"],
            "line_range": item["line_range"], "doc": item["doc"],
        })

    edge_rows = []
    for index, item in enumerate(edges):
        edge_rows.append({
            "ref": f"edges:{index}",
            "filter": item["type"],
            "search": " ".join([item["source_label"], item["type_label"], item["target_label"], item["verification_label"], item["evidence"]]).lower(),
            "source_label": item["source_label"], "source_kind_label": item["source_kind_label"],
            "type_label": item["type_label"], "target_label": item["target_label"],
            "target_kind_label": item["target_kind_label"],
            "verification_label": item["verification_label"],
            "verification_class": item["verification_class"],
            "evidence": item["evidence"], "evidence_short": item["evidence"][:96],
        })

    dependency_rows = []
    for index, item in enumerate(dependencies):
        dependency_rows.append({
            "ref": f"dependencies:{index}",
            "filter": item["ecosystem"],
            "search": " ".join([item["name"], item["version"], item["ecosystem_label"], item["kind_label"], item["status_label"], item["used_by"]]).lower(),
            "name": item["name"], "version": item["version"],
            "ecosystem_label": item["ecosystem_label"], "kind_label": item["kind_label"],
            "status_label": item["status_label"], "status_class": item["status_class"],
            "used_by": item["used_by"],
        })

    commit_rows = []
    for index, item in enumerate(commits):
        changes = f"{item['files_changed']} file{'s' if item['files_changed'] != 1 else ''} · +{item['insertions']} −{item['deletions']}"
        commit_rows.append({
            "ref": f"commits:{index}",
            "filter": "all",
            "search": " ".join([item["sha"], item["subject"], item["author"], item["when"]]).lower(),
            "sha": item["sha"], "subject": item["subject"], "author": item["author"],
            "when": item["when"], "changes": changes,
        })

    file_filter_labels = {item["lang_class"]: item["language"] for item in _file_rows(files)}
    tabs = [
        {
            "key": "files", "label": "Files", "count": totals["files"], "rows": file_rows,
            "subset_note": labels.get("files"),
            "search_placeholder": "Search files by path, language or summary",
            "filters": _filter_options([(row["lang_class"], file_filter_labels[row["lang_class"]]) for row in file_rows], "All languages"),
            "empty_title": "No files match this search",
            "empty_text": "Try a different file name, language or clear the filters.",
        },
        {
            "key": "symbols", "label": "Symbols", "count": totals["symbols"], "rows": symbol_rows,
            "subset_note": labels.get("symbols"),
            "search_placeholder": "Search symbols by name, file or description",
            "filters": _filter_options([(row["filter"], row["kind_label"]) for row in symbol_rows], "All symbol kinds"),
            "empty_title": "No symbols match this search",
            "empty_text": "Try a symbol name, kind or file path and clear the filters.",
        },
        {
            "key": "edges", "label": "Relationships", "count": totals["edges"], "rows": edge_rows,
            "subset_note": labels.get("edges"),
            "search_placeholder": "Search relationships by source, target or evidence",
            "filters": _filter_options([(row["filter"], row["type_label"]) for row in edge_rows], "All relationship types"),
            "empty_title": "No relationships match this search",
            "empty_text": "Try a node name, relationship type or evidence text.",
        },
        {
            "key": "dependencies", "label": "Dependencies", "count": totals["dependencies"], "rows": dependency_rows,
            "subset_note": labels.get("dependencies"),
            "search_placeholder": "Search dependencies by package, version or file",
            "filters": _filter_options([(row["filter"], row["ecosystem_label"]) for row in dependency_rows], "All ecosystems"),
            "empty_title": "No dependencies match this search",
            "empty_text": "Try a package name, ecosystem or source file.",
        },
        {
            "key": "commits", "label": "Commits", "count": totals["commits"], "rows": commit_rows,
            "subset_note": labels.get("commits"),
            "search_placeholder": "Search commits by message, author or SHA",
            "filters": [],
            "empty_title": "No commits match this search",
            "empty_text": "Try a different subject, author or SHA.",
            "no_data_title": "No git history captured",
            "no_data_text": "This project was uploaded as a folder, so commits are not available. Revision 2 will not add them.",
        },
    ]
    for tab in tabs:
        tab["active"] = False
    tabs[0]["active"] = True
    for tab in tabs:
        tab["has_rows"] = bool(tab["rows"])
    return tabs


def twin_context(sample_id: str, urls: dict) -> dict:
    if sample_id == "design-notes":
        return {"state": "draft", "payload": None, "tabs": []}
    if sample_id == "billing-service":
        files = BILLING_FILES
        symbols = _symbol_rows(files)
        edges = BILLING_EDGES
        dependencies = _dependency_rows(BILLING_DEPENDENCIES)
        commits = _commit_rows(BILLING_COMMITS)
        totals = SNAPSHOT_TOTALS["billing-service"]
        state = "ready"
        live_notice = None
        revision_label = "Revision 3"
        labels = {}
        curated_note = None
    else:
        files = MOBILE_FILES
        symbols = _symbol_rows(files)
        edges = MOBILE_EDGES
        dependencies = _dependency_rows(MOBILE_DEPENDENCIES)
        commits = []
        totals = SNAPSHOT_TOTALS["mobile-gateway"]
        state = "processing"
        live_notice = MOBILE_LIVE_NOTICE
        revision_label = "Revision 1 live · Revision 2 building (64%)"
        labels = {
            "files": f"Showing {len(files)} of {totals['files']} files from Revision 1. Revision 2 is building (64%).",
            "symbols": f"Showing {len(symbols)} of {totals['symbols']} symbols from Revision 1. Revision 2 is building (64%).",
            "edges": f"Showing {len(edges)} of {totals['edges']} relationships from Revision 1. Revision 2 is building (64%).",
            "dependencies": f"Showing {len(dependencies)} of {totals['dependencies']} dependencies from Revision 1. Revision 2 is building (64%).",
            "commits": None,
        }
        curated_note = "Revision 1 snapshot: 8 of 44 files, 14 of 190 symbols, 14 of 270 relationships and 6 of 12 dependencies."

    payload = _twin_payload(files, symbols, edges, dependencies, commits, urls["explorer"], urls["architecture"])
    tabs = _build_tabs(files, symbols, edges, dependencies, commits, totals, payload, labels)
    return {
        "state": state,
        "revision_label": revision_label,
        "live_notice": live_notice,
        "curated_note": curated_note,
        "tabs": tabs,
        "payload": payload,
        "totals": totals,
    }


def _architecture_payload(nodes, edges, totals, explorer_url, curated_note) -> dict:
    degree = {node["id"]: 0 for node in nodes}
    for edge in edges:
        degree[edge["source"]] = degree.get(edge["source"], 0) + 1
        degree[edge["target"]] = degree.get(edge["target"], 0) + 1
    kind_counts: dict[str, int] = {}
    for node in nodes:
        kind_counts[node["kind"]] = kind_counts.get(node["kind"], 0) + 1
    edge_type_counts: dict[str, int] = {}
    for edge in edges:
        edge_type_counts[edge["type"]] = edge_type_counts.get(edge["type"], 0) + 1
    verification_counts: dict[str, int] = {}
    for edge in edges:
        verification_counts[edge["verification"]] = verification_counts.get(edge["verification"], 0) + 1

    node_payload = []
    for node in nodes:
        node_payload.append({
            "id": node["id"], "label": node["label"], "sublabel": node["sublabel"],
            "kind": node["kind"], "kindLabel": node["kind_label"],
            "file": node["file"], "lines": node["lines"],
            "x": node["x"], "y": node["y"], "degree": degree.get(node["id"], 0),
            "summary": node["summary"], "why": node["why"],
        })
    edge_payload = []
    for edge in edges:
        edge_payload.append({
            "id": edge["id"], "source": edge["source"], "target": edge["target"],
            "type": edge["type"], "typeLabel": edge["type_label"], "verb": edge["verb"],
            "sourceLabel": edge["source_label"], "sourceKindLabel": edge["source_kind_label"],
            "targetLabel": edge["target_label"], "targetKindLabel": edge["target_kind_label"],
            "verification": edge["verification"],
            "verificationLabel": edge["verification_label"],
            "verificationClass": edge["verification_class"],
            "evidence": edge["evidence"],
        })

    return {
        "state": "ready",
        "viewBox": "0 0 1160 920" if len(nodes) > 14 else "0 0 1120 660",
        "nodes": node_payload,
        "edges": edge_payload,
        "nodeKinds": [
            {"key": kind, "label": NODE_KIND_LABELS[kind], "count": kind_counts[kind]}
            for kind in NODE_KIND_ORDER if kind in kind_counts
        ],
        "edgeTypes": [
            {"key": item["key"], "label": item["label"], "count": edge_type_counts[item["key"]]}
            for item in EDGE_TYPES if edge_type_counts.get(item["key"])
        ],
        "verification": [
            {
                "key": key, "label": VERIFICATION_LABELS[key],
                "count": verification_counts[key], "note": VERIFICATION_NOTES[key],
            }
            for key in VERIFICATION_ORDER if verification_counts.get(key)
        ],
        "totals": {
            "nodes": totals["nodes"], "edges": totals["edges"],
            "shownNodes": len(nodes), "shownEdges": len(edges),
        },
        "curatedNote": curated_note,
        "explorerUrl": explorer_url,
        "twinUrl": "",
    }


def architecture_context(sample_id: str, urls: dict) -> dict:
    if sample_id == "design-notes":
        return {"state": "draft", "payload": None}
    if sample_id == "billing-service":
        nodes, edges = BILLING_NODES, BILLING_EDGES
        totals = SNAPSHOT_TOTALS["billing-service"]
        state = "ready"
        live_notice = None
        curated_note = None
        revision_label = "Revision 3"
    else:
        nodes, edges = MOBILE_NODES, MOBILE_EDGES
        totals = SNAPSHOT_TOTALS["mobile-gateway"]
        state = "processing"
        live_notice = MOBILE_LIVE_NOTICE
        curated_note = (
            "Revision 1 snapshot: 12 of 134 nodes and 14 of 270 relationships. "
            "Revision 2 is building (64%)."
        )
        revision_label = "Revision 1 live · Revision 2 building (64%)"

    payload = _architecture_payload(nodes, edges, totals, urls["explorer"], curated_note)
    payload["twinUrl"] = urls["twin"]
    payload["view"] = "billing" if sample_id == "billing-service" else "mobile"

    degree_by_id = {item["id"]: item["degree"] for item in payload["nodes"]}
    edge_rows = []
    for index, edge in enumerate(edges):
        edge_rows.append(dict(edge, index=index))

    mobile_cards = []
    if state == "processing":
        for node in nodes:
            mobile_cards.append({
                "id": node["id"], "label": node["label"], "sublabel": node["sublabel"],
                "kind": node["kind"], "kind_label": node["kind_label"],
                "summary": node["summary"],
                "degree": degree_by_id.get(node["id"], 0),
            })
    return {
        "state": state,
        "revision_label": revision_label,
        "live_notice": live_notice,
        "curated_note": curated_note,
        "payload": payload,
        "nodes": payload["nodes"],
        "edge_rows": edge_rows,
        "verification_notes": VERIFICATION_NOTES,
        "mobile_cards": mobile_cards,
    }
