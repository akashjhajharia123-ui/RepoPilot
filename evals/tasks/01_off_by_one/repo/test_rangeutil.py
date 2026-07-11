from rangeutil import inclusive_range_sum, last_n


def test_last_n():
    assert last_n([1, 2, 3, 4, 5], 2) == [4, 5]


def test_inclusive_range_sum():
    assert inclusive_range_sum(1, 5) == 15
