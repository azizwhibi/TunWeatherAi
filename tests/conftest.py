from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SCRIPTS = ROOT / "scripts"
for path in (SRC, SCRIPTS, ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from weather_rag.config import load_settings  # noqa: E402
from weather_rag.open_meteo import load_fixture_raw, raw_to_dataset  # noqa: E402


@pytest.fixture(scope="session")
def project_root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def fixture_raw():
    return load_fixture_raw(ROOT / "tests" / "fixtures")


@pytest.fixture(scope="session")
def fixture_settings():
    return load_settings(env={}, root=ROOT)


@pytest.fixture(scope="session")
def fixture_dataset(fixture_raw, fixture_settings):
    return raw_to_dataset(
        fixture_raw,
        fixture_settings,
        generated_at="2026-12-14T10:00:00+01:00",
    )


@pytest.fixture
def temp_settings(tmp_path):
    env = {
        "PDF_DIR": str(tmp_path / "source"),
        "FAISS_DIR": str(tmp_path / "faiss_index"),
        "CACHE_DIR": str(tmp_path / "cache"),
        "MANIFEST_PATH": str(tmp_path / "manifest.json"),
        "GRAPHIFY_OUTPUT_DIR": str(tmp_path / "graphify-out"),
        "GIT_REMOTE": "origin",
        "RETRIEVAL_K": "4",
    }
    return load_settings(env=env, root=ROOT)
