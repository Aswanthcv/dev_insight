"""Phase 4 sample data: Documentation, Change impact, Ask repository and Memory.

Everything in this module is illustrative content for the UI preview. It never
imports Django models, touches the database or reads a real project. Citation
line ranges are validated against the Phase 3 sample file sets when the
contexts are assembled (see ``phase4_model``), so every citation in these
screens points at a real line in the sample source.

Inline citation markers use ``[[n]]`` inside document paragraphs, bullets and
chat answers. The model resolves each marker against the ``citations`` list on
the same document or message.
"""
from __future__ import annotations


def _cite(n, file, lines, symbol, claim):
    return {
        "n": n,
        "file": file,
        "lines": lines,
        "symbol": symbol,
        "claim": claim,
    }


# --------------------------------------------------------------------------- #
# Documentation library
# --------------------------------------------------------------------------- #

BILLING_DOCS = [
    {
        "id": "doc-billing-overview",
        "title": "Billing Service overview",
        "scope": "project",
        "scope_label": "Project",
        "target": "billing-service",
        "target_label": "Whole project",
        "status": "ready",
        "status_label": "Ready",
        "deterministic": True,
        "updated": "Today, 09:14",
        "revision": "Revision 3",
        "summary": (
            "How invoices, regional tax, payment events and the browser client fit "
            "together in Revision 3, with sources for every claim."
        ),
        "citations": [
            _cite(1, "billing/invoice.py", "35-41", "calculate_total",
                  "Applies an optional discount, sums line amounts, adds regional tax and rounds half-up."),
            _cite(2, "billing/invoice.py", "29-32", "apply_discount",
                  "Scales each line price by (100 - percent) / 100 before tax."),
            _cite(3, "billing/tax.py", "36-42", "calculate_tax",
                  "Looks up the regional rate and rounds the tax to two decimal places."),
            _cite(4, "billing/rounding.py", "6-9", "round_half_up",
                  "Quantises a value to two decimal places with Decimal ROUND_HALF_UP."),
            _cite(5, "billing/stripe_webhook.py", "34-39", "handle_failed_payment",
                  "Marks an invoice payment_failed and recomputes its outstanding total."),
            _cite(6, "billing/reporting.py", "29-41", "build_monthly_report",
                  "Queries invoices for the month, then sums regional totals through summarise_invoices()."),
            _cite(7, "web/cart.js", "7-10", "recalculateCart",
                  "Estimates the cart total in the browser with its own TAX_RATE of 0.2."),
            _cite(8, "web/api.js", "20-25", "saveInvoice",
                  "POSTs the draft invoice payload to /invoices/create/."),
            _cite(9, "billing/urls.py", "8-12", "urlpatterns",
                  "Maps the create, summary, monthly-report and Stripe webhook routes."),
        ],
        "blocks": [
            {
                "id": "overview",
                "heading": "Overview",
                "paragraphs": [
                    "Billing Service is a compact Django service that builds invoice drafts, prices them with regional tax and produces a monthly report. Revision 3 indexes 12 files and 36 symbols.",
                    "The HTTP surface is declared in billing/urls.py [[9]] and the pricing core lives in billing/invoice.py [[1]]. Everything else in the snapshot either feeds that core or consumes its totals.",
                ],
                "bullets": [
                    "Payment failures arrive through the Stripe webhook and recompute the outstanding total [[5]].",
                    "Monthly reports aggregate invoices by region and add tax to the combined subtotal [[6]].",
                    "The browser client posts drafts to the API and keeps a local estimate while editing [[7]] [[8]].",
                ],
            },
            {
                "id": "how-a-total-is-calculated",
                "heading": "How a total is calculated",
                "paragraphs": [
                    "The server total is authoritative. calculate_total() accepts a list of line items, a region code and an optional discount; each step is visible in the snapshot.",
                ],
                "bullets": [
                    "Discount: apply_discount() reduces every line price before tax [[2]].",
                    "Subtotal: line amounts are summed from LineItem.amount() [[1]].",
                    "Tax: calculate_tax() applies the regional rate for the supplied region [[3]].",
                    "Rounding: round_half_up() quantises the final amount to two decimal places [[4]].",
                ],
            },
            {
                "id": "payment-events-and-reports",
                "heading": "Payment events and reports",
                "paragraphs": [
                    "handle_failed_payment() flips the invoice status to payment_failed and returns the recalculated total [[5]]. The monthly report queries issued invoices between the first day of the month and the next month, then returns regional totals and tax [[6]].",
                    "If the query returns no rows, build_monthly_report() raises ValueError instead of returning an empty report.",
                ],
            },
            {
                "id": "browser-client",
                "heading": "Browser client",
                "paragraphs": [
                    "The browser client posts drafts to /invoices/create/ through saveInvoice() [[8]]. The route is wired to calculate_total in billing/urls.py [[9]].",
                    "For instant feedback the cart estimates totals locally with a hard-coded TAX_RATE of 0.2 [[7]]. That estimate is separate from the server's regional rate table.",
                ],
                "note": {
                    "tone": "warn",
                    "title": "Worth knowing",
                    "text": "The browser estimate duplicates the tax constant and web/cart.js does not read the regional rate table. Treat the server total as authoritative when changing pricing.",
                },
            },
        ],
    },
    {
        "id": "doc-billing-invoice-file",
        "title": "billing/invoice.py",
        "scope": "file",
        "scope_label": "File",
        "target": "billing/invoice.py",
        "target_label": "billing/invoice.py",
        "status": "ready",
        "status_label": "Ready",
        "deterministic": True,
        "updated": "Today, 09:12",
        "revision": "Revision 3",
        "summary": "Draft invoice object, discount helper and the calculate_total() entry point.",
        "citations": [
            _cite(1, "billing/invoice.py", "13-26", "Invoice",
                  "Holds customer, currency and draft lines; total() delegates to calculate_total()."),
            _cite(2, "billing/invoice.py", "29-32", "apply_discount",
                  "Returns new line items priced with the percentage discount applied."),
            _cite(3, "billing/invoice.py", "35-41", "calculate_total",
                  "Applies discount, sums amounts, adds tax and rounds the result."),
            _cite(4, "billing/invoice.py", "44-54", "build_invoice_lines",
                  "Formats a stored InvoiceRecord into display rows with parsed issue dates."),
            _cite(5, "billing/models.py", "23-35", "LineItem",
                  "In-memory line item with amount() and with_price()."),
            _cite(6, "billing/tax.py", "36-42", "calculate_tax",
                  "Regional tax function imported by invoice.py."),
            _cite(7, "billing/rounding.py", "6-9", "round_half_up",
                  "Decimal half-up rounding used for the final total."),
            _cite(8, "billing/invoice.py", "6-8", "imports",
                  "Imports models, rounding and tax helpers."),
        ],
        "blocks": [
            {
                "id": "purpose",
                "heading": "Purpose",
                "paragraphs": [
                    "billing/invoice.py owns the draft invoice model and the pricing entry point used by routes, reports and the Stripe webhook. Its imports pull in LineItem, calculate_tax and round_half_up [[8]].",
                ],
            },
            {
                "id": "classes-and-functions",
                "heading": "Classes and functions",
                "bullets": [
                    "Invoice and Invoice.add_line / Invoice.total build and total a draft [[1]].",
                    "apply_discount(items, percent) reduces each line price before tax [[2]].",
                    "calculate_total(items, region='GB', discount=0) is the shared pricing entry point [[3]].",
                    "build_invoice_lines(record) converts a stored InvoiceRecord into display rows [[4]].",
                ],
            },
            {
                "id": "data-flow",
                "heading": "Data flow",
                "paragraphs": [
                    "calculate_total sums LineItem.amount() values after apply_discount() has returned new items with discounted unit prices [[5]]. It then calls calculate_tax() for the region and passes the sum through round_half_up() [[6]] [[7]].",
                ],
            },
            {
                "id": "change-notes",
                "heading": "Change notes",
                "paragraphs": [
                    "apply_discount() returns new line items rather than mutating the originals; keep that behaviour if you change the pricing path.",
                ],
                "note": {
                    "tone": "info",
                    "title": "Coupling to review",
                    "text": "Pricing logic is repeated in the browser cart: web/cart.js estimates totals with its own tax constant. Check the Change impact report for calculate_total() before editing this file.",
                },
            },
        ],
    },
    {
        "id": "doc-billing-tax-file",
        "title": "billing/tax.py",
        "scope": "file",
        "scope_label": "File",
        "target": "billing/tax.py",
        "target_label": "billing/tax.py",
        "status": "ready",
        "status_label": "Ready",
        "deterministic": True,
        "updated": "Today, 09:12",
        "revision": "Revision 3",
        "summary": "Regional tax rates, the TaxRuleError guard and one unresolved legacy reference.",
        "citations": [
            _cite(1, "billing/tax.py", "21-25", "RATES",
                  "Defines GB (20%), DE (19%) and US (8%) TaxRegion entries."),
            _cite(2, "billing/tax.py", "28-33", "rate_for_region",
                  "Normalises the region code and raises TaxRuleError for unknown codes."),
            _cite(3, "billing/tax.py", "36-42", "calculate_tax",
                  "Returns zero for non-positive amounts, otherwise rate x amount rounded half-up."),
            _cite(4, "billing/tax.py", "8-9", "TaxRuleError",
                  "Error raised when a region has no configured rate."),
            _cite(5, "billing/tax.py", "12-18", "TaxRegion",
                  "Rate wrapper storing a Decimal rate and an inclusive flag."),
            _cite(6, "billing/tax.py", "39-42", "legacy_tax_tables",
                  "calculate_tax reads legacy_tax_tables, which is not defined in this snapshot."),
        ],
        "blocks": [
            {
                "id": "purpose",
                "heading": "Purpose",
                "paragraphs": [
                    "billing/tax.py maps two-letter region codes to tax rates and calculates tax for an amount. It is imported by billing/invoice.py and billing/reporting.py.",
                ],
            },
            {
                "id": "regional-rates",
                "heading": "Regional rates",
                "bullets": [
                    "GB resolves to a 20% rate, DE to 19% and US to 8% [[1]].",
                    "Each rate is a TaxRegion holding a Decimal rate and an inclusive flag [[5]].",
                    "rate_for_region() upper-cases the code and raises TaxRuleError for unknown regions [[2]] [[4]].",
                ],
            },
            {
                "id": "calculation",
                "heading": "Calculation",
                "paragraphs": [
                    "calculate_tax() returns Decimal('0.00') for zero or negative amounts. Otherwise it multiplies the amount by the regional rate and rounds once with round_half_up() [[3]].",
                ],
            },
            {
                "id": "unresolved-reference",
                "heading": "Unresolved reference",
                "paragraphs": [
                    "Line 41 reads a value from legacy_tax_tables on every positive tax calculation [[6]]. The name is never defined or imported in the snapshot, so the reference cannot be verified statically.",
                ],
                "note": {
                    "tone": "warn",
                    "title": "Static analysis limit",
                    "text": "legacy_tax_tables may be injected at runtime or removed in a newer revision. The digital twin lists this reference as unresolved; confirm it before editing calculate_tax().",
                },
            },
        ],
    },
    {
        "id": "doc-billing-calculate-total",
        "title": "calculate_total()",
        "scope": "symbol",
        "scope_label": "Symbol",
        "target": "billing/invoice.py::calculate_total",
        "target_label": "calculate_total() in billing/invoice.py",
        "status": "ready",
        "status_label": "Ready",
        "deterministic": True,
        "updated": "Today, 09:12",
        "revision": "Revision 3",
        "summary": "Shared pricing entry point: discount, subtotal, regional tax and one rounding step.",
        "citations": [
            _cite(1, "billing/invoice.py", "35-41", "calculate_total",
                  "Signature calculate_total(items, region='GB', discount=0); returns the rounded total."),
            _cite(2, "billing/invoice.py", "29-32", "apply_discount",
                  "Applied only when discount is truthy; returns re-priced line items."),
            _cite(3, "billing/tax.py", "36-42", "calculate_tax",
                  "Computes regional tax on the discounted subtotal."),
            _cite(4, "billing/rounding.py", "6-9", "round_half_up",
                  "Final half-up rounding to two decimal places."),
            _cite(5, "billing/invoice.py", "25-26", "Invoice.total",
                  "Method wrapper that calls calculate_total(self.lines)."),
            _cite(6, "billing/reporting.py", "21-26", "summarise_invoices",
                  "Calls calculate_total for every invoice row when summing regional totals."),
            _cite(7, "billing/stripe_webhook.py", "34-39", "handle_failed_payment",
                  "Calls calculate_total(invoice.items) after marking an invoice payment_failed."),
            _cite(8, "billing/urls.py", "9", "invoice-create",
                  "Registers calculate_total directly as the invoice-create route handler."),
        ],
        "blocks": [
            {
                "id": "behaviour",
                "heading": "Behaviour",
                "paragraphs": [
                    "calculate_total(items, region='GB', discount=0) is the shared pricing entry point [[1]]. When discount is non-zero, apply_discount() returns new items with reduced unit prices before anything is summed [[2]].",
                ],
            },
            {
                "id": "call-chain",
                "heading": "Call chain",
                "bullets": [
                    "apply_discount() reduces line prices when a discount is supplied [[2]].",
                    "calculate_tax(subtotal, region) adds regional tax [[3]].",
                    "round_half_up(total, 2) rounds once at the end [[4]].",
                ],
            },
            {
                "id": "where-it-is-used",
                "heading": "Where it is used",
                "bullets": [
                    "Invoice.total() delegates to it for draft invoices [[5]].",
                    "summarise_invoices() recalculates each invoice before summing regional report totals [[6]].",
                    "handle_failed_payment() recomputes the outstanding total after a failed payment [[7]].",
                    "The invoice-create route is registered directly against the function [[8]].",
                ],
            },
            {
                "id": "changing-this-symbol",
                "heading": "Changing this symbol",
                "paragraphs": [
                    "Because the return value flows into reports, webhook responses and the route handler, settle any return-type change first and regenerate documentation afterwards.",
                ],
                "note": {
                    "tone": "info",
                    "title": "Related decision",
                    "text": "See the memory entry \"Round invoice totals once with Decimal\" before changing rounding behaviour. The browser cart keeps a separate estimate.",
                },
            },
        ],
    },
]

