"""Billing domain models."""

from dataclasses import dataclass, field
from decimal import Decimal

from .tax import apply_tax


@dataclass
class LineItem:
    """A single chargeable row on an invoice."""

    sku: str
    quantity: int
    unit_price: Decimal

    @property
    def subtotal(self) -> Decimal:
        return self.unit_price * self.quantity


@dataclass
class Invoice:
    """An invoice aggregating line items for one customer."""

    number: str
    customer_id: str
    items: list[LineItem] = field(default_factory=list)

    def add_item(self, item: LineItem) -> None:
        self.items.append(item)

    @property
    def subtotal(self) -> Decimal:
        return sum((item.subtotal for item in self.items), Decimal("0"))

    @property
    def total(self) -> Decimal:
        return apply_tax(self.subtotal)


def build_invoice(number: str, customer_id: str, rows: list[tuple]) -> Invoice:
    """Create an invoice from raw ``(sku, quantity, unit_price)`` rows."""
    invoice = Invoice(number=number, customer_id=customer_id)
    for sku, quantity, unit_price in rows:
        invoice.add_item(LineItem(sku=sku, quantity=quantity, unit_price=unit_price))
    return invoice
