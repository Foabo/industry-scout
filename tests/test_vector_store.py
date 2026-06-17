import json

from industry_scout.vector_store import append_documents, query_documents, VectorDocument


def test_vector_store_returns_relevant_document(tmp_path):
    store = tmp_path / "store.jsonl"
    append_documents(
        store,
        [
            VectorDocument(id="a", text="thermal payload calibration inspection drone", metadata={"level": "C"}),
            VectorDocument(id="b", text="liquid cooling manifold data center", metadata={"level": "B"}),
        ],
    )
    results = query_documents(store, "inspection payload", limit=1)
    assert results[0]["id"] == "a"