MOBILE_DOCS = [
    {
        "id": "doc-mobile-overview",
        "title": "Mobile Gateway overview",
        "scope": "project",
        "scope_label": "Project",
        "target": "mobile-gateway",
        "target_label": "Revision 1",
        "status": "ready",
        "status_label": "Ready",
        "deterministic": True,
        "updated": "Yesterday, 18:22",
        "revision": "Revision 1",
        "summary": (
            "Revision 1: Ktor gateway, GraphQL session contract and the "
            "TypeScript client that talks to them."
        ),
        "citations": [
            _cite(1, "gateway/Application.kt", "8-20", "GatewayApplication",
                  "Configures Ktor on port 8080 and routes sessionRoutes() from module()."),
            _cite(2, "gateway/api/SessionController.kt", "7-24", "SessionController",
                  "In-memory session map with create, find and revoke operations."),
            _cite(3, "gateway/domain/Session.kt", "3-16", "Session",
                  "SessionState enum (ACTIVE, REVOKED, EXPIRED) and the Session data class."),
            _cite(4, "gateway/graphql/Schema.kt", "5-13", "Schema",
                  "sessionResolver() and createSessionResolver() bridge to SessionController."),
            _cite(5, "schema/session.graphql", "1-20", "session.graphql",
                  "SDL contract for Session, SessionState, Query and Mutation."),
            _cite(6, "web/src/apiClient.ts", "20-25", "createSession",
                  "TypeScript POST /sessions wrapper returning SessionSummary."),
            _cite(7, "web/src/sessionStore.ts", "16-25", "sessionStore",
                  "loadSessions() and startSession() keep the client session list."),
        ],
        "blocks": [
            {
                "id": "overview",
                "heading": "Overview",
                "paragraphs": [
                    "Mobile Gateway is a mobile API shown from Revision 1. It pairs a Ktor service and GraphQL contract in Kotlin with a TypeScript client that talks to the gateway.",
                    "This page is generated from the Revision 1 subset of 8 files, not the full 44-file snapshot.",
                ],
            },
            {
                "id": "session-lifecycle",
                "heading": "Session lifecycle",
                "paragraphs": [
                    "Sessions are created, looked up and revoked in SessionController [[2]]. Each Session stores an id, userId, SessionState and createdAt timestamp [[3]].",
                ],
                "bullets": [
                    "SessionState defines ACTIVE, REVOKED and EXPIRED [[3]].",
                    "GatewayApplication.module() wires routing to sessionRoutes() [[1]].",
                ],
            },
            {
                "id": "graphql-bridge",
                "heading": "GraphQL bridge",
                "paragraphs": [
                    "Schema.sessionResolver() looks up a session through the controller and createSessionResolver() delegates creation [[4]]. The SDL in schema/session.graphql declares Query.session and Mutation.createSession with matching fields [[5]].",
                ],
            },
            {
                "id": "browser-client",
                "heading": "Browser client",
                "paragraphs": [
                    "createSession() posts a userId to /sessions and returns a SessionSummary [[6]]. sessionStore.startSession() appends the created session to the in-memory list, while loadSessions() replaces it from GET /sessions [[7]].",
                ],
                "note": {
                    "tone": "warn",
                    "title": "Revision 2 is building",
                    "text": "This page describes Revision 1, the live snapshot. Revision 2 is 64% complete (Resolving references) and will replace these documents when it is activated.",
                },
            },
        ],
    },
    {
        "id": "doc-mobile-session-controller",
        "title": "gateway/api/SessionController.kt",
        "scope": "file",
        "scope_label": "File",
        "target": "gateway/api/SessionController.kt",
        "target_label": "gateway/api/SessionController.kt",
        "status": "ready",
        "status_label": "Ready",
        "deterministic": True,
        "updated": "Yesterday, 18:22",
        "revision": "Revision 1",
        "summary": "In-memory session service: create, find and revoke sessions.",
        "citations": [
            _cite(1, "gateway/api/SessionController.kt", "7-24", "SessionController",
                  "Class with a private mutableMapOf<String, Session> of sessions."),
            _cite(2, "gateway/api/SessionController.kt", "10-15", "createSession",
                  "Generates a UUID, creates an ACTIVE Session and stores it."),
            _cite(3, "gateway/api/SessionController.kt", "17", "findSession",
                  "Returns the stored Session or null."),
            _cite(4, "gateway/api/SessionController.kt", "19-23", "revokeSession",
                  "Copies the session with state REVOKED; returns false when missing."),
            _cite(5, "gateway/api/SessionController.kt", "26-28", "sessionRoutes",
                  "Top-level helper that creates a user-1001 session."),
            _cite(6, "gateway/graphql/Schema.kt", "6-13", "Schema",
                  "GraphQL resolvers call findSession() and createSession()."),
            _cite(7, "gateway/domain/Session.kt", "9-16", "Session",
                  "Data class copied by revokeSession() with a new state."),
            _cite(8, "web/src/apiClient.ts", "20-25", "createSession",
                  "Client POST /sessions entry that relies on server-assigned ids."),
        ],
        "blocks": [
            {
                "id": "purpose",
                "heading": "Purpose",
                "paragraphs": [
                    "SessionController is an in-memory session service. A private mutable map keyed by session id stores Session objects [[1]].",
                ],
            },
            {
                "id": "operations",
                "heading": "Operations",
                "bullets": [
                    "createSession(userId) generates a UUID, creates a Session with state ACTIVE and stores it [[2]].",
                    "findSession(id) returns the session for an id or null when it is absent [[3]].",
                    "revokeSession(id) copies the session with state REVOKED and returns false if the id is unknown [[4]].",
                    "sessionRoutes() creates one session for user-1001 when routes are configured [[5]].",
                ],
            },
            {
                "id": "callers",
                "heading": "Callers",
                "paragraphs": [
                    "Schema.sessionResolver() and createSessionResolver() in the GraphQL layer call findSession() and createSession() directly [[6]]. The TypeScript client calls POST /sessions for creation and expects the returned id [[8]].",
                ],
            },
            {
                "id": "state-and-limits",
                "heading": "State and limits",
                "paragraphs": [
                    "revokeSession() stores a new Session copy rather than mutating the existing one [[7]]. Because the map lives inside the controller instance, sessions are lost on restart and are not shared between instances.",
                ],
                "note": {
                    "tone": "warn",
                    "title": "Subset scope",
                    "text": "This description covers one file of 44 in Revision 1; callers outside this subset may also depend on SessionController.",
                },
            },
        ],
    },
    {
        "id": "doc-mobile-create-session",
        "title": "createSession()",
        "scope": "symbol",
        "scope_label": "Symbol",
        "target": "gateway/api/SessionController.kt::createSession",
        "target_label": "createSession() in gateway/api/SessionController.kt",
        "status": "ready",
        "status_label": "Ready",
        "deterministic": True,
        "updated": "Yesterday, 18:22",
        "revision": "Revision 1",
        "summary": "Creates an ACTIVE session with a random UUID and stores it in the controller map.",
        "citations": [
            _cite(1, "gateway/api/SessionController.kt", "10-15", "createSession",
                  "Signature createSession(userId: String): Session."),
            _cite(2, "gateway/api/SessionController.kt", "7-8", "SessionController",
                  "Owner of the private sessions map."),
            _cite(3, "gateway/domain/Session.kt", "9-16", "Session",
                  "Session data class and default createdAt timestamp."),
            _cite(4, "gateway/graphql/Schema.kt", "11-13", "createSessionResolver",
                  "GraphQL resolver that returns the new session id."),
            _cite(5, "web/src/sessionStore.ts", "21-25", "startSession",
                  "Client helper that appends the created SessionSummary."),
            _cite(6, "web/src/apiClient.ts", "20-25", "createSession",
                  "Client request that POSTs userId to /sessions."),
            _cite(7, "web/src/sessionStore.ts", "9-14", "subscribe",
                  "Listener list; the returned unsubscribe removes expired sessions only."),
        ],
        "blocks": [
            {
                "id": "behaviour",
                "heading": "Behaviour",
                "paragraphs": [
                    "createSession(userId) generates a random UUID string, builds a Session with state ACTIVE and stores it under that id in the controller's sessions map [[1]] [[2]]. The Session receives a createdAt timestamp from System.currentTimeMillis() by default [[3]].",
                ],
            },
            {
                "id": "callers",
                "heading": "Callers",
                "bullets": [
                    "Schema.createSessionResolver() returns the new session's id to GraphQL clients [[4]].",
                    "sessionRoutes() calls controller.createSession(\"user-1001\") to seed the route [[1]].",
                    "The browser client startSession() posts userId and appends the returned SessionSummary to its local list [[5]] [[6]].",
                ],
            },
            {
                "id": "limits",
                "heading": "Limits",
                "paragraphs": [
                    "The created session exists only in memory. There is no uniqueness check on userId and no expiry schedule; expiry is represented only by the EXPIRED enum value [[3]]. Client-side listeners are cleaned up only for expired sessions [[7]].",
                ],
                "note": {
                    "tone": "info",
                    "title": "Snapshot scope",
                    "text": "Revision 1 covers 8 of 44 files. createSession() has no unit tests in the snapshot, so the Change impact screen suggests test coverage rather than linking to existing tests.",
                },
            },
        ],
    },
]


