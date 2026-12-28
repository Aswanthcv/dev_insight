"""Phase 3 sample data: Explorer, Digital twin and Architecture previews.

Like ``sample_data.py`` this module is pure illustration: it does not import
Django models, touch the database or read any real project. The preview views
serialise the parts the browser needs and render the rest with Django
templates. Ready, rebuilding and draft projects each get data that matches
their lifecycle state.
"""
from __future__ import annotations

SYMBOL_KIND_LABELS = {
    "class": "Class",
    "function": "Function",
    "method": "Method",
    "const": "Constant",
    "interface": "Interface",
    "type": "Type",
    "enum": "Enum",
    "route": "Route",
    "module": "Module",
}

FILE_KIND_LABELS = {
    "source": "Source",
    "document": "Document",
    "config": "Config",
    "manifest": "Manifest",
    "other": "Other",
}

EDGE_TYPES: list[dict] = [
    {"key": "CONTAINS", "label": "Contains", "verb": "contains"},
    {"key": "IMPORTS", "label": "Imports", "verb": "imports"},
    {"key": "CALLS", "label": "Calls", "verb": "calls"},
    {"key": "INHERITS", "label": "Inherits", "verb": "inherits from"},
    {"key": "DEPENDS_ON", "label": "Depends on", "verb": "depends on"},
    {"key": "DEFINES_ROUTE", "label": "Defines route", "verb": "defines route"},
    {"key": "REFERENCES", "label": "References", "verb": "references"},
]
EDGE_TYPE_META = {item["key"]: item for item in EDGE_TYPES}


def _sym(name, kind, start, end, signature="", doc=""):
    """One code symbol; line numbers are validated against the sample code."""
    return {
        "name": name,
        "kind": kind,
        "kind_label": SYMBOL_KIND_LABELS.get(kind, kind.title()),
        "start": start,
        "end": end,
        "signature": signature,
        "doc": doc,
    }


def _file(
    path,
    *,
    language,
    lang,
    lang_class,
    kind,
    size,
    code,
    summary,
    symbols=(),
    points=(),
    parse_status="parsed",
    parse_label="Parsed",
    parse_class="ok",
):
    lines = code.strip("\n").splitlines()
    file_name = path.rsplit("/", 1)[-1]
    module = path.rsplit(".", 1)[0].replace("/", ".")
    sym_rows = []
    for symbol in symbols:
        item = dict(symbol)
        item["id"] = f"{path}:{item['name']}"
        item["qualified_name"] = f"{module}.{item['name']}"
        item["file_path"] = path
        sym_rows.append(item)
    explain_points = list(points)
    if not explain_points:
        if sym_rows:
            names = ", ".join(symbol["name"] for symbol in sym_rows[:3])
            explain_points.append(
                f"Defines {len(sym_rows)} symbol{'s' if len(sym_rows) != 1 else ''}: {names}."
            )
        explain_points.append(
            f"Parsed as {language}. Static analysis only reads the file; nothing is executed."
        )
    return {
        "id": path,
        "path": path,
        "name": file_name,
        "dir": path.rsplit("/", 1)[0] if "/" in path else "",
        "language": language,
        "lang": lang,
        "lang_class": lang_class,
        "kind": kind,
        "kind_label": FILE_KIND_LABELS.get(kind, kind.title()),
        "size": size,
        "line_count": len(lines),
        "lines": lines,
        "parse_status": parse_status,
        "parse_label": parse_label,
        "parse_class": parse_class,
        "summary": summary,
        "explain_points": explain_points,
        "symbols": sym_rows,
    }


# --------------------------------------------------------------------------- #
# Billing Service (ready, Revision 3)
# --------------------------------------------------------------------------- #

BILLING_README = _file(
    "README.md",
    language="Markdown",
    lang="MD",
    lang_class="md",
    kind="document",
    size="3.1 KB",
    code='''
# Billing Service

Billing service repository.

## Modules

- `billing/invoice.py` builds invoice lines and totals.
- `billing/tax.py` resolves regional tax rates.
- `billing/stripe_webhook.py` handles payment events.
- `web/` holds the browser client for the invoice screen.

## Local workflow

1. Install Python dependencies from `requirements.txt`.
2. Run `python manage.py migrate` and start the API.
3. Serve `web/` through the local static server.

Analysis in DevInsight is static: files are parsed and linked, never executed.
''',
    summary=(
        "Repository orientation for the billing service: where invoices, "
        "tax rules, webhook handling and the browser client live."
    ),
    points=[
        "Lists the four main modules and what each one is responsible for.",
        "Notes that DevInsight analysis is static and never runs the code.",
    ],
)

