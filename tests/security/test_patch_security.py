import pytest

from app.sandbox.patch_apply import (
    PatchValidationError,
    apply_patch_in_workspace,
    parse_and_validate_diff,
)

TRAVERSAL_DIFF = """--- a/../../etc/passwd
+++ b/../../etc/passwd
@@ -1,1 +1,1 @@
-root:x:0:0:root:/root:/bin/bash
+pwned:x:0:0:root:/root:/bin/bash
"""

ABSOLUTE_PATH_DIFF = """--- a//etc/passwd
+++ b//etc/passwd
@@ -1,1 +1,1 @@
-root:x:0:0:root:/root:/bin/bash
+pwned:x:0:0:root:/root:/bin/bash
"""


def test_patch_traversal_rejected():
    with pytest.raises(PatchValidationError):
        parse_and_validate_diff(TRAVERSAL_DIFF)


def test_patch_absolute_path_rejected():
    with pytest.raises(PatchValidationError):
        parse_and_validate_diff(ABSOLUTE_PATH_DIFF)


def test_patch_symlink_escape_target_rejected(tmp_path):
    outside = tmp_path.parent / "secret_outside.py"
    outside.write_text("SECRET = 1\n")
    link = tmp_path / "link.py"
    link.symlink_to(outside)

    diff = """--- a/link.py
+++ b/link.py
@@ -1,1 +1,1 @@
-SECRET = 1
+SECRET = 2
"""
    result = apply_patch_in_workspace(tmp_path, diff)
    assert not result.applied
    assert outside.read_text() == "SECRET = 1\n"  # never modified


def test_oversized_patch_rejected(monkeypatch):
    from app.core import config

    monkeypatch.setattr(config.settings, "max_patch_lines", 2)
    big_diff = """--- a/f.py
+++ b/f.py
@@ -1,3 +1,3 @@
-a
-b
-c
+a2
+b2
+c2
"""
    with pytest.raises(PatchValidationError):
        parse_and_validate_diff(big_diff)