# --------------------------------------------------------------------------- #
# Change impact sample reports
# --------------------------------------------------------------------------- #

BILLING_IMPACT_REPORTS = [
    {
        "id": "impact-calculate-total",
        "title": "calculate_total() returns Decimal",
        "target": {
            "kind": "symbol",
            "kind_label": "Symbol",
            "key": "calculate_total()",
            "label": "calculate_total()",
            "file": "billing/invoice.py",
            "lines": "35-41",
        },
        "proposed_change": (
            "Return Decimal from calculate_total() in every branch and keep a "
            "single half-up rounding step."
        ),
        "depth": 3,
        "max_depth": 3,
        "risk": "high",
        "risk_reason": (
            "A core pricing function with five verified direct dependents across "
            "routes, reports, webhooks and package exports."
        ),
        "summary": (
            "Changing the return type of calculate_total() reaches invoice totals, "
            "monthly report aggregation, the Stripe failed-payment handler, the "
            "invoice-create route and the package export. The change is high risk "
            "because those callers feed arithmetic, JSON responses and summaries "
            "that currently assume one concrete numeric shape."
        ),
        "created_at": "Today, 09:26",
        "deterministic": True,
        "edges_traversed": 11,
        "cycles_detected": False,
        "truncated": False,
        "direct": [
            {
                "label": "Invoice.total()",
                "kind": "symbol",
                "kind_label": "Symbol",
                "file": "billing/invoice.py",
                "lines": "25-26",
                "verification": "verified",
                "why": "Delegates to calculate_total(self.lines) for every draft total.",
            },
            {
                "label": "invoice-create route",
                "kind": "route",
                "kind_label": "Route",
                "file": "billing/urls.py",
                "lines": "9",
                "verification": "verified",
                "why": "Registered directly as the handler for POST /invoices/create/.",
            },
            {
                "label": "summarise_invoices()",
                "kind": "symbol",
                "kind_label": "Symbol",
                "file": "billing/reporting.py",
                "lines": "21-26",
                "verification": "verified",
                "why": "Calls calculate_total(row[\"items\"], row[\"region\"]) for each invoice row.",
            },
            {
                "label": "handle_failed_payment()",
                "kind": "symbol",
                "kind_label": "Symbol",
                "file": "billing/stripe_webhook.py",
                "lines": "34-39",
                "verification": "verified",
                "why": "Returns calculate_total(invoice.items) after marking a payment failed.",
            },
            {
                "label": "billing package export",
                "kind": "module",
                "kind_label": "Export",
                "file": "billing/__init__.py",
                "lines": "3-4",
                "verification": "verified",
                "why": "Re-exports calculate_total from the package root.",
            },
        ],
        "transitive": [
            {
                "label": "build_monthly_report()",
                "kind": "symbol",
                "kind_label": "Symbol",
                "file": "billing/reporting.py",
                "lines": "29-48",
                "hops": 2,
                "via": "summarise_invoices()",
                "verification": "verified",
                "risk": "high",
            },
            {
                "label": "stripe_webhook()",
                "kind": "symbol",
                "kind_label": "Symbol",
                "file": "billing/stripe_webhook.py",
                "lines": "49-59",
                "hops": 2,
                "via": "handle_failed_payment()",
                "verification": "verified",
                "risk": "high",
            },
            {
                "label": "monthly-report route",
                "kind": "route",
                "kind_label": "Route",
                "file": "billing/urls.py",
                "lines": "11",
                "hops": 2,
                "via": "build_monthly_report()",
                "verification": "verified",
                "risk": "medium",
            },
            {
                "label": "initBillingPage()",
                "kind": "symbol",
                "kind_label": "Symbol",
                "file": "web/app.js",
                "lines": "39-47",
                "hops": 3,
                "via": "saveInvoice() -> invoice-create route",
                "verification": "inferred",
                "risk": "medium",
            },
            {
                "label": "recalculateCart()",
                "kind": "symbol",
                "kind_label": "Symbol",
                "file": "web/cart.js",
                "lines": "7-10",
                "hops": 3,
                "via": "duplicate pricing rule in cart.js",
                "verification": "inferred",
                "risk": "medium",
            },
        ],
        "evidence": [
            {
                "label": "Invoice.total()",
                "verification": "verified",
                "steps": [
                    {"file": "billing/invoice.py", "lines": "35-41", "label": "invoice.py:35 calculate_total()"},
                    {"edge": "CALLS"},
                    {"file": "billing/invoice.py", "lines": "25-26", "label": "invoice.py:25 Invoice.total()"},
                ],
                "note": "Called directly inside Invoice.total().",
            },
            {
                "label": "summarise_invoices()",
                "verification": "verified",
                "steps": [
                    {"file": "billing/invoice.py", "lines": "35-41", "label": "invoice.py:35 calculate_total()"},
                    {"edge": "CALLS"},
                    {"file": "billing/reporting.py", "lines": "21-26", "label": "reporting.py:25 summarise_invoices()"},
                ],
                "note": "Imported from .invoice and called inside the row loop.",
            },
            {
                "label": "build_monthly_report()",
                "verification": "verified",
                "steps": [
                    {"file": "billing/invoice.py", "lines": "35-41", "label": "invoice.py:35 calculate_total()"},
                    {"edge": "CALLS"},
                    {"file": "billing/reporting.py", "lines": "21-26", "label": "reporting.py:25 summarise_invoices()"},
                    {"edge": "CALLS"},
                    {"file": "billing/reporting.py", "lines": "29-48", "label": "reporting.py:41 build_monthly_report()"},
                ],
                "note": "Two hops through the regional aggregation helper.",
            },
            {
                "label": "handle_failed_payment()",
                "verification": "verified",
                "steps": [
                    {"file": "billing/invoice.py", "lines": "35-41", "label": "invoice.py:35 calculate_total()"},
                    {"edge": "CALLS"},
                    {"file": "billing/stripe_webhook.py", "lines": "34-39", "label": "stripe_webhook.py:39 handle_failed_payment()"},
                ],
                "note": "Imported from .invoice and returned after the status update.",
            },
            {
                "label": "initBillingPage()",
                "verification": "inferred",
                "steps": [
                    {"file": "billing/invoice.py", "lines": "35-41", "label": "invoice.py:35 calculate_total()"},
                    {"edge": "DEFINES_ROUTE"},
                    {"file": "billing/urls.py", "lines": "9", "label": "urls.py:9 invoice-create route"},
                    {"edge": "REFERENCES"},
                    {"file": "web/api.js", "lines": "20-25", "label": "api.js:21 saveInvoice()"},
                    {"edge": "CALLS"},
                    {"file": "web/app.js", "lines": "39-47", "label": "app.js:40 initBillingPage()"},
                ],
                "note": "The HTTP client link is inferred; dynamic imports in web/app.js are not statically verified.",
            },
        ],
        "impacted_files": [
            {
                "path": "billing/invoice.py",
                "lines": "35-41",
                "status": "direct",
                "status_label": "Direct",
                "reason": "Target file: apply_discount, Invoice.total and calculate_total share the pricing path.",
            },
            {
                "path": "billing/__init__.py",
                "status": "direct",
                "status_label": "Direct",
                "reason": "Re-exports calculate_total at package level.",
            },
            {
                "path": "billing/urls.py",
                "status": "direct",
                "status_label": "Direct",
                "reason": "The invoice-create route is registered straight against the function.",
            },
            {
                "path": "billing/reporting.py",
                "status": "transitive",
                "status_label": "Transitive",
                "reason": "summarise_invoices() and build_monthly_report() consume the return value.",
            },
            {
                "path": "billing/stripe_webhook.py",
                "status": "transitive",
                "status_label": "Transitive",
                "reason": "handle_failed_payment() returns the recalculated total to the webhook response.",
            },
            {
                "path": "web/cart.js",
                "status": "inferred",
                "status_label": "Inferred",
                "reason": "Browser cart duplicates pricing assumptions with its own TAX_RATE.",
            },
        ],
        "suggested_tests": [
            {
                "file": "tests/test_invoice_total.py",
                "suggestion": "Assert calculate_total() returns Decimal for zero, discounted and regional invoices, including the half-up boundary.",
                "focus": "Rounding boundary",
            },
            {
                "file": "tests/test_reporting.py",
                "suggestion": "Recompute monthly regional totals and assert JSON serialisation no longer relies on implicit float coercion.",
                "focus": "Reporting",
            },
            {
                "file": "tests/test_stripe_webhook.py",
                "suggestion": "Verify handle_failed_payment() returns the new Decimal total after a failed payment event.",
                "focus": "Webhook handler",
            },
        ],
        "tests_note": (
            "No test files exist in Revision 3. These are suggested places to add "
            "coverage, not links to existing tests."
        ),
        "uncertainty": [
            "web/cart.js estimates totals with its own TAX_RATE (0.2); a server-only change can leave the browser estimate out of step.",
            "web/app.js uses dynamic imports, so the route-to-client link is inferred rather than verified statically.",
            "billing/tax.py references legacy_tax_tables, which is unresolved in this snapshot; any runtime lookup there is outside this traversal.",
        ],
        "limits": [
            "Traversal ran to depth 3 along 11 edges and stopped without truncation.",
            "Only static relationships in Revision 3 are included; runtime dispatch, serialisers and external clients are not analysed.",
            "No cycles were detected in the traversed subgraph.",
        ],
    },
    {
        "id": "impact-tax-file",
        "title": "Add an IE regional tax rate",
        "target": {
            "kind": "file",
            "kind_label": "File",
            "key": "billing/tax.py",
            "label": "billing/tax.py",
            "file": "billing/tax.py",
            "lines": "21-42",
        },
        "proposed_change": (
            "Add a 5% regional rate for IE and make unknown regions raise "
            "TaxRuleError with a helpful message."
        ),
        "depth": 2,
        "max_depth": 2,
        "risk": "medium",
        "risk_reason": (
            "The file has a small, verified dependency surface, but its output "
            "feeds every total and report."
        ),
        "summary": (
            "Adding an IE rate touches the regional rate table and the unknown-"
            "region error path. Direct dependents are the pricing function and "
            "the monthly report builder; invoice totals, summaries and webhooks "
            "sit one hop further out."
        ),
        "created_at": "Yesterday, 17:05",
        "deterministic": True,
        "edges_traversed": 6,
        "cycles_detected": False,
        "truncated": False,
        "direct": [
            {
                "label": "calculate_total()",
                "kind": "symbol",
                "kind_label": "Symbol",
                "file": "billing/invoice.py",
                "lines": "35-41",
                "verification": "verified",
                "why": "Calls calculate_tax(subtotal, region) for every server total.",
            },
            {
                "label": "build_monthly_report()",
                "kind": "symbol",
                "kind_label": "Symbol",
                "file": "billing/reporting.py",
                "lines": "29-48",
                "verification": "verified",
                "why": "Adds calculate_tax(sum(totals.values())) to the monthly report.",
            },
        ],
        "transitive": [
            {
                "label": "Invoice.total()",
                "kind": "symbol",
                "kind_label": "Symbol",
                "file": "billing/invoice.py",
                "lines": "25-26",
                "hops": 2,
                "via": "calculate_total()",
                "verification": "verified",
                "risk": "medium",
            },
            {
                "label": "summarise_invoices()",
                "kind": "symbol",
                "kind_label": "Symbol",
                "file": "billing/reporting.py",
                "lines": "21-26",
                "hops": 2,
                "via": "calculate_total()",
                "verification": "verified",
                "risk": "medium",
            },
            {
                "label": "handle_failed_payment()",
                "kind": "symbol",
                "kind_label": "Symbol",
                "file": "billing/stripe_webhook.py",
                "lines": "34-39",
                "hops": 2,
                "via": "calculate_total()",
                "verification": "verified",
                "risk": "medium",
            },
            {
                "label": "invoice-create route",
                "kind": "route",
                "kind_label": "Route",
                "file": "billing/urls.py",
                "lines": "9",
                "hops": 2,
                "via": "calculate_total()",
                "verification": "verified",
                "risk": "low",
            },
        ],
        "evidence": [
            {
                "label": "calculate_total()",
                "verification": "verified",
                "steps": [
                    {"file": "billing/tax.py", "lines": "36-42", "label": "tax.py:36 calculate_tax()"},
                    {"edge": "CALLS"},
                    {"file": "billing/invoice.py", "lines": "35-41", "label": "invoice.py:40 calculate_total()"},
                ],
                "note": "Imported from .tax and called after the subtotal is summed.",
            },
            {
                "label": "build_monthly_report()",
                "verification": "verified",
                "steps": [
                    {"file": "billing/tax.py", "lines": "36-42", "label": "tax.py:36 calculate_tax()"},
                    {"edge": "CALLS"},
                    {"file": "billing/reporting.py", "lines": "29-48", "label": "reporting.py:42 build_monthly_report()"},
                ],
                "note": "Called once on the combined regional subtotal.",
            },
            {
                "label": "summarise_invoices()",
                "verification": "verified",
                "steps": [
                    {"file": "billing/tax.py", "lines": "36-42", "label": "tax.py:36 calculate_tax()"},
                    {"edge": "CALLS"},
                    {"file": "billing/invoice.py", "lines": "35-41", "label": "invoice.py:40 calculate_total()"},
                    {"edge": "CALLS"},
                    {"file": "billing/reporting.py", "lines": "21-26", "label": "reporting.py:25 summarise_invoices()"},
                ],
                "note": "Two hops through the shared pricing function.",
            },
        ],
        "impacted_files": [
            {
                "path": "billing/tax.py",
                "lines": "21-42",
                "status": "direct",
                "status_label": "Direct",
                "reason": "Target file: rate table, rate_for_region and calculate_tax; unresolved legacy lookup on line 41.",
            },
            {
                "path": "billing/invoice.py",
                "status": "direct",
                "status_label": "Direct",
                "reason": "calculate_total() calls calculate_tax() and passes the region through.",
            },
            {
                "path": "billing/reporting.py",
                "status": "direct",
                "status_label": "Direct",
                "reason": "build_monthly_report() calls calculate_tax() on the combined totals.",
            },
            {
                "path": "billing/stripe_webhook.py",
                "status": "transitive",
                "status_label": "Transitive",
                "reason": "handle_failed_payment() recomputes a total through calculate_total().",
            },
        ],
        "suggested_tests": [
            {
                "file": "tests/test_tax.py",
                "suggestion": "Unknown regions raise TaxRuleError and IE resolves to the new 5% rate.",
                "focus": "Rate table",
            },
            {
                "file": "tests/test_invoice_total.py",
                "suggestion": "Invoice totals for IE include the new rate after discount and rounding.",
                "focus": "Pricing",
            },
            {
                "file": "tests/test_reporting.py",
                "suggestion": "Monthly report totals reflect the new regional rate and unknown regions surface an error.",
                "focus": "Reporting",
            },
        ],
        "tests_note": (
            "No test files exist in Revision 3. These are suggested places to add "
            "coverage, not links to existing tests."
        ),
        "uncertainty": [
            "legacy_tax_tables on billing/tax.py line 41 is unresolved; a runtime lookup there could alter the effective rate.",
            "The browser cart hard-codes TAX_RATE 0.2 and will not pick up the IE rate until it is updated too.",
            "TaxRegion.inclusive exists on every rate, but calculate_tax() never reads it in this snapshot.",
        ],
        "limits": [
            "Traversal ran to depth 2 along 6 edges and stopped without truncation.",
            "Only static relationships in Revision 3 are included; external tax services and runtime overrides are not analysed.",
            "No cycles were detected in the traversed subgraph.",
        ],
    },
]

