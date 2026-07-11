from stringutils import word_counts, wrap_text


def test_word_counts():
    assert word_counts("a b a") == {"a": 2, "b": 1}


def test_wrap_text():
    assert wrap_text("hello world", width=5).startswith("hello")
