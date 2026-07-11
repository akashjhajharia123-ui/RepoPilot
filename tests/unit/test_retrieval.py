from app.models import CodeChunk, CodeDocument, Repository, RepositorySnapshot
from app.retrieval.hybrid import hybrid_retrieve
from app.retrieval.lexical import lexical_search
from app.services.indexing_service import index_snapshot


def _index_tmp_repo(db, tmp_repo):
    repo = Repository(source_type="local", source_uri=str(tmp_repo), display_name="t")
    db.add(repo)
    db.flush()
    snapshot = RepositorySnapshot(repository_id=repo.id, snapshot_path=str(tmp_repo))
    db.add(snapshot)
    db.commit()
    index_snapshot(db, snapshot)
    return snapshot


def test_lexical_search_finds_matching_symbol(db, tmp_repo):
    snapshot = _index_tmp_repo(db, tmp_repo)
    chunks = db.query(CodeChunk).join(CodeDocument).filter(CodeDocument.snapshot_id == snapshot.id).all()
    hits = lexical_search("add function", chunks, top_k=5)
    assert hits
    assert any(h.chunk.symbol_name == "add" for h in hits)


def test_hybrid_retrieve_returns_bounded_and_deduplicated_results(db, tmp_repo):
    snapshot = _index_tmp_repo(db, tmp_repo)
    chunks = db.query(CodeChunk).join(CodeDocument).filter(CodeDocument.snapshot_id == snapshot.id).all()
    results = hybrid_retrieve("add two numbers", chunks, top_k=3)
    ids = [r.chunk.id for r in results]
    assert len(ids) == len(set(ids))  # no duplicates
    assert len(results) <= 3


def test_hybrid_retrieve_context_budget_enforced(db, tmp_repo):
    (tmp_repo / "big.py").write_text("x = 1\n" * 5000)
    snapshot = _index_tmp_repo(db, tmp_repo)
    chunks = db.query(CodeChunk).join(CodeDocument).filter(CodeDocument.snapshot_id == snapshot.id).all()
    results = hybrid_retrieve("x", chunks, top_k=50)
    total_chars = sum(len(r.chunk.content) for r in results)
    from app.core.config import settings

    assert total_chars <= settings.context_max_chars + 5000  # allow one chunk over budget by design
