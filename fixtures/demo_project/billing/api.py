"""HTTP handlers for the billing service."""

from decimal import Decimal

from .invoice import Invoice, build_invoice
from .tax import rate_for


def get_invoice(number: str) -> dict:
    """Serialise an invoice for the API response."""
    invoice = build_invoice(number, "cust-1", [("SKU-1", 2, Decimal("9.99"))])
    return serialize_invoice(invoice)


def serialize_invoice(invoice: Invoice) -> dict:
    return {
        "number": invoice.number,
        "customer_id": invoice.customer_id,
        "subtotal": str(invoice.subtotal),
        "total": str(invoice.total),
        "items": [
            {"sku": item.sku, "quantity": item.quantity, "total": str(item.subtotal)}
            for item in invoice.items
        ],
    }


def quote(sku: str, quantity: int, unit_price: Decimal, category: str) -> Decimal:
    """Quote a price including tax for a single line."""
    from .invoice import LineItem

    item = LineItem(sku=sku, quantity=quantity, unit_price=unit_price)
    rate = rate_for(category)
    return item.subtotal * (Decimal("1") + rate)


ROUTES = {
    "GET /invoices/<number>": get_invoice,
    "POST /invoices": serialize_invoice,
}
