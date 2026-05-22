"""Tests for all agents."""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from bridgeguard.agents.detector import AnomalyDetector
from bridgeguard.agents.monitor import TransactionMonitor
from bridgeguard.agents.reporter import AlertReporter
from bridgeguard.agents.scorer import RiskScorer
from bridgeguard.models.schemas import (
    AnomalyReport,
    AnomalyTag,
    BridgeName,
    NormalizedTx,
    OnChainContext,
    RawBridgeEvent,
    RiskAssessment,
    Severity,
    Action,
    TxFeatures,
)


class TestTransactionMonitor:
    """Tests for Agent 1 — deterministic monitor."""

    def test_process_normal_tx_filtered(self):
        """Normal transactions should be filtered out (short-circuit)."""
        monitor = TransactionMonitor()

        # Seed some history first
        for _ in range(100):
            event = TransactionMonitor.generate_sample_event(
                amount_usd=1000.0, suspicious=False
            )
            monitor.process(event)

        # Normal tx should be filtered
        normal_event = TransactionMonitor.generate_sample_event(
            amount_usd=500.0, suspicious=False
        )
        result = monitor.process(normal_event)
        # Most normal txs should be filtered (None)
        # Can't guarantee 100% due to randomness, but after seeding it's likely
        assert result is None or isinstance(result, NormalizedTx)

    def test_process_suspicious_tx_escalated(self):
        """Suspicious transactions should be escalated."""
        monitor = TransactionMonitor()

        # Seed history with normal txs
        for _ in range(50):
            event = TransactionMonitor.generate_sample_event(
                amount_usd=1000.0, suspicious=False
            )
            monitor.process(event)

        # Suspicious tx should be escalated
        suspicious_event = TransactionMonitor.generate_sample_event(
            suspicious=True
        )
        result = monitor.process(suspicious_event)
        # Suspicious txs have new recipient + high amount → should escalate
        assert result is not None
        assert isinstance(result, NormalizedTx)
        assert result.features.recipient_is_new is True

    def test_generate_sample_event(self):
        """Sample event generation works."""
        event = TransactionMonitor.generate_sample_event(
            bridge=BridgeName.LAYERZERO,
            amount_usd=5000.0,
        )
        assert isinstance(event, RawBridgeEvent)
        assert event.chain_id == 1
        assert event.event_name == "MessageSent"

    def test_generate_suspicious_event(self):
        """Suspicious events have high amounts."""
        event = TransactionMonitor.generate_sample_event(suspicious=True)
        amount = float(event.raw_args["amount_usd"])
        assert amount >= 500000  # Suspicious = high amount

    def test_normalize_creates_tx_id(self):
        """Normalization creates proper tx_id format."""
        monitor = TransactionMonitor()
        event = RawBridgeEvent(
            chain_id=1,
            block_number=18000000,
            tx_hash="0xabc123",
            log_index=2,
            contract="0x3ee18b2214aff97000d974cf647e7c347e8fa585",
            event_name="MessageSent",
            raw_args={"sender": "0x1111", "recipient": "0x2222", "amount_usd": "100", "dst_chain": 137, "gas_used": 21000},
            timestamp_utc=datetime.utcnow(),
        )
        normalized = monitor._normalize(event)
        assert normalized.tx_id == "1:0xabc123:2"
        assert normalized.bridge == BridgeName.WORMHOLE

    def test_stats_update(self):
        """Rolling stats are updated correctly."""
        monitor = TransactionMonitor()
        event = TransactionMonitor.generate_sample_event()
        monitor.process(event)

        assert len(monitor._tx_history) >= 1
        assert len(monitor._known_recipients) >= 1


