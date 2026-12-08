"""Shared pytest fixtures to keep unit tests fast, isolated, and deterministic."""

import pytest

from app.middleware.rate_limit import limiter


@pytest.fixture(autouse=True)
def _reset_rate_limiter_and_default_embeddings(monkeypatch):
    limiter._storage.reset()
    monkeypatch.setattr(
        "app.services.embedding_service.encode_text",
        lambda _text: [0.5, 0.5, 0.5, 0.5],
    )
    monkeypatch.setattr(
        "app.services.embedding_service.encode_image",
        lambda _bytes: [0.5, 0.5, 0.5, 0.5],
    )

