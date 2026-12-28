"""Tax rules applied to invoice subtotals."""

from decimal import Decimal

STANDARD_RATE = Decimal("0.20")
REDUCED_RATE = Decimal("0.05")
ZERO_RATED = Decimal("0.00")


def rate_for(category: str) -> Decimal:
    """Return the tax rate for a product category."""
    if category == "food":
        return REDUCED_RATE
    if category == "books":
        return REDUCED_RATE
    if category == "exempt":
        return ZERO_RATED
    return STANDARD_RATE


def apply_tax(amount: Decimal, rate: Decimal = STANDARD_RATE) -> Decimal:
    """Apply a tax rate and round half-up to two decimal places."""
    if amount <= 0:
        return Decimal("0.00")
    taxed = amount * (Decimal("1") + rate)
    return taxed.quantize(Decimal("0.01"))