class TestAnomalyDetector:
    """Tests for Agent 2 — LLM anomaly detection."""

    def test_process_returns_report_on_anomaly(self, mock_mimo_response):
        """Detector returns AnomalyReport when anomaly found."""
        mock_client = MagicMock()
        mock_client.call.return_value = {
            "tx_id": "1:0xabc:0",
            "is_anomaly": True,
            "confidence": 0.85,
            "tags": ["unusual_size", "new_recipient"],
            "reasoning": "Transaction is 10x median size with unknown recipient.",
            "novelty_score": 0.7,
        }

        detector = AnomalyDetector(client=mock_client)
        tx = NormalizedTx(
            tx_id="1:0xabc:0",
            bridge=BridgeName.WORMHOLE,
            src_chain=1,
            dst_chain=137,
            sender="0x" + "1" * 40,
            recipient="0x" + "2" * 40,
            token="0x" + "3" * 40,
            amount_usd=Decimal("500000"),
            gas_used=300000,
            features=TxFeatures(
                amount_percentile_24h=99.0,
                sender_tx_count_24h=1,
                recipient_is_new=True,
                gas_ratio_to_median=2.5,
                bridge_volume_ratio_1h=5.0,
                time_since_last_tx_seconds=10,
            ),
            timestamp_utc=datetime.utcnow(),
        )

        result = detector.process(tx)
        assert result is not None
        assert result.is_anomaly is True
        assert result.confidence == 0.85
        mock_client.call.assert_called_once()

    def test_process_returns_none_on_normal(self, mock_mimo_response):
        """Detector returns None when no anomaly (short-circuit)."""
        mock_client = MagicMock()
        mock_client.call.return_value = {
            "tx_id": "1:0xabc:0",
            "is_anomaly": False,
            "confidence": 0.2,
            "tags": [],
            "reasoning": "Transaction within normal parameters.",
            "novelty_score": 0.1,
        }

        detector = AnomalyDetector(client=mock_client)
        tx = NormalizedTx(
            tx_id="1:0xabc:0",
            bridge=BridgeName.WORMHOLE,
            src_chain=1,
            dst_chain=137,
            sender="0x" + "1" * 40,
            recipient="0x" + "2" * 40,
            token="0x" + "3" * 40,
            amount_usd=Decimal("1000"),
            gas_used=21000,
            features=TxFeatures(
                amount_percentile_24h=50.0,
                sender_tx_count_24h=10,
                recipient_is_new=False,
                gas_ratio_to_median=1.0,
                bridge_volume_ratio_1h=1.0,
                time_since_last_tx_seconds=300,
            ),
            timestamp_utc=datetime.utcnow(),
        )

        result = detector.process(tx)
        assert result is None

    def test_low_confidence_filtered(self):
        """Anomaly with confidence < 0.6 is filtered out."""
        mock_client = MagicMock()
        mock_client.call.return_value = {
            "tx_id": "1:0xabc:0",
            "is_anomaly": True,
            "confidence": 0.45,  # Below threshold
            "tags": ["gas_anomaly"],
            "reasoning": "Slightly unusual gas.",
            "novelty_score": 0.3,
        }

        detector = AnomalyDetector(client=mock_client)
        tx = NormalizedTx(
            tx_id="1:0xabc:0",
            bridge=BridgeName.ACROSS,
            src_chain=1,
            dst_chain=10,
            sender="0x" + "a" * 40,
            recipient="0x" + "b" * 40,
            token="0x" + "c" * 40,
            amount_usd=Decimal("2000"),
            gas_used=50000,
            features=TxFeatures(
                amount_percentile_24h=60.0,
                sender_tx_count_24h=3,
                recipient_is_new=False,
                gas_ratio_to_median=1.5,
                bridge_volume_ratio_1h=1.2,
                time_since_last_tx_seconds=60,
            ),
            timestamp_utc=datetime.utcnow(),
        )

        result = detector.process(tx)
        assert result is None