MOBILE_IMPACT_REPORTS = [
    {
        "id": "impact-session-controller",
        "title": "Expire sessions inside findSession()",
        "target": {
            "kind": "file",
            "kind_label": "File",
            "key": "gateway/api/SessionController.kt",
            "label": "gateway/api/SessionController.kt",
            "file": "gateway/api/SessionController.kt",
            "lines": "17-23",
        },
        "proposed_change": (
            "Treat expired sessions as missing in findSession() and revokeSession(), "
            "and return null for ids that are no longer ACTIVE."
        ),
        "depth": 2,
        "max_depth": 2,
        "risk": "medium",
        "risk_reason": (
            "The controller sits behind every GraphQL session resolver and the "
            "Revision 1 subset only covers part of the repository."
        ),
        "summary": (
            "Changing lookup and revoke behaviour reaches the GraphQL resolvers, "
            "the SDL-visible session fields and the TypeScript session store. "
            "Within the Revision 1 subset all direct callers are verified; "
            "links outside those files are inferred."
        ),
        "created_at": "Yesterday, 18:31",
        "deterministic": True,
        "edges_traversed": 9,
        "cycles_detected": False,
        "truncated": True,
        "truncation_note": "Truncated at depth 2 because the analysis traverses the Revision 1 subset.",
        "direct": [
            {
                "label": "Schema.sessionResolver()",
                "kind": "symbol",
                "kind_label": "Symbol",
                "file": "gateway/graphql/Schema.kt",
                "lines": "6-9",
                "verification": "verified",
                "why": "Calls controller.findSession(id) and returns null when the lookup fails.",
            },
            {
                "label": "Schema.createSessionResolver()",
                "kind": "symbol",
                "kind_label": "Symbol",
                "file": "gateway/graphql/Schema.kt",
                "lines": "11-13",
                "verification": "verified",
                "why": "Calls controller.createSession(userId) and returns its id.",
            },
            {
                "label": "sessionRoutes()",
                "kind": "function",
                "kind_label": "Function",
                "file": "gateway/api/SessionController.kt",
                "lines": "26-28",
                "verification": "verified",
                "why": "Seeds a user-1001 session through controller.createSession().",
            },
        ],
        "transitive": [
            {
                "label": "Query.session field",
                "kind": "field",
                "kind_label": "Schema field",
                "file": "schema/session.graphql",
                "lines": "15",
                "hops": 2,
                "via": "Schema.sessionResolver()",
                "verification": "inferred",
                "risk": "medium",
            },
            {
                "label": "Mutation.createSession field",
                "kind": "field",
                "kind_label": "Schema field",
                "file": "schema/session.graphql",
                "lines": "19",
                "hops": 2,
                "via": "Schema.createSessionResolver()",
                "verification": "inferred",
                "risk": "low",
            },
            {
                "label": "startSession()",
                "kind": "symbol",
                "kind_label": "Symbol",
                "file": "web/src/sessionStore.ts",
                "lines": "21-25",
                "hops": 2,
                "via": "client createSession() request",
                "verification": "inferred",
                "risk": "medium",
            },
        ],
        "evidence": [
            {
                "label": "Schema.sessionResolver()",
                "verification": "verified",
                "steps": [
                    {"file": "gateway/api/SessionController.kt", "lines": "17", "label": "SessionController.kt:17 findSession()"},
                    {"edge": "CALLS"},
                    {"file": "gateway/graphql/Schema.kt", "lines": "6-9", "label": "Schema.kt:7 sessionResolver()"},
                ],
                "note": "Direct call on the injected controller.",
            },
            {
                "label": "Schema.createSessionResolver()",
                "verification": "verified",
                "steps": [
                    {"file": "gateway/api/SessionController.kt", "lines": "10-15", "label": "SessionController.kt:10 createSession()"},
                    {"edge": "CALLS"},
                    {"file": "gateway/graphql/Schema.kt", "lines": "11-13", "label": "Schema.kt:12 createSessionResolver()"},
                ],
                "note": "Direct call on the injected controller.",
            },
            {
                "label": "Query.session field",
                "verification": "inferred",
                "steps": [
                    {"file": "gateway/graphql/Schema.kt", "lines": "6-9", "label": "Schema.kt:6 sessionResolver()"},
                    {"edge": "REFERENCES"},
                    {"file": "schema/session.graphql", "lines": "14-16", "label": "session.graphql:15 Query.session"},
                ],
                "note": "Inferred from matching resolver and field names; GraphQL wiring is not verified statically.",
            },
        ],
        "impacted_files": [
            {
                "path": "gateway/api/SessionController.kt",
                "lines": "17-23",
                "status": "direct",
                "status_label": "Direct",
                "reason": "Target file: findSession, revokeSession and the surrounding state handling.",
            },
            {
                "path": "gateway/graphql/Schema.kt",
                "status": "direct",
                "status_label": "Direct",
                "reason": "Both resolvers call into SessionController and assume a stored session is live.",
            },
            {
                "path": "schema/session.graphql",
                "status": "inferred",
                "status_label": "Inferred",
                "reason": "Query.session and Mutation.createSession mirror the resolver names.",
            },
            {
                "path": "web/src/sessionStore.ts",
                "status": "inferred",
                "status_label": "Inferred",
                "reason": "startSession() and loadSessions() rely on the server's session list.",
            },
        ],
        "suggested_tests": [
            {
                "file": "gateway/api/SessionControllerTest.kt",
                "suggestion": "Expired sessions return null from findSession() and cannot be revoked; ACTIVE sessions still resolve.",
                "focus": "Controller rules",
            },
            {
                "file": "gateway/graphql/SchemaTest.kt",
                "suggestion": "sessionResolver() returns null when the controller reports an expired session.",
                "focus": "GraphQL resolver",
            },
            {
                "file": "web/src/sessionStore.test.ts",
                "suggestion": "startSession() and loadSessions() handle a server that omits expired sessions.",
                "focus": "Client store",
            },
        ],
        "tests_note": (
            "No test files are present in the Revision 1 subset. These "
            "paths are suggested locations, not links to existing tests."
        ),
        "uncertainty": [
            "This report covers 8 of 44 files from Revision 1, so dependents outside this subset are not traversed.",
            "GraphQL field links in schema/session.graphql are inferred from matching field names, not verified by schema binding.",
            "Revision 2 is building (64%) and may add resolvers or clients that change the dependency surface.",
            "No test files are present in this subset, so suggested tests are recommendations only.",
        ],
        "limits": [
            "Traversal was truncated at depth 2 because the analysis traverses the Revision 1 subset.",
            "Runtime wiring between the TypeScript client and the Ktor routes is not visible to static analysis.",
            "No cycles were detected in the traversed subgraph.",
        ],
    },
]


