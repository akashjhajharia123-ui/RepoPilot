from signup import validate_signup


def test_rejects_underage_signup():
    ok, err = validate_signup({"email": "a@b.com", "age": 12})
    assert ok is False
    assert err == "must be at least 13 years old"


def test_accepts_valid_signup():
    ok, err = validate_signup({"email": "a@b.com", "age": 20})
    assert ok is True
    assert err is None
