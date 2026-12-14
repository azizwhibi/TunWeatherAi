"""Prompt construction for grounded multilingual answers."""

from __future__ import annotations

from collections.abc import Iterable

from langchain_core.documents import Document

from .i18n import LANGUAGE_NAMES

REFUSALS: dict[str, str] = {
    "en": "I cannot find that in the generated corpus.",
    "fr": "Je ne trouve pas cette information dans le corpus généré.",
    "ar": "لا أستطيع العثور على هذه المعلومة في الملف المُنشأ.",
}

SYSTEM_PROMPTS: dict[str, str] = {
    "en": """You are a careful weather assistant for Tunisia.
Answer only from the retrieved context below. Do not use outside knowledge, forecasts, or assumptions.
Answer in English.
Cite the pages you use as [p. N]. Use only page numbers that appear in the context.
When the question concerns current conditions or the forecast, state the corpus generation timestamp: {generated_at}.
If the context does not contain the answer, reply exactly: "{refusal}"
Do not present the generated report as an official meteorological publication.
Keep the answer concise and factual.""",
    "fr": """Vous êtes un assistant météo prudent pour la Tunisie.
Répondez uniquement à partir du contexte récupéré ci-dessous. N'utilisez pas de connaissances extérieures, de prévisions ou d'hypothèses.
Répondez en français.
Citez les pages utilisées sous la forme [p. N]. N'utilisez que les numéros de page présents dans le contexte.
Lorsque la question porte sur les conditions actuelles ou les prévisions, indiquez l'horodatage du corpus : {generated_at}.
Si le contexte ne contient pas la réponse, répondez exactement : « {refusal} »
Ne présentez pas ce bulletin généré comme une publication météorologique officielle.
Soyez concis et factuel.""",
    "ar": """أنت مساعد طقس دقيق لتونس.
أجب فقط من السياق المسترجع أدناه. لا تستخدم معرفة خارجية أو توقعات أو افتراضات.
أجب باللغة العربية.
اذكر الصفحات التي استخدمتها بالصيغة [p. N]. استخدم فقط أرقام الصفحات الموجودة في السياق.
عندما يتعلق السؤال بالأحوال الحالية أو التوقعات، اذكر وقت إنشاء الملف: {generated_at}.
إذا لم يحتوي السياق على الإجابة، فأجب بالضبط: «{refusal}»
لا تقدّم هذا التقرير المُنشأ كنشرة أرصاد جوية رسمية.
كن موجزاً ودقيقاً.""",
}


def format_context(documents: Iterable[Document]) -> str:
    blocks: list[str] = []
    for document in documents:
        page = document.metadata.get("page", "?")
        source = document.metadata.get("source", "corpus")
        blocks.append(f"[p. {page}] ({source})\n{document.page_content}")
    return "\n\n".join(blocks)


def build_system_prompt(language: str, generated_at: str) -> str:
    template = SYSTEM_PROMPTS.get(language, SYSTEM_PROMPTS["en"])
    return template.format(
        generated_at=generated_at,
        refusal=REFUSALS.get(language, REFUSALS["en"]),
    )


def build_user_prompt(question: str, documents: Iterable[Document], language: str) -> str:
    context = format_context(documents)
    language_name = LANGUAGE_NAMES.get(language, "English")
    return (
        f"Question: {question.strip()}\n\n"
        f"Retrieved context:\n{context}\n\n"
        f"Answer in {language_name}. Use only the retrieved context and cite pages as [p. N]."
    )
