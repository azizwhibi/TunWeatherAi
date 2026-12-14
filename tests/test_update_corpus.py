from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import fitz
import pytest

from update_corpus import run_update
from weather_rag.pdf_generator import PDFRenderError

NOW = datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)


def _read_manifest(path: Path) -> dict:
    import json

    return json.loads(path.read_text(encoding="utf-8"))


def test_dry_run_writes_pdfs_and_manifest(temp_settings, project_root):
    manifest = run_update(
        temp_settings,
        dry_run=True,
        skip_index=True,
        fixtures_dir=project_root / "tests" / "fixtures",
        now=NOW,
    )
    assert manifest["indexed"] is False
    assert manifest["dry_run"] is True
    assert manifest["locations"] == [
        "tunis",
        "sousse",
        "sfax",
        "tozeur",
        "tabarka",
        "djerba",
        "jendouba",
    ]
    assert set(manifest["pdf_sha256"]) == {"en", "fr", "ar"}
    assert temp_settings.manifest_path.exists()
    for language in ("en", "fr", "ar"):
        pdf = temp_settings.pdf_dir / f"tunisia_weather_{language}.pdf"
        assert pdf.exists()
        with fitz.open(pdf) as document:
            assert document.page_count >= 6
    assert not (temp_settings.faiss_dir / "en").exists()


def test_failed_render_preserves_previous_artifacts(temp_settings):
    first = run_update(temp_settings, dry_run=True, skip_index=True, now=NOW)
    pdf_before = {
        language: (temp_settings.pdf_dir / f"tunisia_weather_{language}.pdf").read_bytes()
        for language in ("en", "fr", "ar")
    }
    manifest_before = temp_settings.manifest_path.read_text(encoding="utf-8")

    def failing_renderer(dataset, output_dir):
        raise PDFRenderError("simulated render failure")

    with pytest.raises(PDFRenderError):
        run_update(
            temp_settings,
            dry_run=True,
            skip_index=True,
            now=NOW,
            renderer=failing_renderer,
        )

    for language, content in pdf_before.items():
        assert (temp_settings.pdf_dir / f"tunisia_weather_{language}.pdf").read_bytes() == content
    assert temp_settings.manifest_path.read_text(encoding="utf-8") == manifest_before
    assert first["generated_at"]


def test_fake_index_builder_swaps_indexes(temp_settings):
    def fake_index_builder(settings, *, pdf_dir, output_dir):
        counts = {}
        for language in ("en", "fr", "ar"):
            target = Path(output_dir) / language
            target.mkdir(parents=True, exist_ok=True)
            (target / "index.faiss").write_text(language, encoding="utf-8")
            counts[language] = 1
        return counts

    manifest = run_update(
        temp_settings,
        dry_run=True,
        skip_index=False,
        now=NOW,
        index_builder=fake_index_builder,
    )
    assert manifest["indexed"] is True
    assert manifest["index_chunks"] == {"en": 1, "fr": 1, "ar": 1}
    for language in ("en", "fr", "ar"):
        assert (temp_settings.faiss_dir / language / "index.faiss").read_text(encoding="utf-8") == language
    assert _read_manifest(temp_settings.manifest_path)["indexed"] is True
