"""PDF ingestion, chunking, and FAISS persistence."""

from __future__ import annotations

from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path

from langchain_community.document_loaders import PyMuPDFLoader
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .config import Settings, load_settings
from .corpus import LANGUAGES


class IngestError(RuntimeError):
    """Raised when a PDF or index cannot be loaded or built."""


class MissingIndexError(IngestError):
    """Raised when the requested language index has not been built."""


@lru_cache(maxsize=2)
def get_embeddings(model_name: str) -> HuggingFaceEmbeddings:
    return HuggingFaceEmbeddings(
        model_name=model_name,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )


def load_chunks(
    pdf_path: Path | str,
    language: str,
    *,
    chunk_size: int = 800,
    chunk_overlap: int = 120,
) -> list[Document]:
    path = Path(pdf_path)
    if not path.exists():
        raise IngestError(f"PDF not found: {path}")
    if language not in LANGUAGES:
        raise IngestError(f"Unsupported language: {language}")

    try:
        documents = PyMuPDFLoader(str(path)).load()
    except Exception as exc:
        raise IngestError(f"Could not read PDF {path}: {exc}") from exc
    if not documents:
        raise IngestError(f"PDF contains no extractable text: {path}")

    page_numbers = [int(document.metadata.get("page", 0)) for document in documents]
    page_offset = 1 if page_numbers and page_numbers[0] == 0 else 0
    for document, raw_page in zip(documents, page_numbers, strict=True):
        document.metadata.update(
            {
                "source": path.name,
                "page": raw_page + page_offset,
                "language": language,
            }
        )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", " ", ""],
    )
    chunks = splitter.split_documents(documents)
    cleaned: list[Document] = []
    for index, chunk in enumerate(chunks):
        text = chunk.page_content.strip()
        if not text:
            continue
        page = int(chunk.metadata.get("page", 1))
        chunk.metadata.update(
            {
                "source": path.name,
                "page": page,
                "language": language,
                "chunk_id": f"{language}-p{page}-c{index}",
            }
        )
        chunk.page_content = text
        cleaned.append(chunk)
    if not cleaned:
        raise IngestError(f"PDF produced no usable chunks: {path}")
    return cleaned


def build_faiss_index(
    pdf_path: Path | str,
    language: str,
    embeddings: Embeddings,
    persist_dir: Path | str,
    *,
    chunk_size: int = 800,
    chunk_overlap: int = 120,
) -> int:
    chunks = load_chunks(
        pdf_path,
        language,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    vectorstore = FAISS.from_documents(chunks, embeddings)
    target = Path(persist_dir)
    target.mkdir(parents=True, exist_ok=True)
    vectorstore.save_local(str(target))
    return len(chunks)


def build_indexes(
    settings: Settings | None = None,
    *,
    pdf_dir: Path | str | None = None,
    output_dir: Path | str | None = None,
    languages: Iterable[str] = LANGUAGES,
    embeddings: Embeddings | None = None,
) -> dict[str, int]:
    cfg = settings or load_settings()
    source_dir = Path(pdf_dir) if pdf_dir is not None else cfg.pdf_dir
    target_dir = Path(output_dir) if output_dir is not None else cfg.faiss_dir
    embedder = embeddings or get_embeddings(cfg.embedding_model)

    counts: dict[str, int] = {}
    for language in languages:
        pdf_path = source_dir / f"tunisia_weather_{language}.pdf"
        if not pdf_path.exists():
            raise IngestError(f"Missing generated PDF: {pdf_path}")
        counts[language] = build_faiss_index(
            pdf_path,
            language,
            embedder,
            target_dir / language,
        )
    return counts


def load_vectorstore(
    index_dir: Path | str,
    embeddings: Embeddings,
) -> FAISS:
    target = Path(index_dir)
    if not (target / "index.faiss").exists() or not (target / "index.pkl").exists():
        raise MissingIndexError(
            f"FAISS index not found at {target}. Run `python scripts/build_index.py --reuse-pdfs`."
        )
    try:
        return FAISS.load_local(
            str(target),
            embeddings,
            allow_dangerous_deserialization=True,
        )
    except Exception as exc:
        raise IngestError(f"Could not load FAISS index at {target}: {exc}") from exc