BILLING_INIT = _file(
    "billing/__init__.py",
    language="Python",
    lang="PY",
    lang_class="py",
    kind="source",
    size="1.2 KB",
    code='''
"""Billing package public exports."""

from .invoice import calculate_total
from .reporting import build_monthly_report

__all__ = [
    "build_monthly_report",
    "calculate_total",
]
''',
    summary=(
        "Package entry point that re-exports the total calculator and the "
        "monthly report builder so callers can import them from billing."
    ),
)

BILLING_INVOICE = _file(
    "billing/invoice.py",
    language="Python",
    lang="PY",
    lang_class="py",
    kind="source",
    size="6.2 KB",
    code='''
"""Invoice line assembly and total calculation."""

from django.utils import timezone
from dateutil.parser import parse as parse_date

from .models import InvoiceRecord, LineItem
from .rounding import round_half_up
from .tax import calculate_tax

DEFAULT_CURRENCY = "GBP"


class Invoice:
    """A draft invoice with priced line items."""

    def __init__(self, customer, currency=DEFAULT_CURRENCY):
        self.customer = customer
        self.currency = currency
        self.lines = []
        self.issued_at = timezone.now()

    def add_line(self, description, quantity, unit_price):
        self.lines.append(LineItem(description, quantity, unit_price))

    def total(self):
        return calculate_total(self.lines)


def apply_discount(items, percent):
    """Apply a percentage discount to every line before tax."""
    factor = (100 - percent) / 100
    return [item.with_price(item.unit_price * factor) for item in items]


def calculate_total(items, region="GB", discount=0):
    """Return the invoice total after discount, tax and rounding."""
    if discount:
        items = apply_discount(items, discount)
    subtotal = sum(item.amount() for item in items)
    tax = calculate_tax(subtotal, region)
    return round_half_up(subtotal + tax, 2)


def build_invoice_lines(record):
    """Turn a stored invoice record into display rows."""
    issued = parse_date(record.issued_at) if record.issued_at else None
    return [
        {
            "description": item.description,
            "amount": item.amount(),
            "issued": issued,
        }
        for item in record.items
    ]
''',
    summary=(
        "Creates draft invoices, applies optional discounts and calculates the "
        "taxed total through the shared tax and rounding helpers."
    ),
    symbols=[
        _sym("Invoice", "class", 13, 26, "class Invoice(customer, currency='GBP')",
             "A draft invoice with priced line items."),
        _sym("Invoice.add_line", "method", 22, 23, "add_line(description, quantity, unit_price)",
             "Append a priced line to the draft."),
        _sym("Invoice.total", "method", 25, 26, "total()", "Calculate the draft total."),
        _sym("apply_discount", "function", 29, 32, "apply_discount(items, percent)",
             "Discount every line before tax."),
        _sym("calculate_total", "function", 35, 41, "calculate_total(items, region='GB', discount=0)",
             "Return the invoice total after discount, tax and rounding."),
        _sym("build_invoice_lines", "function", 44, 54, "build_invoice_lines(record)",
             "Format stored invoice rows for display."),
    ],
    points=[
        "The public entry point is calculate_total(), which applies discounts, "
        "delegates tax to billing.tax and rounds once at the end.",
        "Invoice is a light in-memory draft object; persistence happens through "
        "InvoiceRecord in billing.models.",
        "build_invoice_lines() is display-only and parses ISO dates with dateutil.",
    ],
)

