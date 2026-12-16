from app.db.session import SessionLocal
from app.rag.retriever import PolicyRetriever, chunk_text, tokenize


def test_tokenize_drops_stopwords():
    assert tokenize("The FSSAI licence is required for food") == ["fssai", "licence", "require", "food"]


def test_retrieves_relevant_policy(client):
    db = SessionLocal()
    try:
        top = PolicyRetriever.search(db, "vape pen e-liquid nicotine", k=3)
        assert top[0].code == "TL-TOB-01"
        food = PolicyRetriever.search(db, "homemade mango pickle no fssai licence", k=3)
        assert "TL-FOOD-01" in [h.code for h in food]
        assert len({h.code for h in top}) == len(top)  # one hit per policy
    finally:
        db.close()


def test_chunker_respects_size_and_overlap():
    text = "\n\n".join(["Sentence number %d is here. " % i * 10 for i in range(20)])
    chunks = chunk_text(text, size=400, overlap=50)
    assert all(len(c) <= 400 for c in chunks)
    assert len(chunks) > 5