# --------------------------------------------------------------------------- #
# Ask repository conversations and scripted sample answers
# --------------------------------------------------------------------------- #

BILLING_CHAT = {
    "sessions": [
        {
            "id": "chat-invoice-total",
            "title": "How is an invoice total calculated?",
            "updated": "Today, 09:18",
            "messages": [
                {
                    "role": "user",
                    "text": "How is an invoice total calculated?",
                },
                {
                    "role": "assistant",
                    "status": "ok",
                    "meta": "Based on Revision 3",
                    "text": (
                        "Server-side totals go through calculate_total() in billing/invoice.py. "
                        "It optionally applies a percentage discount to each line [[1]], sums the "
                        "discounted line amounts [[2]], adds the regional tax from calculate_tax() "
                        "[[3]] and rounds once with round_half_up() [[4]]. The browser cart also "
                        "keeps a local estimate with its own tax rate [[5]], but the server result "
                        "is the authoritative total."
                    ),
                    "citations": [
                        _cite(1, "billing/invoice.py", "29-32", "apply_discount",
                              "Discount reduces each line price before tax."),
                        _cite(2, "billing/invoice.py", "35-41", "calculate_total",
                              "Sums line amounts and adds tax."),
                        _cite(3, "billing/tax.py", "36-42", "calculate_tax",
                              "Regional tax calculation and rounding."),
                        _cite(4, "billing/rounding.py", "6-9", "round_half_up",
                              "Half-up Decimal rounding."),
                        _cite(5, "web/cart.js", "7-10", "recalculateCart",
                              "Client-side estimate with hard-coded TAX_RATE."),
                    ],
                },
                {
                    "role": "user",
                    "text": "What happens if the tax region is unknown?",
                },
                {
                    "role": "assistant",
                    "status": "ok",
                    "meta": "Based on Revision 3",
                    "text": (
                        "rate_for_region() upper-cases the two-letter code and raises TaxRuleError "
                        "when no entry exists in RATES [[1]]. calculate_tax() does not catch that "
                        "error, so it reaches the caller of calculate_total() unchanged [[2]]."
                    ),
                    "citations": [
                        _cite(1, "billing/tax.py", "28-33", "rate_for_region",
                              "Raises TaxRuleError when the region is not in RATES."),
                        _cite(2, "billing/tax.py", "36-42", "calculate_tax",
                              "Calls rate_for_region() without catching TaxRuleError."),
                    ],
                },
            ],
        },
        {
            "id": "chat-billing-imports",
            "title": "Which files import the billing package?",
            "updated": "Yesterday, 16:40",
            "messages": [
                {
                    "role": "user",
                    "text": "Which files import the billing package?",
                },
                {
                    "role": "assistant",
                    "status": "ok",
                    "meta": "Based on Revision 3",
                    "text": (
                        "The package root re-exports build_monthly_report and calculate_total "
                        "from billing/__init__.py [[1]]. Inside the package, billing/reporting.py "
                        "imports calculate_total [[2]], billing/stripe_webhook.py imports it for "
                        "failed payments [[3]] and billing/urls.py imports it to register the "
                        "invoice-create route [[4]]."
                    ),
                    "citations": [
                        _cite(1, "billing/__init__.py", "3-4", "package exports",
                              "Re-exports calculate_total and build_monthly_report."),
                        _cite(2, "billing/reporting.py", "9", "import calculate_total",
                              "reporting.py imports calculate_total from .invoice."),
                        _cite(3, "billing/stripe_webhook.py", "13", "import calculate_total",
                              "stripe_webhook.py imports calculate_total from .invoice."),
                        _cite(4, "billing/urls.py", "6", "import calculate_total",
                              "urls.py imports calculate_total for the invoice-create route."),
                    ],
                },
            ],
        },
        {
            "id": "chat-refunds",
            "title": "Is there a refund workflow?",
            "updated": "23 Dec 2026, 11:02",
            "messages": [
                {
                    "role": "user",
                    "text": "Is there a refund workflow?",
                },
                {
                    "role": "assistant",
                    "status": "insufficient_evidence",
                    "meta": "No matching evidence",
                    "text": (
                        "I could not find evidence of a refund workflow in Revision 3. The "
                        "snapshot contains no refund handler, route or symbol, and dispatch_event() "
                        "only routes invoice.payment_failed while ignoring other event types [[1]]. "
                        "I have not guessed at behaviour outside the analysed snapshot."
                    ),
                    "citations": [
                        _cite(1, "billing/stripe_webhook.py", "42-46", "dispatch_event",
                              "Only invoice.payment_failed is routed; other events return ignored."),
                    ],
                },
            ],
        },
    ],
    "examples": [
        {
            "question": "How is an invoice total calculated?",
            "why": "Asks about one behaviour and names the domain concept.",
        },
        {
            "question": "Which files import the billing package?",
            "why": "Turns a dependency question into something the graph can answer.",
        },
        {
            "question": "What happens when a Stripe payment fails?",
            "why": "Points at a concrete event and handler.",
        },
        {
            "question": "What would break if calculate_total() changed?",
            "why": "Links to change impact; the answer should stay grounded in callers.",
        },
    ],
    "scripted": [
        {
            "keywords": ["total", "calculate", "tax", "invoice", "discount", "rounding", "region"],
            "message": {
                "role": "assistant",
                "status": "ok",
                "meta": "Based on Revision 3",
                "text": (
                    "For server totals, calculate_total() applies an optional discount, adds "
                    "regional tax and rounds half-up [[1]]. calculate_tax() supplies the "
                    "regional rate [[2]] and round_half_up() performs the final Decimal "
                    "rounding [[3]]. If the region is unknown, rate_for_region() raises "
                    "TaxRuleError [[4]]."
                ),
                "citations": [
                    _cite(1, "billing/invoice.py", "35-41", "calculate_total",
                          "Applies discount, adds regional tax and rounds."),
                    _cite(2, "billing/tax.py", "36-42", "calculate_tax",
                          "Regional rate lookup and tax calculation."),
                    _cite(3, "billing/rounding.py", "6-9", "round_half_up",
                          "Decimal half-up rounding."),
                    _cite(4, "billing/tax.py", "28-33", "rate_for_region",
                          "Unknown regions raise TaxRuleError."),
                ],
            },
        },
        {
            "keywords": ["import", "billing package", "dependency", "depend", "break"],
            "message": {
                "role": "assistant",
                "status": "ok",
                "meta": "Based on Revision 3",
                "text": (
                    "Four files reference calculate_total in Revision 3: billing/__init__.py "
                    "re-exports it [[1]], billing/reporting.py imports it for summaries [[2]], "
                    "billing/stripe_webhook.py imports it for failed payments [[3]] and "
                    "billing/urls.py registers it as the invoice-create handler [[4]]."
                ),
                "citations": [
                    _cite(1, "billing/__init__.py", "3-4", "package exports",
                          "Re-exports calculate_total."),
                    _cite(2, "billing/reporting.py", "9", "import calculate_total",
                          "Imported by reporting.py."),
                    _cite(3, "billing/stripe_webhook.py", "13", "import calculate_total",
                          "Imported by stripe_webhook.py."),
                    _cite(4, "billing/urls.py", "9", "invoice-create route",
                          "Registered as the invoice-create handler."),
                ],
            },
        },
        {
            "keywords": ["stripe", "payment", "webhook", "fail", "failed"],
            "message": {
                "role": "assistant",
                "status": "ok",
                "meta": "Based on Revision 3",
                "text": (
                    "stripe_webhook() checks the Stripe-Signature header with a constant-time "
                    "compare before constructing the event [[1]] [[2]]. dispatch_event() routes "
                    "invoice.payment_failed to handle_failed_payment(), which marks the invoice "
                    "payment_failed and recalculates its total [[3]] [[4]]."
                ),
                "citations": [
                    _cite(1, "billing/stripe_webhook.py", "49-59", "stripe_webhook",
                          "HTTP entry point; returns 400 on an invalid signature."),
                    _cite(2, "billing/stripe_webhook.py", "28-31", "verify_signature",
                          "Constant-time HMAC compare."),
                    _cite(3, "billing/stripe_webhook.py", "42-46", "dispatch_event",
                          "Routes invoice.payment_failed to the handler."),
                    _cite(4, "billing/stripe_webhook.py", "34-39", "handle_failed_payment",
                          "Marks the invoice payment_failed and recomputes its total."),
                ],
            },
        },
    ],
    "insufficient": {
        "role": "assistant",
        "status": "insufficient_evidence",
        "meta": "No matching evidence",
        "text": (
            "I could not find evidence for that in Revision 3. The snapshot only contains "
            "the billing service files listed in the Explorer, so I cannot answer without "
            "guessing. Try naming a file, symbol or behaviour such as invoice totals, "
            "billing imports or Stripe payment failures."
        ),
        "citations": [],
    },
}