BILLING_TAX = _file(
    "billing/tax.py",
    language="Python",
    lang="PY",
    lang_class="py",
    kind="source",
    size="4.6 KB",
    code='''
"""Regional tax rates for invoice totals."""

from decimal import Decimal

from .rounding import round_half_up


class TaxRuleError(ValueError):
    """Raised when a region has no configured tax rate."""


class TaxRegion:
    """A regional rate with an inclusive flag."""

    def __init__(self, code, rate, inclusive=False):
        self.code = code
        self.rate = Decimal(str(rate))
        self.inclusive = inclusive


RATES = {
    "GB": TaxRegion("GB", 0.20),
    "DE": TaxRegion("DE", 0.19),
    "US": TaxRegion("US", 0.08),
}


def rate_for_region(region):
    """Return the configured rate for a two-letter region code."""
    try:
        return RATES[region.upper()]
    except KeyError as exc:
        raise TaxRuleError(f"Unknown tax region: {region}") from exc


def calculate_tax(amount, region="GB"):
    """Calculate tax for an amount, rounding once at the end."""
    if amount <= 0:
        return Decimal("0.00")
    rule = rate_for_region(region)
    legacy = getattr(legacy_tax_tables, region, None)
    return round_half_up(Decimal(amount) * rule.rate, 2)
''',
    summary=(
        "Holds the small regional rate table and converts a taxable amount into "
        "tax using half-up rounding."
    ),
    symbols=[
        _sym("TaxRuleError", "class", 8, 9, "class TaxRuleError(ValueError)",
             "Raised when a region has no configured tax rate."),
        _sym("TaxRegion", "class", 12, 18, "class TaxRegion(code, rate, inclusive=False)",
             "A regional rate with an inclusive flag."),
        _sym("rate_for_region", "function", 28, 33, "rate_for_region(region)",
             "Look up a configured rate by region code."),
        _sym("calculate_tax", "function", 36, 42, "calculate_tax(amount, region='GB')",
             "Calculate tax for an amount, rounding once at the end."),
    ],
    points=[
        "Rates live in one dictionary (GB 20%, DE 19%, US 8%); unknown regions "
        "raise TaxRuleError instead of silently defaulting.",
        "calculate_tax() returns a Decimal and delegates rounding to "
        "round_half_up() so tax is rounded the same way as totals.",
        "The legacy_tax_tables lookup is a migration hook; it is not resolved "
        "to a known import and is marked inferred in the digital twin.",
    ],
)

BILLING_ROUNDING = _file(
    "billing/rounding.py",
    language="Python",
    lang="PY",
    lang_class="py",
    kind="source",
    size="1.4 KB",
    code='''
"""Deterministic half-up rounding for money values."""

from decimal import Decimal, ROUND_HALF_UP


def round_half_up(value, places=2):
    """Round a number half-up and return a Decimal."""
    quantum = Decimal(1).scaleb(-places)
    return Decimal(str(value)).quantize(quantum, rounding=ROUND_HALF_UP)


def format_money(value, currency="GBP"):
    """Format a Decimal for display in invoice tables."""
    return f"{currency} {round_half_up(value):,.2f}"
''',
    summary=(
        "Tiny money helper used by invoice and tax code. It rounds half-up on "
        "Decimal values and formats amounts for tables."
    ),
    symbols=[
        _sym("round_half_up", "function", 6, 9, "round_half_up(value, places=2)",
             "Round a number half-up and return a Decimal."),
        _sym("format_money", "function", 12, 14, "format_money(value, currency='GBP')",
             "Format a Decimal for display in invoice tables."),
    ],
    points=[
        "Uses Decimal.quantize with ROUND_HALF_UP so invoices never drift through "
        "binary floating point.",
        "Both the invoice total and the tax helper call round_half_up().",
    ],
)

BILLING_MODELS = _file(
    "billing/models.py",
    language="Python",
    lang="PY",
    lang_class="py",
    kind="source",
    size="4.2 KB",
    code='''
"""Database records for invoices and their line items."""

from django.db import models


class Customer(models.Model):
    """A billing contact stored with a default currency."""

    name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    default_currency = models.CharField(max_length=3, default="GBP")


class InvoiceRecord(models.Model):
    """Persisted invoice header linked to a customer."""

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT)
    issued_at = models.DateTimeField()
    status = models.CharField(max_length=16, default="draft")
    items = models.JSONField(default=list)


class LineItem:
    """A priced line on an invoice before persistence."""

    def __init__(self, description, quantity, unit_price):
        self.description = description
        self.quantity = quantity
        self.unit_price = unit_price

    def amount(self):
        return self.quantity * self.unit_price

    def with_price(self, unit_price):
        return LineItem(self.description, self.quantity, unit_price)
''',
    summary=(
        "Django models for customers and persisted invoices, plus an in-memory "
        "LineItem helper that prices quantities."
    ),
    symbols=[
        _sym("Customer", "class", 6, 11, "class Customer(models.Model)",
             "A billing contact stored with a default currency."),
        _sym("InvoiceRecord", "class", 14, 20, "class InvoiceRecord(models.Model)",
             "Persisted invoice header linked to a customer."),
        _sym("LineItem", "class", 23, 35, "class LineItem(description, quantity, unit_price)",
             "A priced line on an invoice before persistence."),
        _sym("LineItem.amount", "method", 31, 32, "amount()", "Quantity multiplied by unit price."),
    ],
    points=[
        "InvoiceRecord keeps line items in a JSON field and protects customers "
        "from deletion while invoices reference them.",
        "LineItem.with_price() returns a copy, which is what apply_discount() "
        "uses when a discount is applied.",
    ],
)

