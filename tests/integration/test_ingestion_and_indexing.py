from app.services.indexing_service import index_snapshot
from app.services.ingestion_service import ingest_local_repository


def test_ingest_local_repository_copies_and_preserves_original(db, tmp_repo):
    original_content = (tmp_repo / "main.py").read_text()
    repository, snapshot = ingest_local_repository(db, path=str(tmp_repo), display_name="demo")

    assert repository.id
    assert snapshot.snapshot_path != str(tmp_repo)
    assert (tmp_repo / "main.py").read_text() == original_content  # untouched

    snapshot = index_snapshot(db, snapshot)
    assert snapshot.status == "indexed"
    assert snapshot.file_count >= 2
    assert "python" in snapshot.language_summary
