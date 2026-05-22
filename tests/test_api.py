"""Tests for FastAPI endpoints."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from bridgeguard.api.app import app
from bridgeguard.storage.database import init_db


@pytest.fixture
def client(tmp_db, monkeypatch):
    """Test client with temporary database."""
    from bridgeguard.storage.database import init_db, get_db_path
    from bridgeguard.storage.token_tracker import TokenTracker

    # Ensure DB is initialized with all tables
    init_db(tmp_db)

    # Monkeypatch the default db path so all code uses tmp_db
    monkeypatch.setattr("bridgeguard.storage.database.get_db_path", lambda: tmp_db)
    monkeypatch.setattr("bridgeguard.api.app.tracker", TokenTracker(db_path=tmp_db))

    return TestClient(app)


class TestAPI:
    """Tests for FastAPI endpoints."""

    def test_status(self, client):
        response = client.get("/api/status")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["version"] == "0.1.0"
        assert "tokens_today" in data
        assert data["daily_target"] == 5_000_000

    def test_tokens(self, client):
        response = client.get("/api/tokens")
        assert response.status_code == 200
        data = response.json()
        assert "date" in data
        assert "total_tokens" in data
        assert "total_calls" in data

    def test_tokens_by_agent(self, client):
        response = client.get("/api/tokens/anomaly_detector?days=7")
        assert response.status_code == 200
        data = response.json()
        assert data["agent"] == "anomaly_detector"
        assert data["days"] == 7

    def test_alerts_empty(self, client):
        response = client.get("/api/alerts")
        assert response.status_code == 200
        data = response.json()
        assert data["alerts"] == []
        assert data["count"] == 0

    def test_alerts_filter_severity(self, client):
        response = client.get("/api/alerts?severity=high")
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 0

    def test_replay(self, client, monkeypatch):
        from unittest.mock import MagicMock, patch
        from bridgeguard.models.schemas import PipelineResult
        
        mock_result = PipelineResult(
            tx_id="1:0x" + "a" * 64 + ":0",
            stopped_at="monitor",
            total_tokens_used=0,
            total_latency_ms=5,
        )

        with patch("bridgeguard.pipeline.Pipeline") as mock_pipeline_cls:
            mock_instance = MagicMock()
            mock_instance.process_event.return_value = mock_result
            mock_pipeline_cls.return_value = mock_instance

            response = client.post("/api/replay", json={
                "tx_hash": "0x" + "a" * 64,
                "bridge": "wormhole",
            })

        assert response.status_code == 200
        data = response.json()
        assert "tx_id" in data
        assert "stopped_at" in data
        assert data["stopped_at"] in ("monitor", "detector", "scorer", "reporter")