BILLING_URLS = _file(
    "billing/urls.py",
    language="Python",
    lang="PY",
    lang_class="py",
    kind="source",
    size="1.9 KB",
    code='''
"""Billing API routes for the billing service."""

from django.urls import path

from . import reporting, stripe_webhook
from .invoice import calculate_total

urlpatterns = [
    path("invoices/create/", calculate_total, name="invoice-create"),
    path("invoices/summary/", reporting.build_monthly_report, name="invoice-summary"),
    path("reports/monthly/", reporting.build_monthly_report, name="monthly-report"),
    path("webhooks/stripe/", stripe_webhook.stripe_webhook, name="stripe-webhook"),
]
''',
    summary=(
        "URL map that wires invoice creation, monthly summaries and the Stripe "
        "webhook endpoint to their handlers."
    ),
    symbols=[
        _sym("urlpatterns", "const", 8, 13, "urlpatterns = [...]",
             "Django URL patterns exposed by the billing package."),
    ],
    points=[
        "Four routes are declared: create, summary, monthly report and the Stripe webhook.",
        "The webhook view is owned by billing.stripe_webhook; the other patterns point at invoice and reporting helpers.",
    ],
)

BILLING_APP_JS = _file(
    "web/app.js",
    language="JavaScript",
    lang="JS",
    lang_class="js",
    kind="source",
    size="4.8 KB",
    code='''
// Billing screen controller for the web client.

import { fetchInvoice } from './api.js';
import { recalculateCart, addLineItem } from './cart.js';

const state = {
  invoice: null,
  filter: 'all',
  currency: 'GBP',
};

export function formatMoney(amount, currency = state.currency) {
  return new Intl.NumberFormat('en-GB', {
    style: 'currency',
    currency,
  }).format(amount);
}

export function renderInvoiceRow(row) {
  const tr = document.createElement('tr');
  tr.dataset.id = row.id;
  tr.innerHTML = `
    <td>${row.description}</td>
    <td>${formatMoney(row.amount)}</td>
    <td><span class="status status--${row.status}">${row.status}</span></td>
  `;
  return tr;
}

export function bindFilters(root) {
  const select = root.querySelector('[data-filter]');
  if (!select) return;
  select.addEventListener('change', (event) => {
    state.filter = event.target.value;
    document.dispatchEvent(new CustomEvent('billing:filter', { detail: state.filter }));
  });
}

export async function initBillingPage(root = document) {
  const table = root.querySelector('[data-invoice-rows]');
  bindFilters(root);
  const invoice = await fetchInvoice(root.dataset.invoiceId);
  state.invoice = invoice;
  invoice.lines.forEach((line) => table.appendChild(renderInvoiceRow(line)));
  const cartTotal = recalculateCart(invoice.lines);
  root.querySelector('[data-cart-total]').textContent = formatMoney(cartTotal);
}
''',
    summary=(
        "Browser controller for the invoice screen: loads one invoice, renders "
        "rows, binds the status filter and shows the cart total."
    ),
    symbols=[
        _sym("state", "const", 6, 10, "const state = { invoice, filter, currency }",
             "Small module-level UI state."),
        _sym("formatMoney", "function", 12, 17, "formatMoney(amount, currency)",
             "Format an amount with Intl.NumberFormat."),
        _sym("renderInvoiceRow", "function", 19, 28, "renderInvoiceRow(row)",
             "Build a table row for one invoice line."),
        _sym("bindFilters", "function", 30, 37, "bindFilters(root)",
             "Listen for changes on the status filter."),
        _sym("initBillingPage", "function", 39, 47, "initBillingPage(root)",
             "Load the invoice and paint the invoice table."),
    ],
    points=[
        "Fetches invoice data through web/api.js and renders rows with a single "
        "table helper.",
        "Status filtering is a CustomEvent; cart totals come from web/cart.js.",
        "User-supplied text is interpolated into innerHTML without escaping; "
        "it should be escaped before rendering.",
    ],
)