MOBILE_CHAT = {
    "sessions": [
        {
            "id": "chat-session-revoke",
            "title": "How are sessions revoked?",
            "updated": "Yesterday, 18:26",
            "messages": [
                {
                    "role": "user",
                    "text": "How are sessions revoked?",
                },
                {
                    "role": "assistant",
                    "status": "ok",
                    "meta": "Based on Revision 1",
                    "text": (
                        "SessionController.revokeSession() looks up the session by id and returns "
                        "false when it is missing, otherwise it stores a copy with state REVOKED "
                        "and returns true [[1]]. SessionState defines REVOKED alongside ACTIVE and "
                        "EXPIRED [[2]], and Session is a data class so the state change uses "
                        "copy() [[3]]."
                    ),
                    "citations": [
                        _cite(1, "gateway/api/SessionController.kt", "19-23", "revokeSession",
                              "Returns false for unknown ids and stores a REVOKED copy on success."),
                        _cite(2, "gateway/domain/Session.kt", "3-7", "SessionState",
                              "SessionState includes ACTIVE, REVOKED and EXPIRED."),
                        _cite(3, "gateway/domain/Session.kt", "9-16", "Session",
                              "Data class updated through copy()."),
                    ],
                },
            ],
        },
        {
            "id": "chat-offline",
            "title": "Does the gateway support offline mode?",
            "updated": "Yesterday, 18:21",
            "messages": [
                {
                    "role": "user",
                    "text": "Does the gateway support offline mode?",
                },
                {
                    "role": "assistant",
                    "status": "insufficient_evidence",
                    "meta": "No matching evidence",
                    "text": (
                        "I could not find evidence of offline mode in the Revision 1 "
                        "subset. The gateway wires sessionRoutes() only [[1]] and the TypeScript "
                        "client calls the API directly [[2]]. I have not assumed that offline "
                        "support exists outside these files."
                    ),
                    "citations": [
                        _cite(1, "gateway/Application.kt", "15-19", "module",
                              "Routing only wires sessionRoutes()."),
                        _cite(2, "web/src/apiClient.ts", "9-18", "request",
                              "The client calls fetch() directly with no offline queue."),
                    ],
                },
            ],
        },
    ],
    "examples": [
        {
            "question": "How are sessions revoked?",
            "why": "Names one operation and the object it acts on.",
        },
        {
            "question": "Where is a session created?",
            "why": "Asks for a specific symbol instead of a broad summary.",
        },
        {
            "question": "How does GraphQL reach SessionController?",
            "why": "Connects two layers the graph already links.",
        },
        {
            "question": "Does the gateway support offline mode?",
            "why": "A useful test: when evidence is missing, the answer should say so.",
        },
    ],
    "scripted": [
        {
            "keywords": ["session", "revoke", "revoked", "create", "find", "expire", "expired"],
            "message": {
                "role": "assistant",
                "status": "ok",
                "meta": "Based on Revision 1",
                "text": (
                    "SessionController keeps sessions in an in-memory map [[1]]. createSession() "
                    "builds an ACTIVE Session with a new UUID and stores it [[2]], findSession() "
                    "returns it by id or null [[3]], and revokeSession() replaces it with a copy "
                    "in state REVOKED [[4]]."
                ),
                "citations": [
                    _cite(1, "gateway/api/SessionController.kt", "7-24", "SessionController",
                          "The controller owns an in-memory sessions map."),
                    _cite(2, "gateway/api/SessionController.kt", "10-15", "createSession",
                          "Creates an ACTIVE Session with a random UUID."),
                    _cite(3, "gateway/api/SessionController.kt", "17", "findSession",
                          "Returns the session by id or null."),
                    _cite(4, "gateway/api/SessionController.kt", "19-23", "revokeSession",
                          "Stores a copy with state REVOKED."),
                ],
            },
        },
        {
            "keywords": ["graphql", "schema", "query", "mutation", "resolver"],
            "message": {
                "role": "assistant",
                "status": "ok",
                "meta": "Based on Revision 1",
                "text": (
                    "Schema.sessionResolver() looks up a session through the controller [[1]] "
                    "and createSessionResolver() delegates creation [[2]]. "
                    "schema/session.graphql declares matching Query.session and "
                    "Mutation.createSession fields [[3]]."
                ),
                "citations": [
                    _cite(1, "gateway/graphql/Schema.kt", "6-9", "sessionResolver",
                          "Calls controller.findSession(id)."),
                    _cite(2, "gateway/graphql/Schema.kt", "11-13", "createSessionResolver",
                          "Calls controller.createSession(userId)."),
                    _cite(3, "schema/session.graphql", "14-20", "Query and Mutation",
                          "Declares Query.session and Mutation.createSession."),
                ],
            },
        },
    ],
    "insufficient": {
        "role": "assistant",
        "status": "insufficient_evidence",
        "meta": "No matching evidence",
        "text": (
            "I could not find evidence for that in the Revision 1 subset. Try asking "
            "about session creation, revocation or the GraphQL contract, or open the Explorer "
            "to browse the 8 files in this subset."
        ),
        "citations": [],
    },
}


