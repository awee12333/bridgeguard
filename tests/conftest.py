"""Shared test fixtures for BridgeGuard."""

from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from bridgeguard.storage.database import init_db
from bridgeguard.storage.token_tracker import TokenTracker


@pytest.fixture
def tmp_db(tmp_path):
    """Create a temporary database for testing."""
    db_path = tmp_path / "test.db"
    init_db(db_path)
    return db_path


@pytest.fixture
def tracker(tmp_db):
    """Token tracker with temporary database."""
    return TokenTracker(db_path=tmp_db)


@pytest.fixture
def mock_mimo_response():
    """Factory for mock MiMo API responses."""
    def _make(content: dict):
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = __import__("json").dumps(content)
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 1200
        mock_response.usage.completion_tokens = 250
        return mock_response
    return _make