BILLING_CART_JS = _file(
    "web/cart.js",
    language="JavaScript",
    lang="JS",
    lang_class="js",
    kind="source",
    size="3.1 KB",
    code='''
// Cart helpers shared by the invoice screen.

import { saveInvoice } from './api.js';

const TAX_RATE = 0.2;

export function recalculateCart(lines) {
  const subtotal = lines.reduce((sum, line) => sum + line.amount, 0);
  return Math.round((subtotal * (1 + TAX_RATE)) * 100) / 100;
}

export function addLineItem(lines, item) {
  const next = lines.concat([{ ...item, amount: item.quantity * item.unitPrice }]);
  saveInvoice({ lines: next });
  return next;
}

export function removeLineItem(lines, id) {
  const next = lines.filter((line) => line.id !== id);
  saveInvoice({ lines: next });
  return next;
}
''',
    summary=(
        "Client-side cart list helpers: recompute a display total, add a priced "
        "line and remove a line while persisting the draft."
    ),
    symbols=[
        _sym("recalculateCart", "function", 7, 10, "recalculateCart(lines)",
             "Return the taxed cart total rounded to two decimals."),
        _sym("addLineItem", "function", 12, 16, "addLineItem(lines, item)",
             "Append a line, save the draft and return the new list."),
        _sym("removeLineItem", "function", 18, 22, "removeLineItem(lines, id)",
             "Remove a line, save the draft and return the new list."),
    ],
    points=[
        "Every mutating helper saves the draft through saveInvoice() from web/api.js.",
        "TAX_RATE is a client-side display estimate; authoritative tax comes from billing.tax on the server.",
    ],
)

BILLING_API_JS = _file(
    "web/api.js",
    language="JavaScript",
    lang="JS",
    lang_class="js",
    kind="source",
    size="3.3 KB",
    code='''
// Thin fetch wrapper for the billing API.

const API_ROOT = '/api';

export async function request(path, options = {}) {
  const response = await fetch(`${API_ROOT}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!response.ok) {
    throw new Error(`Request failed with ${response.status}`);
  }
  return response.json();
}

export function fetchInvoice(invoiceId) {
  return request(`/invoices/${encodeURIComponent(invoiceId)}/`);
}

export function saveInvoice(payload) {
  return request('/invoices/create/', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}
''',
    summary=(
        "Single place where the browser client talks to the billing API: a JSON "
        "request helper plus fetchInvoice and saveInvoice wrappers."
    ),
    symbols=[
        _sym("request", "function", 5, 14, "request(path, options={})",
             "Call the API under /api and decode JSON."),
        _sym("fetchInvoice", "function", 16, 18, "fetchInvoice(invoiceId)",
             "Load one invoice by id."),
        _sym("saveInvoice", "function", 20, 25, "saveInvoice(payload)",
             "POST a draft invoice to the create endpoint."),
    ],
    points=[
        "request() adds the JSON content type, throws on non-2xx responses and decodes JSON.",
        "saveInvoice() posts to /invoices/create/, which corresponds to the invoice-create route in billing/urls.py.",
        "The native fetch call is the only external module used here; it is marked verified in the graph.",
    ],
)

BILLING_REPORTING = _file(
    "billing/reporting.py",
    language="Python",
    lang="PY",
    lang_class="py",
    kind="source",
    size="3.8 KB",
    code='''
"""Monthly invoice reports and summary helpers."""

from collections import defaultdict

import psycopg
from dateutil.relativedelta import relativedelta
from django.utils import timezone

from .invoice import calculate_total
from .tax import calculate_tax

CURRENCY_SYMBOLS = {"GBP": "£", "EUR": "€", "USD": "$"}


def format_currency(amount, currency="GBP"):
    """Format an amount with its currency symbol."""
    symbol = CURRENCY_SYMBOLS.get(currency, currency + " ")
    return f"{symbol}{amount:,.2f}"


def summarise_invoices(rows):
    """Group invoice rows by region and sum their totals."""
    totals = defaultdict(float)
    for row in rows:
        totals[row["region"]] += calculate_total(row["items"], row["region"])
    return dict(totals)


def build_monthly_report(connection, month):
    """Query invoices for a month and return report sections."""
    start = month.replace(day=1)
    end = start + relativedelta(months=1)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT region, items FROM invoices WHERE issued_at >= %s AND issued_at < %s",
            [start, end],
        )
        rows = cursor.fetchall()
    if not rows:
        raise ValueError("No invoices found for the selected month")
    totals = summarise_invoices(rows)
    tax = calculate_tax(sum(totals.values()))
    return {
        "month": timezone.localtime(start).strftime("%Y-%m"),
        "regions": totals,
        "tax": tax,
        "total": sum(totals.values()) + tax,
    }
''',
    summary=(
        "Aggregates invoices into a monthly report: groups rows by region, "
        "recalculates totals and returns a summary with tax."
    ),
    symbols=[
        _sym("format_currency", "function", 15, 18, "format_currency(amount, currency='GBP')",
             "Format an amount with its currency symbol."),
        _sym("summarise_invoices", "function", 21, 26, "summarise_invoices(rows)",
             "Group invoice rows by region and sum their totals."),
        _sym("build_monthly_report", "function", 29, 48, "build_monthly_report(connection, month)",
             "Query invoices for a month and return report sections."),
    ],
    points=[
        "build_monthly_report() queries Postgres through psycopg and computes "
        "the date window with dateutil.relativedelta.",
        "Totals are recalculated with billing.invoice.calculate_total per row and "
        "billing.tax.calculate_tax for the summary.",
        "An empty month raises ValueError; the caller turns that into a friendly message.",
    ],
)

