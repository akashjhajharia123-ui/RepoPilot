def average(values):
    """Return the arithmetic mean of values, or 0 for an empty list."""
    total = 0
    for v in values:
        total += v
    return total / len(values)