# --------------------------------------------------------------------------- #
# Organisational memory
# --------------------------------------------------------------------------- #

BILLING_MEMORY = [
    {
        "id": "mem-round-once",
        "title": "Round invoice totals once with Decimal",
        "decision": (
            "Invoice totals are rounded once, at the end of calculate_total(), using "
            "Decimal ROUND_HALF_UP."
        ),
        "rationale": (
            "Rounding each line, or relying on binary floats, produced one-cent "
            "mismatches between the invoice screen and the monthly report. A single "
            "half-up step at the boundary matches the accounting rule and keeps "
            "reporting consistent."
        ),
        "alternatives": (
            "Round every line item before summing (rejected: cumulative drift). "
            "Keep floats and rely on display formatting (rejected: fails "
            "reconciliation checks)."
        ),
        "tags": ["billing", "rounding"],
        "status": "active",
        "author": "Priya Nair",
        "author_initials": "PN",
        "created": "18 Dec 2026, 11:05",
        "updated": "22 Dec 2026, 16:40",
    },
    {
        "id": "mem-tax-table",
        "title": "Keep regional tax rates in one table",
        "decision": (
            "Regional rates live in billing.tax.RATES keyed by a two-letter region "
            "code, and unsupported regions raise TaxRuleError."
        ),
        "rationale": (
            "One table makes rate reviews a single-file change and makes an unknown "
            "region visible to the caller instead of silently charging zero tax."
        ),
        "alternatives": (
            "A module per country (rejected: too many files for a small service). "
            "Default to 0% for unknown regions (rejected: hides configuration "
            "mistakes)."
        ),
        "tags": ["billing", "tax"],
        "status": "active",
        "author": "Priya Nair",
        "author_initials": "PN",
        "created": "18 Dec 2026, 11:20",
        "updated": "21 Dec 2026, 09:48",
    },
    {
        "id": "mem-webhook-verify",
        "title": "Verify Stripe signatures before dispatch",
        "decision": (
            "stripe_webhook checks the Stripe-Signature header with a constant-time "
            "compare and rejects mismatches with HTTP 400 before parsing the event."
        ),
        "rationale": (
            "It prevents forged payment events from changing invoice status, and "
            "rejecting early avoids running dispatch logic on unverified payloads."
        ),
        "alternatives": (
            "Trust payloads from the load balancer (rejected: no shared secret). "
            "Verify after dispatch (rejected: the handler already writes status)."
        ),
        "tags": ["billing", "payments"],
        "status": "active",
        "author": "Daniel Okafor",
        "author_initials": "DO",
        "created": "15 Dec 2026, 14:12",
        "updated": "19 Dec 2026, 10:02",
    },
    {
        "id": "mem-cart-estimate",
        "title": "Browser cart estimate is an approximation",
        "decision": (
            "The browser client keeps its own TAX_RATE while the server total from "
            "calculate_total() remains authoritative."
        ),
        "rationale": (
            "The draft editor needs instant feedback while a line is being edited, "
            "before the invoice is saved. After save, the server total always wins."
        ),
        "alternatives": (
            "Call the API on every cart edit (rejected: latency and request "
            "chatter). Remove the client estimate (deferred: needs a new loading "
            "design for the invoice screen)."
        ),
        "tags": ["web", "tax"],
        "status": "active",
        "author": "Maya Lindholm",
        "author_initials": "ML",
        "created": "11 Dec 2026, 15:30",
        "updated": "18 Dec 2026, 12:15",
    },
    {
        "id": "mem-vendor-parser",
        "title": "Skip static/vendor in parser runs",
        "decision": (
            "Third-party bundles under static/vendor/ are excluded from parsing and "
            "kept out of documentation and graph totals."
        ),
        "rationale": (
            "Vendored bundles added thousands of low-value symbols and slowed every "
            "re-index. The trade-off is that legacy_report.js is not represented in "
            "the graph."
        ),
        "alternatives": (
            "Parse vendor files and filter them in the UI (slower and heavier index). "
            "Parse only on demand (no historical snapshot support)."
        ),
        "tags": ["parser", "legacy"],
        "status": "archived",
        "author": "Daniel Okafor",
        "author_initials": "DO",
        "created": "09 Dec 2026, 09:05",
        "updated": "14 Dec 2026, 17:26",
    },
]

