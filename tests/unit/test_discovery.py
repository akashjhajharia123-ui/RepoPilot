from app.indexing.discovery import discover_files


def test_discovers_source_files_and_skips_binaries(tmp_path):
    (tmp_path / "a.py").write_text("print(1)\n")
    (tmp_path / "image.png").write_bytes(b"\x89PNG\x00\x01\x02")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "lib.js").write_text("module.exports = 1;\n")

    files = discover_files(tmp_path)
    relative_paths = {f.relative_path for f in files}

    assert "a.py" in relative_paths
    assert "image.png" not in relative_paths
    assert not any(p.startswith("node_modules") for p in relative_paths)


def test_never_follows_symlinked_files(tmp_path):
    target = tmp_path.parent / "target_secret.py"
    target.write_text("SECRET = 1\n")
    link = tmp_path / "link.py"
    link.symlink_to(target)

    files = discover_files(tmp_path)
    assert all(f.relative_path != "link.py" for f in files)
