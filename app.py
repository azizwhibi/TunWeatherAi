"""Streamlit chat interface for the Tunisia weather RAG corpus."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from weather_rag.config import (  # noqa: E402
    ConfigurationError,
    is_manifest_stale,
    load_manifest,
    load_settings,
)
from weather_rag.corpus import LANGUAGES  # noqa: E402
from weather_rag.i18n import DIRECTIONS, LANGUAGE_NAMES, ui_strings  # noqa: E402
from weather_rag.ingest import MissingIndexError  # noqa: E402
from weather_rag.rag import RAGService, format_sources, is_rate_limit_error  # noqa: E402

LOGGER = logging.getLogger(__name__)


@st.cache_resource(show_spinner=False)
def get_service() -> RAGService:
    return RAGService(load_settings())


def _inject_direction(language: str) -> None:
    direction = DIRECTIONS.get(language, "ltr")
    align = "right" if direction == "rtl" else "left"
    st.markdown(
        f"""
        <style>
        [data-testid="stChatMessage"], [data-testid="stMarkdownContainer"],
        [data-testid="stChatInput"] {{
            direction: {direction};
            text-align: {align};
        }}
        [data-testid="stSidebar"] {{
            direction: {direction};
            text-align: {align};
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_sources(sources, label: str) -> None:
    if not sources:
        return
    with st.expander(label):
        st.markdown(format_sources(sources))


def main() -> None:
    st.set_page_config(
        page_title="Tunisia Weather Assistant",
        page_icon="🌤️",
        layout="centered",
    )
    settings = load_settings()
    manifest = load_manifest(settings.manifest_path)

    language = st.sidebar.selectbox(
        "Language / Langue / اللغة",
        options=list(LANGUAGES),
        format_func=lambda value: LANGUAGE_NAMES[value],
        key="language",
    )
    strings = ui_strings(language)
    _inject_direction(language)

    st.title(str(strings["app_title"]))
    st.caption(str(strings["app_subtitle"]))

    if manifest:
        generated = manifest.get("generated_at_local") or manifest.get("generated_at", "unknown")
        st.info(str(strings["banner"]).format(generated_at=generated))
        if is_manifest_stale(manifest, settings.max_data_age_hours):
            st.warning(str(strings["stale"]).format(hours=settings.max_data_age_hours))
    else:
        st.info(str(strings["no_manifest"]))
        st.stop()

    if not settings.has_openrouter_key:
        st.error(str(strings["missing_key"]))
        st.stop()

    index_dir = settings.faiss_dir / language
    if not (index_dir / "index.faiss").exists():
        st.error(
            str(strings["missing_index"]).format(language=LANGUAGE_NAMES[language])
        )
        st.stop()

    st.caption(str(strings["disclaimer"]))
    if st.sidebar.button(str(strings["clear_chat"]), use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    st.session_state.setdefault("messages", [])
    if not st.session_state.messages:
        st.caption(str(strings["chat_empty"]))

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant":
                _render_sources(message.get("sources", []), str(strings["sources"]))

    prompt = st.chat_input(str(strings["input"]))
    if not prompt:
        return

    history = [
        {"role": item["role"], "content": item["content"]}
        for item in st.session_state.messages[-6:]
    ]
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    try:
        with st.spinner(str(strings["thinking"])):
            result = get_service().answer(prompt, language, history)
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": result.answer,
                "sources": list(result.sources),
            }
        )
        with st.chat_message("assistant"):
            st.markdown(result.answer)
            _render_sources(list(result.sources), str(strings["sources"]))
    except (ConfigurationError, MissingIndexError) as exc:
        st.error(str(exc))
    except Exception as exc:
        if is_rate_limit_error(exc):
            LOGGER.warning("Chat request was rate-limited: %s", exc)
            st.error(str(strings["rate_limited"]))
        else:
            LOGGER.exception("Chat request failed")
            st.error(str(strings["error"]))


if __name__ == "__main__":
    main()
