from decimal import Decimal


def to_paise(amount: Decimal) -> int:
    """Convert a stored INR amount without silently losing fractional paise."""
    paise = amount * 100
    if not paise.is_finite() or paise != paise.to_integral_value():
        raise ValueError("Expected an exact amount in paise")
    return int(paise)
