import pytest

from pkg.service import apply_discount


def test_valid_discount():
    assert apply_discount(100, 10) == 90


def test_rejects_negative_discount():
    with pytest.raises(ValueError):
        apply_discount(100, -5)
