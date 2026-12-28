"""Reporting helpers used by the billing dashboard."""

from decimal import Decimal

from .invoice import Invoice


def total_invoiced(invoices: list[Invoice]) -> Decimal:
    """Sum the totals of a batch of invoices."""
    return sum((inv.total for inv in invoices), Decimal("0"))


def average_line_value(invoice: Invoice) -> Decimal:
    if not invoice.items:
        return Decimal("0.00")
    return (invoice.subtotal / len(invoice.items)).quantize(Decimal("0.01"))


def group_by_customer(invoices: list[Invoice]) -> dict:
    grouped: dict[str, list[Invoice]] = {}
    for invoice in invoices:
        grouped.setdefault(invoice.customer_id, []).append(invoice)
    return grouped
