from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from weather_rag.config import (
    ConfigurationError,
    is_manifest_stale,
    load_manifest,
    load_settings,
    manifest_age_hours,
    require_openrouter_key,
)
from weather_rag.prompts import REFUSALS
from weather_rag.rag import (
    RAGService,
    build_messages,
    create_llm,
    format_sources,
    is_rate_limit_error,
    sources_from_documents,
    unique_sources,
)


def _docs():
    return [
        Document(
            page_content="Tozeur is best visited in spring and autumn.",
            metadata={"page": 5, "source": "tunisia_weather_en.pdf", "language": "en", "chunk_id": "en-p5-c1"},
        ),
        Document(
            page_content="Summer temperatures in Tozeur can be very high.",
            metadata={"page": 5, "source": "tunisia_weather_en.pdf", "language": "en", "chunk_id": "en-p5-c2"},
        ),
        Document(
            page_content="Jendouba is in the north-west.",
            metadata={"page": 3, "source": "tunisia_weather_en.pdf", "language": "en", "chunk_id": "en-p3-c1"},
        ),
    ]


def test_build_messages_includes_context_language_timestamp_and_history():
    history = [
        {"role": "user", "content": "Old user message"},
        {"role": "assistant", "content": "Old assistant message"},
        {"role": "user", "content": "Tell me about Tozeur"},
        {"role": "assistant", "content": "It is in the south."},
        {"role": "user", "content": "When should I go?"},
        {"role": "assistant", "content": "Spring is good."},
        {"role": "user", "content": "Latest user message"},
        {"role": "assistant", "content": "Latest assistant message"},
    ]
    messages = build_messages(
        "What about summer?",
        "en",
        _docs(),
        history,
        "2026-12-14T10:00:00+01:00",
    )
    assert isinstance(messages[0], SystemMessage)
    assert "2026-12-14T10:00:00+01:00" in messages[0].content
    assert REFUSALS["en"] in messages[0].content
    assert len(messages) == 8  # system + last 6 history messages + current question
    assert isinstance(messages[-1], HumanMessage)
    assert "What about summer?" in messages[-1].content
    assert "[p. 5]" in messages[-1].content
    assert "Tozeur" in messages[-1].content
    all_content = "\n".join(str(m.content) for m in messages)
    assert "Old user message" not in all_content
    assert "Latest user message" in all_content


def test_format_sources_dedupes_pages():
    sources = sources_from_documents(_docs(), "en")
    unique = unique_sources(sources)
    assert len(unique) == 2
    text = format_sources(sources)
    assert text.count("p. 5") == 1
    assert "p. 3" in text


class FakeStore:
    def __init__(self, documents):
        self.documents = documents
        self.calls = []

    def similarity_search(self, question, k=4):
        self.calls.append((question, k))
        return self.documents[:k]


class FakeLLM:
    def __init__(self, content="Visit in spring [p. 5]."):
        self.content = content
        self.calls = []

    def invoke(self, messages):
        self.calls.append(messages)
        return AIMessage(content=self.content)


def _service(tmp_path, store, llm):
    env = {
        "PDF_DIR": str(tmp_path / "source"),
        "FAISS_DIR": str(tmp_path / "faiss"),
        "CACHE_DIR": str(tmp_path / "cache"),
        "MANIFEST_PATH": str(tmp_path / "manifest.json"),
    }
    settings = load_settings(env=env, root=tmp_path)
    return RAGService(
        settings,
        llm=llm,
        vectorstores={"en": store},
        manifest={"generated_at": "2026-12-14T10:00:00+01:00"},
    )


def test_service_answers_with_sources(tmp_path):
    store = FakeStore(_docs())
    llm = FakeLLM()
    service = _service(tmp_path, store, llm)
    result = service.answer("When should I visit Tozeur?", "en", history=[])
    assert result.answer == "Visit in spring [p. 5]."
    assert len(result.sources) == 2
    assert store.calls == [("When should I visit Tozeur?", 4)]
    assert llm.calls
    assert "Retrieved context" in llm.calls[0][-1].content


def test_service_refuses_without_context(tmp_path):
    store = FakeStore([])
    llm = FakeLLM()
    service = _service(tmp_path, store, llm)
    result = service.answer("What is the weather in Paris?", "en")
    assert result.answer == REFUSALS["en"]
    assert result.sources == ()
    assert llm.calls == []


def test_rate_limit_detection():
    class StatusError(Exception):
        status_code = 429

    class ResponseError(Exception):
        class Response:
            status_code = 429

        response = Response()

    assert is_rate_limit_error(StatusError("slow down"))
    assert is_rate_limit_error(ResponseError("slow down"))
    assert is_rate_limit_error(RuntimeError("Provider returned error: 429"))
    assert is_rate_limit_error(RuntimeError("model is temporarily rate-limited upstream"))
    assert not is_rate_limit_error(RuntimeError("connection reset by peer"))


def test_default_model_is_nemotron():
    settings = load_settings(env={}, root=Path.cwd())
    assert settings.openrouter_model == "nvidia/nemotron-3.5-lightning:free"


def test_missing_openrouter_key_raises():
    settings = load_settings(env={}, root=Path.cwd())
    with pytest.raises(ConfigurationError):
        require_openrouter_key(settings)
    with pytest.raises(ConfigurationError):
        create_llm(settings)


def test_manifest_age_and_staleness(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(
        '{"generated_at": "2026-12-14T10:00:00+00:00"}',
        encoding="utf-8",
    )
    manifest = load_manifest(path)
    now = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)
    assert manifest_age_hours(manifest, now) == 24.0
    assert is_manifest_stale(manifest, 36, now) is False
    assert is_manifest_stale(manifest, 12, now) is True
    assert is_manifest_stale(None, 36, now) is True
