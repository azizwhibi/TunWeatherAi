"""Retrieval-augmented answering with OpenRouter."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage

from .config import Settings, load_manifest, load_settings, require_openrouter_key
from .ingest import get_embeddings, load_vectorstore
from .prompts import REFUSALS, build_system_prompt, build_user_prompt


@dataclass(frozen=True)
class RetrievedSource:
    language: str
    page: int
    source: str
    chunk_id: str
    snippet: str = ""


@dataclass(frozen=True)
class RAGAnswer:
    answer: str
    sources: tuple[RetrievedSource, ...]


def sources_from_documents(documents: Sequence[Document], language: str) -> tuple[RetrievedSource, ...]:
    sources: list[RetrievedSource] = []
    for document in documents:
        metadata = document.metadata
        sources.append(
            RetrievedSource(
                language=str(metadata.get("language", language)),
                page=int(metadata.get("page", 0)),
                source=str(metadata.get("source", "corpus")),
                chunk_id=str(metadata.get("chunk_id", "")),
                snippet=document.page_content[:220].strip(),
            )
        )
    return tuple(sources)


def unique_sources(sources: Sequence[RetrievedSource]) -> tuple[RetrievedSource, ...]:
    seen: set[tuple[str, int]] = set()
    unique: list[RetrievedSource] = []
    for item in sources:
        key = (item.source, item.page)
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return tuple(unique)


def format_sources(sources: Sequence[RetrievedSource]) -> str:
    """Render unique sources as a compact citation list."""

    lines = [f"- {item.source}, p. {item.page}" for item in unique_sources(sources)]
    return "\n".join(lines)


def build_messages(
    question: str,
    language: str,
    documents: Sequence[Document],
    history: Sequence[Mapping[str, str]] | None,
    generated_at: str,
) -> list[BaseMessage]:
    messages: list[BaseMessage] = [
        SystemMessage(content=build_system_prompt(language, generated_at)),
    ]
    for item in list(history or [])[-6:]:
        role = item.get("role")
        content = str(item.get("content", "")).strip()
        if not content:
            continue
        if role == "user":
            messages.append(HumanMessage(content=content))
        elif role == "assistant":
            messages.append(AIMessage(content=content))
    messages.append(HumanMessage(content=build_user_prompt(question, documents, language)))
    return messages


def _content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, Mapping):
                text = item.get("text")
                if isinstance(text, str):
                    parts.append(text)
            elif hasattr(item, "text"):
                parts.append(str(item.text))
        return "".join(parts)
    return str(content)


def is_rate_limit_error(error: BaseException) -> bool:
    """Detect provider rate limits across OpenAI-compatible client errors."""

    if getattr(error, "status_code", None) == 429:
        return True
    response = getattr(error, "response", None)
    if getattr(response, "status_code", None) == 429:
        return True
    message = str(error).lower()
    return (
        "429" in message
        or "rate limit" in message
        or "rate-limited" in message
        or "rate_limited" in message
    )


def create_llm(settings: Settings):
    from langchain_openai import ChatOpenAI

    api_key = require_openrouter_key(settings)
    return ChatOpenAI(
        model=settings.openrouter_model,
        api_key=api_key,
        base_url=settings.openrouter_base_url,
        temperature=0,
        timeout=60,
        max_retries=2,
        default_headers={
            "HTTP-Referer": settings.openrouter_site_url,
            "X-Title": settings.openrouter_app_name,
        },
    )


class RAGService:
    """Loads per-language indexes and answers questions from their PDFs."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        embeddings: Embeddings | None = None,
        llm: Any | None = None,
        vectorstores: Mapping[str, Any] | None = None,
        manifest: Mapping[str, Any] | None | object = ...,
    ) -> None:
        self.settings = settings or load_settings()
        self._embeddings = embeddings
        self._llm = llm
        self._vectorstores: dict[str, Any] = dict(vectorstores or {})
        if manifest is ...:
            self._manifest = load_manifest(self.settings.manifest_path)
        else:
            self._manifest = manifest

    @property
    def embeddings(self) -> Embeddings:
        if self._embeddings is None:
            self._embeddings = get_embeddings(self.settings.embedding_model)
        return self._embeddings

    @property
    def llm(self) -> Any:
        if self._llm is None:
            self._llm = create_llm(self.settings)
        return self._llm

    @property
    def manifest(self) -> Mapping[str, Any] | None:
        return self._manifest  # type: ignore[return-value]

    @property
    def generated_at(self) -> str:
        if isinstance(self._manifest, Mapping):
            value = self._manifest.get("generated_at")
            if isinstance(value, str) and value:
                return value
        return "unknown"

    def vectorstore(self, language: str):
        if language not in self._vectorstores:
            self._vectorstores[language] = load_vectorstore(
                self.settings.faiss_dir / language,
                self.embeddings,
            )
        return self._vectorstores[language]

    def retrieve(self, question: str, language: str, k: int | None = None) -> list[Document]:
        store = self.vectorstore(language)
        limit = k or self.settings.retrieval_k
        documents = store.similarity_search(question, k=limit)
        return list(documents)

    def answer(
        self,
        question: str,
        language: str,
        history: Sequence[Mapping[str, str]] | None = None,
    ) -> RAGAnswer:
        clean_question = question.strip()
        if not clean_question:
            return RAGAnswer(answer=REFUSALS.get(language, REFUSALS["en"]), sources=())
        documents = self.retrieve(clean_question, language)
        if not documents:
            return RAGAnswer(answer=REFUSALS.get(language, REFUSALS["en"]), sources=())
        messages = build_messages(
            clean_question,
            language,
            documents,
            history,
            self.generated_at,
        )
        response = self.llm.invoke(messages)
        text = _content_to_text(getattr(response, "content", response)).strip()
        if not text:
            text = REFUSALS.get(language, REFUSALS["en"])
        return RAGAnswer(
            answer=text,
            sources=unique_sources(sources_from_documents(documents, language)),
        )
