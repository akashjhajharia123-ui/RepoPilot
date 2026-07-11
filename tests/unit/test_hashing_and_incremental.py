from app.indexing.hashing import content_hash
from app.models import CodeDocument, Repository, RepositorySnapshot
from app.services.indexing_service import index_snapshot


def test_content_hash_is_deterministic():
    assert content_hash("hello") == content_hash("hello")
    assert content_hash("hello") != content_hash("world")


def test_incremental_indexing_skips_unchanged_files(db, tmp_repo):
    repo = Repository(source_type="local", source_uri=str(tmp_repo), display_name="t")
    db.add(repo)
    db.flush()
    snapshot = RepositorySnapshot(repository_id=repo.id, snapshot_path=str(tmp_repo))
    db.add(snapshot)
    db.commit()

    index_snapshot(db, snapshot)
    first_docs = {d.path: d.id for d in db.query(CodeDocument).all()}
    assert first_docs

    # re-index without changes: document IDs should be stable (no delete+recreate)
    index_snapshot(db, snapshot)
    second_docs = {d.path: d.id for d in db.query(CodeDocument).all()}
    assert first_docs == second_docs


def test_incremental_indexing_picks_up_changed_content(db, tmp_repo):
    repo = Repository(source_type="local", source_uri=str(tmp_repo), display_name="t")
    db.add(repo)
    db.flush()
    snapshot = RepositorySnapshot(repository_id=repo.id, snapshot_path=str(tmp_repo))
    db.add(snapshot)
    db.commit()

    index_snapshot(db, snapshot)
    doc = db.query(CodeDocument).filter(CodeDocument.path == "main.py").one()
    old_hash = doc.content_hash

    (tmp_repo / "main.py").write_text("def add(a, b):\n    return a + b + 1\n")
    index_snapshot(db, snapshot)
    db.refresh(doc)
    assert doc.content_hash != old_hash