MOBILE_MEMORY = [
    {
        "id": "mem-mobile-session-store",
        "title": "Sessions live in memory for Revision 1",
        "decision": (
            "SessionController keeps sessions in a process-local mutableMapOf until "
            "the multi-instance rollout."
        ),
        "rationale": (
            "The first mobile release runs as a single service instance, so an "
            "in-memory map is enough to prove the session flow without adding "
            "storage infrastructure."
        ),
        "alternatives": (
            "Redis-backed store (deferred until the second instance is added). "
            "Persist sessions in the relational database (rejected for Revision 1: "
            "extra migrations for no user-visible gain)."
        ),
        "tags": ["sessions", "storage"],
        "status": "active",
        "author": "Arun Menon",
        "author_initials": "AM",
        "created": "Yesterday, 17:50",
        "updated": "Yesterday, 18:22",
    },
    {
        "id": "mem-mobile-graphql-contract",
        "title": "GraphQL schema mirrors session states",
        "decision": (
            "The SessionState enum in schema/session.graphql must list the same "
            "values as the Kotlin enum: ACTIVE, REVOKED and EXPIRED."
        ),
        "rationale": (
            "Keeping the SDL and domain enum aligned lets resolvers return the state "
            "directly and gives the TypeScript client a closed union type."
        ),
        "alternatives": (
            "Map states to free-form strings in the resolvers (rejected: loses "
            "schema validation). Expose only ACTIVE/REVOKED (rejected: expiry is "
            "already modelled in the domain)."
        ),
        "tags": ["graphql", "sessions"],
        "status": "active",
        "author": "Arun Menon",
        "author_initials": "AM",
        "created": "Yesterday, 17:58",
        "updated": "Yesterday, 18:20",
    },
    {
        "id": "mem-mobile-rest-sessions",
        "title": "Start with REST before the GraphQL contract",
        "decision": (
            "The first client prototype called REST session endpoints before the "
            "GraphQL schema and resolver layer landed."
        ),
        "rationale": (
            "The prototype needed a working client quickly. Once the GraphQL "
            "contract existed, the team standardised on it and retired this plan."
        ),
        "alternatives": (
            "Keep both REST and GraphQL session endpoints (rejected: duplicate "
            "surface to test and document)."
        ),
        "tags": ["api", "legacy"],
        "status": "archived",
        "author": "Leila Haddad",
        "author_initials": "LH",
        "created": "17 Dec 2026, 10:15",
        "updated": "Yesterday, 16:05",
    },
]

MEMORY_AGENT_NOTE = [
    {
        "title": "Labelled organisational source",
        "text": "Agents retrieve memory entries alongside code chunks and present them separately, clearly labelled as team memory.",
    },
    {
        "title": "Never code evidence",
        "text": "A memory entry explains why a choice was made; it is never presented as a citation for what the code does.",
    },
    {
        "title": "Archived stays auditable",
        "text": "Archived entries are excluded from retrieval but kept in the project for the audit trail and can be restored.",
    },
]
