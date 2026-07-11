from app.retrieval.embeddings import FakeDeterministicEmbedder, cosine_similarity


def test_fake_embedder_is_deterministic():
    embedder = FakeDeterministicEmbedder()
    assert embedder.embed("hello world") == embedder.embed("hello world")


def test_fake_embedder_similar_text_scores_higher_than_unrelated():
    embedder = FakeDeterministicEmbedder()
    a = embedder.embed("database connection pool timeout")
    b = embedder.embed("connection pool timeout database")
    c = embedder.embed("banana smoothie recipe")
    assert cosine_similarity(a, b) > cosine_similarity(a, c)
