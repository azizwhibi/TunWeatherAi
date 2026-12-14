from __future__ import annotations

import re

import pymupdf

from weather_rag.corpus import LANGUAGES, format_number
from weather_rag.pdf_generator import render_all_pdfs, render_pdf


def _pdf_text(path) -> tuple[int, str]:
    with pymupdf.open(path) as document:
        pages = document.page_count
        text = "\n".join(page.get_text() for page in document)
    return pages, text


def _normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def test_render_all_pdfs(fixture_dataset, tmp_path):
    rendered = render_all_pdfs(fixture_dataset, tmp_path)
    assert set(rendered) == set(LANGUAGES)

    texts: dict[str, str] = {}
    for language, path in rendered.items():
        assert path.exists()
        pages, text = _pdf_text(path)
        assert pages >= 6, f"{language} PDF has only {pages} pages"
        assert "Open-Meteo" in text
        assert "2026-12-14" in text
        # Every page carries the generation timestamp and source footer.
        with pymupdf.open(path) as document:
            for page in document:
                content = page.get_text()
                assert "2026-12-14" in content, f"missing timestamp footer in {language} page {page.number + 1}"
                assert "Open-Meteo" in content, f"missing source footer in {language} page {page.number + 1}"
        texts[language] = text

    assert "Tunisia Weather Report" in texts["en"]
    assert "Bulletin météo de Tunisie" in texts["fr"]
    assert "تقرير الطقس في تونس" in texts["ar"]

    assert "Jendouba" in texts["en"]
    assert "Jendouba" in texts["fr"]
    assert "جندوبة" in texts["ar"]
    assert "تونس" in texts["ar"]
    assert "الطقس" in texts["ar"]

    # Arabic extraction must be real Unicode text, not reversed or mojibake.
    arabic = texts["ar"]
    assert "Ø" not in arabic and "Ã" not in arabic
    assert "ةبودنج" not in arabic
    arabic_letters = sum(1 for char in arabic if "\u0600" <= char <= "\u06ff")
    assert arabic_letters > 500
    sentence = "تتميز تونس بمناخ متوسطي في الشمال، وشبه جاف في الوسط، وجاف في الجنوب."
    assert sentence in _normalized(arabic)
    assert "ليس نشرة أرصاد جوية رسمية" in _normalized(arabic)

    tunis = fixture_dataset.location("tunis")
    expected_temp = format_number(tunis.current.temperature_c)
    for language, text in texts.items():
        assert expected_temp in text, f"missing current temperature in {language}"


def test_render_single_pdf(fixture_dataset, tmp_path):
    target = tmp_path / "custom.pdf"
    produced = render_pdf(fixture_dataset, "ar", target)
    assert produced == target
    pages, text = _pdf_text(target)
    assert pages >= 6
    assert "جندوبة" in text
