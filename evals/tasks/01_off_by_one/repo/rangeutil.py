def last_n(items, n):
    """Return the last n items of a list."""
    return items[len(items) - n:]


def inclusive_range_sum(start, end):
    """Sum integers from start to end, inclusive."""
    total = 0
    for i in range(start, end):
        total += i
    return total
