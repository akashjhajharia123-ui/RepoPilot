import pytest

from app.indexing.safety import PathSafetyError, safe_resolve


def test_safe_resolve_allows_normal_relative_path(tmp_path):
    (tmp_path / "sub").mkdir()
    result = safe_resolve(tmp_path, "sub/file.py")
    assert result == (tmp_path / "sub" / "file.py").resolve()


def test_safe_resolve_rejects_absolute_path(tmp_path):
    with pytest.raises(PathSafetyError):
        safe_resolve(tmp_path, "/etc/passwd")


def test_safe_resolve_rejects_parent_traversal(tmp_path):
    with pytest.raises(PathSafetyError):
        safe_resolve(tmp_path, "../../etc/passwd")


def test_safe_resolve_rejects_symlink_escape(tmp_path):
    outside = tmp_path.parent / "outside_target.txt"
    outside.write_text("secret")
    link = tmp_path / "escape_link"
    link.symlink_to(outside)
    with pytest.raises(PathSafetyError):
        safe_resolve(tmp_path, "escape_link")