BILLING_STRIPE_WEBHOOK = _file(
    "billing/stripe_webhook.py",
    language="Python",
    lang="PY",
    lang_class="py",
    kind="source",
    size="5.1 KB",
    code='''
"""Stripe webhook verification and event dispatch."""

import hashlib
import hmac
import json

import stripe
from django.conf import settings
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .invoice import calculate_total
from .models import InvoiceRecord

WEBHOOK_TOLERANCE = 300


class WebhookEvent:
    """A verified event ready for dispatch."""

    def __init__(self, event_id, event_type, payload):
        self.event_id = event_id
        self.event_type = event_type
        self.payload = payload


def verify_signature(payload, signature, secret):
    """Verify the Stripe signature using a constant-time compare."""
    expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def handle_failed_payment(invoice_id):
    """Recompute the outstanding total after a failed payment."""
    invoice = InvoiceRecord.objects.get(pk=invoice_id)
    invoice.status = "payment_failed"
    invoice.save(update_fields=["status"])
    return calculate_total(invoice.items)


def dispatch_event(event):
    """Route a verified webhook event to its handler."""
    if event.event_type == "invoice.payment_failed":
        return handle_failed_payment(event.payload["invoice_id"])
    return {"ignored": event.event_type}


@csrf_exempt
@require_POST
def stripe_webhook(request):
    """HTTP entry point for Stripe webhook deliveries."""
    body = request.body
    signature = request.headers.get("Stripe-Signature", "")
    if not verify_signature(body, signature, settings.STRIPE_WEBHOOK_SECRET):
        return HttpResponse("Invalid signature", status=400)
    event = stripe.Webhook.construct_event(body, signature, settings.STRIPE_WEBHOOK_SECRET)
    result = dispatch_event(WebhookEvent(event["id"], event["type"], event["data"]["object"]))
    return HttpResponse(json.dumps(result), content_type="application/json")
''',
    summary=(
        "Verifies incoming Stripe webhooks, routes failed-payment events and "
        "recomputes the affected invoice through the shared total calculator."
    ),
    symbols=[
        _sym("WebhookEvent", "class", 19, 25, "class WebhookEvent(event_id, event_type, payload)",
             "A verified event ready for dispatch."),
        _sym("verify_signature", "function", 28, 31, "verify_signature(payload, signature, secret)",
             "Verify a signature with a constant-time compare."),
        _sym("handle_failed_payment", "function", 34, 39, "handle_failed_payment(invoice_id)",
             "Mark an invoice failed and recalculate its total."),
        _sym("dispatch_event", "function", 42, 46, "dispatch_event(event)",
             "Route a verified event to its handler."),
        _sym("stripe_webhook", "function", 51, 59, "stripe_webhook(request)",
             "HTTP entry point for Stripe webhook deliveries."),
    ],
    points=[
        "verify_signature() compares an HMAC-SHA256 digest in constant time.",
        "The stripe SDK is used by stripe_webhook() to construct the verified event; "
        "the handler itself only reads the decoded payload.",
        "handle_failed_payment() recalculates the outstanding total with "
        "billing.invoice.calculate_total() after marking the record failed.",
    ],
)

BILLING_FILES = sorted(
    [
        BILLING_README,
        BILLING_INIT,
        BILLING_INVOICE,
        BILLING_TAX,
        BILLING_ROUNDING,
        BILLING_MODELS,
        BILLING_URLS,
        BILLING_REPORTING,
        BILLING_STRIPE_WEBHOOK,
        BILLING_APP_JS,
        BILLING_CART_JS,
        BILLING_API_JS,
    ],
    key=lambda item: item["path"],
)
