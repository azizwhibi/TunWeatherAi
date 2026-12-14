"""Fetch Open-Meteo data, regenerate the three PDFs, and rebuild indexes."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import uuid
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from weather_rag.config import PROJECT_ROOT, ConfigurationError, Settings, load_settings  # noqa: E402
from weather_rag.corpus import LANGUAGES  # noqa: E402
from weather_rag.ingest import IngestError, build_indexes  # noqa: E402
from weather_rag.open_meteo import (  # noqa: E402
    OpenMeteoError,
    fetch_raw_responses,
    load_fixture_raw,
    raw_to_dataset,
)
from weather_rag.pdf_generator import PDFRenderError, render_all_pdfs  # noqa: E402


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _commit_artifacts(items: list[tuple[Path, Path]]) -> None:
    """Move staged files/directories into place, rolling back on failure."""

    placed: list[tuple[Path, Path | None]] = []

    def remove(path: Path) -> None:
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:
            path.unlink(missing_ok=True)

    try:
        for source, target in items:
            target.parent.mkdir(parents=True, exist_ok=True)
            backup: Path | None = None
            if target.exists():
                backup = target.with_name(f"{target.name}.bak-{uuid.uuid4().hex[:8]}")
                os.replace(target, backup)
            try:
                os.replace(source, target)
            except Exception:
                if backup is not None and backup.exists():
                    os.replace(backup, target)
                raise
            placed.append((target, backup))
    except Exception:
        for target, backup in reversed(placed):
            remove(target)
            if backup is not None and backup.exists():
                os.replace(backup, target)
        raise
    else:
        for _, backup in placed:
            if backup is not None and backup.exists():
                remove(backup)


def _write_cache_safely(settings: Settings, raw: Mapping[str, Any], generated_at: str) -> None:
    try:
        stamp = generated_at.replace(":", "").replace("-", "").replace("+", "_")
        path = settings.cache_dir / f"open_meteo_{stamp}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_json(path, raw)
    except OSError as exc:
        print(f"warning: could not write Open-Meteo cache: {exc}", file=sys.stderr)


def run_update(
    settings: Settings,
    *,
    dry_run: bool = False,
    skip_index: bool = False,
    fixtures_dir: Path | str | None = None,
    now: datetime | str | None = None,
    raw_data: Mapping[str, Any] | None = None,
    renderer=render_all_pdfs,
    index_builder=build_indexes,
) -> dict[str, Any]:
    if raw_data is not None:
        raw = dict(raw_data)
    elif dry_run:
        raw = load_fixture_raw(fixtures_dir or (PROJECT_ROOT / "tests" / "fixtures"))
    else:
        raw = fetch_raw_responses(settings)

    dataset = raw_to_dataset(raw, settings, generated_at=now)

    temp_root = settings.pdf_dir.parent / f".tmp_update_{uuid.uuid4().hex}"
    temp_pdf_dir = temp_root / "pdf"
    temp_index_dir = temp_root / "faiss_index"
    temp_manifest = temp_root / "manifest.json"

    try:
        rendered = renderer(dataset, temp_pdf_dir)
        missing = [language for language in LANGUAGES if language not in rendered]
        if missing:
            raise PDFRenderError(f"Renderer did not produce: {', '.join(missing)}")

        index_counts: dict[str, int] = {}
        if not skip_index:
            index_counts = index_builder(
                settings,
                pdf_dir=temp_pdf_dir,
                output_dir=temp_index_dir,
            )

        manifest: dict[str, Any] = {
            "generated_at": dataset.generated_at,
            "generated_at_local": dataset.generated_at_local,
            "source": "Open-Meteo",
            "forecast_source": dataset.forecast_source,
            "archive_source": dataset.archive_source,
            "normal_period": {
                "start": dataset.normal_period_start,
                "end": dataset.normal_period_end,
            },
            "languages": list(LANGUAGES),
            "locations": [item.location.key for item in dataset.locations],
            "pdf_sha256": {
                language: _sha256(Path(rendered[language])) for language in LANGUAGES
            },
            "indexed": not skip_index,
            "index_chunks": index_counts,
            "dry_run": dry_run,
            "updated_by": "scripts/update_corpus.py",
        }
        _write_json(temp_manifest, manifest)

        staged: list[tuple[Path, Path]] = []
        for language in LANGUAGES:
            staged.append(
                (
                    Path(rendered[language]),
                    settings.pdf_dir / f"tunisia_weather_{language}.pdf",
                )
            )
        staged.append((temp_manifest, settings.manifest_path))
        if not skip_index:
            for language in LANGUAGES:
                staged.append((temp_index_dir / language, settings.faiss_dir / language))

        _commit_artifacts(staged)
        if not dry_run:
            _write_cache_safely(settings, raw, dataset.generated_at)
        return manifest
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Use checked-in Open-Meteo fixtures instead of network access.",
    )
    parser.add_argument(
        "--skip-index",
        action="store_true",
        help="Generate PDFs and manifest without building FAISS indexes.",
    )
    parser.add_argument(
        "--fixtures-dir",
        type=Path,
        default=None,
        help="Directory containing open_meteo_forecast.json and open_meteo_archive.json.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        settings = load_settings()
        manifest = run_update(
            settings,
            dry_run=args.dry_run,
            skip_index=args.skip_index,
            fixtures_dir=args.fixtures_dir,
        )
    except (ConfigurationError, IngestError, OpenMeteoError, PDFRenderError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"generated: {manifest['generated_at_local']}")
    print(f"pdfs: {', '.join(manifest['pdf_sha256'].keys())}")
    print(f"indexed: {manifest['indexed']} {manifest.get('index_chunks', {})}")
    print(f"manifest: {settings.manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
