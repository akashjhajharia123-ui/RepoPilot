from pkg.validators import is_valid_discount


def apply_discount(price, percent):
    """Apply a percentage discount to price after validating it."""
    if not is_valid_discount(percent):
        raise ValueError("invalid discount percent")
    return price - (price * percent / 100)
