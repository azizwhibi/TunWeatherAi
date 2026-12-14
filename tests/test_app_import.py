from __future__ import annotations


def test_app_imports_without_api_key():
    import app

    assert callable(app.main)
    assert callable(app.get_service)
