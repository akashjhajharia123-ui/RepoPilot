from app.indexing.ignore_rules import is_ignored_dir, is_ignored_file


def test_ignores_common_directories():
    assert is_ignored_dir(".git")
    assert is_ignored_dir("node_modules")
    assert is_ignored_dir("__pycache__")
    assert not is_ignored_dir("src")


def test_ignores_secret_like_files():
    assert is_ignored_file(".env", [])
    assert is_ignored_file("id_rsa", [])
    assert is_ignored_file("my_secret_key.txt", [])
    assert not is_ignored_file("main.py", [])


def test_extra_repopilotignore_patterns_apply():
    assert is_ignored_file("generated.g.py", ["*.g.py"])
