"""Rebuild per-language FAISS indexes from the committed PDFs."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from weather_rag.config import ConfigurationError, load_settings  # noqa: E402
from weather_rag.corpus import LANGUAGES  # noqa: E402
from weather_rag.ingest import IngestError, build_indexes  # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--languages",
        nargs="+",
        choices=LANGUAGES,
        default=list(LANGUAGES),
        help="Languages to index (default: all).",
    )
    parser.add_argument(
        "--reuse-pdfs",
        action="store_true",
        help="Accepted for compatibility; this script never fetches data.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        settings = load_settings()
        counts = build_indexes(settings, languages=args.languages)
    except (ConfigurationError, IngestError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for language, count in counts.items():
        print(f"{language}: indexed {count} chunks -> {settings.faiss_dir / language}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
