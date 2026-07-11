import pytest

from app.sandbox.patch_apply import (
    PatchValidationError,
    apply_patch_in_workspace,
    parse_and_validate_diff,
)

VALID_DIFF = """--- a/main.py
+++ b/main.py
@@ -1,2 +1,2 @@
 def add(a, b):
-    return a + b
+    return a + b  # fixed
"""


def test_parse_and_validate_diff_accepts_valid_diff():
    patch = parse_and_validate_diff(VALID_DIFF)
    assert len(patch) == 1


def test_parse_and_validate_diff_rejects_empty():
    with pytest.raises(PatchValidationError):
        parse_and_validate_diff("")


def test_parse_and_validate_diff_rejects_traversal():
    bad = VALID_DIFF.replace("a/main.py", "a/../../etc/passwd").replace("b/main.py", "b/../../etc/passwd")
    with pytest.raises(PatchValidationError):
        parse_and_validate_diff(bad)


def test_parse_and_validate_diff_rejects_absolute_path():
    bad = VALID_DIFF.replace("a/main.py", "a//etc/passwd").replace("b/main.py", "b//etc/passwd")
    with pytest.raises(PatchValidationError):
        parse_and_validate_diff(bad)


def test_parse_and_validate_diff_rejects_too_many_files():
    from app.core.config import settings

    many_files_diff = "\n".join(
        VALID_DIFF.replace("main.py", f"file{i}.py") for i in range(settings.max_patch_files + 2)
    )
    with pytest.raises(PatchValidationError):
        parse_and_validate_diff(many_files_diff)


def test_apply_patch_in_workspace_writes_changed_content(tmp_path):
    (tmp_path / "main.py").write_text("def add(a, b):\n    return a + b\n")
    result = apply_patch_in_workspace(tmp_path, VALID_DIFF)
    assert result.applied
    assert result.changed_files == ["main.py"]
    assert "# fixed" in (tmp_path / "main.py").read_text()


def test_apply_patch_in_workspace_never_writes_outside_workspace(tmp_path):
    escape_diff = VALID_DIFF.replace("main.py", "../escape.py")
    result = apply_patch_in_workspace(tmp_path, escape_diff)
    assert not result.applied
    assert not (tmp_path.parent / "escape.py").exists()
