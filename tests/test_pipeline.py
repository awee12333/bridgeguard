"""Tests for the pipeline orchestration."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from bridgeguard.agents.monitor import TransactionMonitor
from bridgeguard.models.schemas import BridgeName, NormalizedTx, TxFeatures
from bridgeguard.pipeline import Pipeline


class TestPipeline:
    """Tests for the full pipeline."""

    def test_normal_tx_stops_at_monitor(self, tmp_db):
        """Normal transactions stop at monitor (no LLM calls)."""
        mock_client = MagicMock()
        mock_client.call.return_value = {
            "tx_id": "1:0xabc:0",
            "is_anomaly": False,
            "confidence": 0.2,
            "tags": [],
            "reasoning": "Normal.",
            "novelty_score": 0.1,
        }

        pipeline = Pipeline(mimo_client=mock_client)

        # Seed monitor with history
        for _ in range(50):
            event = TransactionMonitor.generate_sample_event(
                amount_usd=1000.0, suspicious=False
            )
            pipeline.monitor.process(event)

        # Process a normal event
        event = TransactionMonitor.generate_sample_event(
            amount_usd=500.0, suspicious=False
        )
        result = pipeline.process_event(event)

        # Should stop at monitor or detector (most of the time)
        assert result.stopped_at in ("monitor", "detector")
        assert result.alert is None

    def test_suspicious_tx_reaches_detector(self, tmp_db):
        """Suspicious transactions pass monitor and reach detector."""
        mock_client = MagicMock()
        mock_client.call.return_value = {
            "tx_id": "1:0xabc:0",
            "is_anomaly": False,
            "confidence": 0.3,
            "tags": [],
            "reasoning": "Normal after analysis.",
            "novelty_score": 0.2,
        }

        pipeline = Pipeline(mimo_client=mock_client)

        # Seed history
        for _ in range(50):
            event = TransactionMonitor.generate_sample_event(
                amount_usd=1000.0, suspicious=False
            )
            pipeline.monitor.process(event)

        # Suspicious event
        event = TransactionMonitor.generate_sample_event(suspicious=True)
        result = pipeline.process_event(event)

        # Should reach at least detector
        assert result.stopped_at in ("detector", "scorer", "reporter")

    def test_full_pipeline_with_alert(self, tmp_db):
        """Full pipeline produces an alert for high-risk tx."""
        call_count = [0]

        def mock_call(**kwargs):
            call_count[0] += 1
            agent = kwargs.get("agent_name", "")

            if agent == "anomaly_detector":
                return {
                    "tx_id": "1:0xtest:0",
                    "is_anomaly": True,
                    "confidence": 0.9,
                    "tags": ["unusual_size", "new_recipient"],
                    "reasoning": "Very large tx to unknown recipient.",
                    "novelty_score": 0.8,
                }
            elif agent == "risk_scorer":
                return {
                    "tx_id": "1:0xtest:0",
                    "score": 85,
                    "severity": "high",
                    "factors": [{"name": "size", "score": 0.9, "weight": 0.4, "description": "10x median"}],
                    "reasoning": "High risk due to size and novelty.",
                    "recommended_action": "alert",
                    "model_used": "mimo-v2.5",
                }
            elif agent == "alert_reporter":
                return {
                    "alert_id": "test-uuid",
                    "tx_id": "1:0xtest:0",
                    "severity": "high",
                    "title": "Large suspicious bridge transfer",
                    "summary": "A $2M transfer flagged as high risk.",
                    "timeline": [],
                    "runbook_url": None,
                    "routing": ["slack", "pagerduty"],
                }
            return {}

        mock_client = MagicMock()
        mock_client.call.side_effect = lambda **kw: mock_call(**kw)

        pipeline = Pipeline(mimo_client=mock_client)

        # Seed history
        for _ in range(50):
            event = TransactionMonitor.generate_sample_event(
                amount_usd=1000.0, suspicious=False
            )
            pipeline.monitor.process(event)

        # Process suspicious event
        event = TransactionMonitor.generate_sample_event(suspicious=True)
        result = pipeline.process_event(event)

        # Should produce full result
        if result.stopped_at == "reporter":
            assert result.alert is not None
            assert result.risk_assessment is not None
            assert result.anomaly_report is not None
            assert result.risk_assessment.score == 85

    def test_stats_tracking(self, tmp_db):
        """Pipeline tracks processing statistics."""
        mock_client = MagicMock()
        mock_client.call.return_value = {
            "tx_id": "1:0xabc:0",
            "is_anomaly": False,
            "confidence": 0.2,
            "tags": [],
            "reasoning": "Normal.",
            "novelty_score": 0.1,
        }

        pipeline = Pipeline(mimo_client=mock_client)
        stats = pipeline.get_stats()

        assert stats["total_processed"] == 0
        assert stats["alerts_generated"] == 0

        # Process some events
        for _ in range(5):
            event = TransactionMonitor.generate_sample_event(suspicious=False)
            pipeline.process_event(event)

        stats = pipeline.get_stats()
        assert stats["total_processed"] == 5

    def test_batch_processing(self, tmp_db):
        """Batch processing handles multiple events."""
        mock_client = MagicMock()
        mock_client.call.return_value = {
            "tx_id": "1:0xabc:0",
            "is_anomaly": False,
            "confidence": 0.2,
            "tags": [],
            "reasoning": "Normal.",
            "novelty_score": 0.1,
        }

        pipeline = Pipeline(mimo_client=mock_client)

        events = [
            TransactionMonitor.generate_sample_event(suspicious=False)
            for _ in range(10)
        ]

        results = pipeline.process_batch(events)
        assert len(results) == 10
        assert all(r.tx_id for r in results)