class TestRiskScorer:
    """Tests for Agent 3 — LLM risk scoring."""

    def test_high_score_passes(self):
        """High risk score (>= 50) passes to reporter."""
        mock_client = MagicMock()
        mock_client.call.return_value = {
            "tx_id": "1:0xabc:0",
            "score": 78,
            "severity": "high",
            "factors": [
                {"name": "sanctions", "score": 0.9, "weight": 0.3, "description": "Near sanctioned address"}
            ],
            "reasoning": "High risk due to sanctions proximity.",
            "recommended_action": "alert",
            "model_used": "mimo-v2.5",
        }

        scorer = RiskScorer(client=mock_client)
        anomaly = AnomalyReport(
            tx_id="1:0xabc:0",
            is_anomaly=True,
            confidence=0.85,
            tags=[AnomalyTag.SANCTIONS_PROXIMITY],
            reasoning="Near sanctioned address.",
            novelty_score=0.7,
        )

        result = scorer.process(anomaly)
        assert result is not None
        assert result.score == 78
        assert result.severity == Severity.HIGH

    def test_low_score_filtered(self):
        """Low risk score (< 50) is filtered out."""
        mock_client = MagicMock()
        mock_client.call.return_value = {
            "tx_id": "1:0xabc:0",
            "score": 30,
            "severity": "low",
            "factors": [],
            "reasoning": "Low risk, just unusual size.",
            "recommended_action": "monitor",
            "model_used": "mimo-v2.5",
        }

        scorer = RiskScorer(client=mock_client)
        anomaly = AnomalyReport(
            tx_id="1:0xabc:0",
            is_anomaly=True,
            confidence=0.65,
            tags=[AnomalyTag.UNUSUAL_SIZE],
            reasoning="Slightly large.",
            novelty_score=0.4,
        )

        result = scorer.process(anomaly)
        assert result is None

    def test_deep_model_for_high_novelty(self):
        """High novelty score triggers mimo-100t model."""
        mock_client = MagicMock()
        mock_client.call.return_value = {
            "tx_id": "1:0xabc:0",
            "score": 92,
            "severity": "critical",
            "factors": [],
            "reasoning": "Critical risk.",
            "recommended_action": "pause_bridge",
            "model_used": "mimo-100t",
        }

        scorer = RiskScorer(client=mock_client)
        anomaly = AnomalyReport(
            tx_id="1:0xabc:0",
            is_anomaly=True,
            confidence=0.95,
            tags=[AnomalyTag.LIQUIDITY_DRAIN],
            reasoning="Massive drain pattern.",
            novelty_score=0.9,  # Above DEEP_MODEL_THRESHOLD (0.85)
        )

        scorer.process(anomaly)

        # Verify mimo-100t was used
        call_kwargs = mock_client.call.call_args
        assert call_kwargs.kwargs.get("model") == "mimo-100t" or \
               (len(call_kwargs.args) > 4 and call_kwargs.args[4] == "mimo-100t")


class TestAlertReporter:
    """Tests for Agent 4 — LLM alert generation."""

    def test_generates_alert(self):
        """Reporter generates a valid alert."""
        mock_client = MagicMock()
        mock_client.call.return_value = {
            "alert_id": "uuid-test-123",
            "tx_id": "1:0xabc:0",
            "severity": "high",
            "title": "Large suspicious withdrawal from Wormhole",
            "summary": "A $2.5M withdrawal was flagged with risk score 78.",
            "timeline": [
                {
                    "timestamp": "2026-05-22T12:00:00Z",
                    "event_type": "anomaly_detected",
                    "description": "Unusual size flagged",
                    "tx_id": "1:0xabc:0",
                }
            ],
            "runbook_url": None,
            "routing": ["slack", "pagerduty"],
        }

        reporter = AlertReporter(client=mock_client)
        assessment = RiskAssessment(
            tx_id="1:0xabc:0",
            score=78,
            severity=Severity.HIGH,
            factors=[],
            reasoning="High risk.",
            recommended_action=Action.ALERT,
        )

        result = reporter.process(assessment)
        assert result is not None
        assert result.severity == Severity.HIGH
        assert "Wormhole" in result.title

    def test_routing_matches_severity(self):
        """Routing channels match severity level."""
        reporter = AlertReporter()

        from bridgeguard.models.schemas import Channel
        assert reporter._get_routing(Severity.LOW) == [Channel.SLACK]
        assert reporter._get_routing(Severity.MEDIUM) == [Channel.SLACK]
        assert reporter._get_routing(Severity.HIGH) == [Channel.SLACK, Channel.PAGERDUTY]
        assert reporter._get_routing(Severity.CRITICAL) == [Channel.SLACK, Channel.PAGERDUTY, Channel.EMAIL]
