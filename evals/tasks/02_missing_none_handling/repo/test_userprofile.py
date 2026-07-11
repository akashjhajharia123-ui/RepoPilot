from userprofile import format_display_name


def test_uses_nickname_when_present():
    assert format_display_name("Jane", "Doe", "jj") == "Jj"


def test_falls_back_to_full_name_when_nickname_missing():
    assert format_display_name("Jane", "Doe", None) == "Jane Doe"
