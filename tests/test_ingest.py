from __future__ import annotations

import hashlib

import fitz
import pytest
from langchain_core.embeddings import Embeddings

from weather_rag.ingest import (
    IngestError,
    MissingIndexError,
    build_faiss_index,
    load_chunks,
    load_vectorstore,
)


class FakeEmbeddings(Embeddings):
    def embed_documents(self, texts):
        return [self._vector(text) for text in texts]

    def embed_query(self, text):
        return self._vector(text)

    @staticmethod
    def _vector(text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        return [byte / 255.0 for byte in digest[:24]]


def _make_pdf(path, pages: list[str]) -> None:
    document = fitz.open()
    for text in pages:
        page = document.new_page()
        page.insert_text((72, 72), text)
    document.save(path)
    document.close()


def test_load_chunks_has_page_and_language_metadata(tmp_path):
    pdf = tmp_path / "sample.pdf"
    _make_pdf(pdf, ["Tunis weather is mild in spring.", "Tozeur is hot in summer."])
    chunks = load_chunks(pdf, "en", chunk_size=200, chunk_overlap=20)
    assert chunks
    assert {chunk.metadata["language"] for chunk in chunks} == {"en"}
    assert {chunk.metadata["source"] for chunk in chunks} == {"sample.pdf"}
    assert {chunk.metadata["page"] for chunk in chunks} == {1, 2}
    assert all(chunk.metadata["chunk_id"].startswith("en-p") for chunk in chunks)


def test_faiss_save_load_round_trip(tmp_path):
    pdf = tmp_path / "sample.pdf"
    _make_pdf(pdf, ["Tunis weather is mild in spring.", "Tozeur is hot in summer."])
    embeddings = FakeEmbeddings()
    index_dir = tmp_path / "idx"
    count = build_faiss_index(pdf, "en", embeddings, index_dir, chunk_size=200, chunk_overlap=20)
    assert count > 0
    assert (index_dir / "index.faiss").exists()
    vectorstore = load_vectorstore(index_dir, embeddings)
    results = vectorstore.similarity_search("Tell me about Tozeur", k=2)
    assert results
    assert "page" in results[0].metadata
    assert "chunk_id" in results[0].metadata


def test_missing_pdf_and_missing_index_raise(tmp_path):
    with pytest.raises(IngestError):
        load_chunks(tmp_path / "missing.pdf", "en")
    with pytest.raises(MissingIndexError):
        load_vectorstore(tmp_path / "missing-index", FakeEmbeddings())
