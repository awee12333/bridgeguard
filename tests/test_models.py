"""Tests for Pydantic models/schemas."""

from datetime import datetime
from decimal import Decimal

import pytest

from bridgeguard.models.schemas import (
    Alert,
    AnomalyReport,
    AnomalyTag,
    BaselineSummary,
    BridgeName,
    Channel,
    NormalizedTx,
    OnChainContext,
    PipelineResult,
    RawBridgeEvent,
    RiskAssessment,
    RiskFactor,
    Severity,
    Action,
    TimelineEvent,
    TokenUsageRecord,
    TxFeatures,
)


class TestRawBridgeEvent:
    def test_create_valid(self):
        event = RawBridgeEvent(
            chain_id=1,
            block_number=18000000,
            tx_hash="0x" + "a" * 64,
            log_index=0,
            contract="0x" + "b" * 40,
            event_name="MessageSent",
            raw_args={"sender": "0x1234", "amount_usd": "1000"},
            timestamp_utc=datetime.utcnow(),
        )
        assert event.chain_id == 1
        assert event.event_name == "MessageSent"

    def test_default_raw_args(self):
        event = RawBridgeEvent(
            chain_id=1,
            block_number=18000000,
            tx_hash="0xabc",
            log_index=0,
            contract="0xdef",
            event_name="Deposit",
            timestamp_utc=datetime.utcnow(),
        )
        assert event.raw_args == {}


class TestNormalizedTx:
    def test_create_valid(self):
        tx = NormalizedTx(
            tx_id="1:0xabc:0",
            bridge=BridgeName.WORMHOLE,
            src_chain=1,
            dst_chain=137,
            sender="0x" + "1" * 40,
            recipient="0x" + "2" * 40,
            token="0x" + "3" * 40,
            amount_usd=Decimal("5000.50"),
            gas_used=150000,
            features=TxFeatures(
                amount_percentile_24h=75.0,
                sender_tx_count_24h=5,
                recipient_is_new=True,
                gas_ratio_to_median=1.2,
                bridge_volume_ratio_1h=0.8,
                time_since_last_tx_seconds=120,
            ),
            timestamp_utc=datetime.utcnow(),
        )
        assert tx.bridge == BridgeName.WORMHOLE
        assert tx.amount_usd == Decimal("5000.50")
        assert tx.features.recipient_is_new is True


class TestAnomalyReport:
    def test_create_valid(self):
        report = AnomalyReport(
            tx_id="1:0xabc:0",
            is_anomaly=True,
            confidence=0.85,
            tags=[AnomalyTag.UNUSUAL_SIZE, AnomalyTag.NEW_RECIPIENT],
            reasoning="Transaction size is 10x the 24h median.",
            novelty_score=0.7,
        )
        assert report.is_anomaly is True
        assert len(report.tags) == 2

    def test_confidence_bounds(self):
        with pytest.raises(Exception):
            AnomalyReport(
                tx_id="test",
                is_anomaly=True,
                confidence=1.5,  # Out of bounds
                tags=[],
                reasoning="test",
                novelty_score=0.5,
            )


class TestRiskAssessment:
    def test_create_valid(self):
        assessment = RiskAssessment(
            tx_id="1:0xabc:0",
            score=78,
            severity=Severity.HIGH,
            factors=[
                RiskFactor(
                    name="sanctions_proximity",
                    score=0.9,
                    weight=0.3,
                    description="Recipient 1 hop from sanctioned address",
                )
            ],
            reasoning="High risk due to sanctions proximity and unusual size.",
            recommended_action=Action.ALERT,
            model_used="mimo-v2.5",
        )
        assert assessment.score == 78
        assert assessment.severity == Severity.HIGH

    def test_score_bounds(self):
        with pytest.raises(Exception):
            RiskAssessment(
                tx_id="test",
                score=150,  # Out of bounds
                severity=Severity.LOW,
                factors=[],
                reasoning="test",
                recommended_action=Action.MONITOR,
            )


class TestAlert:
    def test_create_valid(self):
        alert = Alert(
            alert_id="uuid-123",
            tx_id="1:0xabc:0",
            severity=Severity.HIGH,
            title="Large withdrawal from Wormhole bridge",
            summary="A $2.5M withdrawal was detected with high risk score.",
            timeline=[
                TimelineEvent(
                    timestamp=datetime.utcnow(),
                    event_type="anomaly_detected",
                    description="Unusual size flagged",
                    tx_id="1:0xabc:0",
                )
            ],
            routing=[Channel.SLACK, Channel.PAGERDUTY],
        )
        assert alert.severity == Severity.HIGH
        assert len(alert.routing) == 2

    def test_title_max_length(self):
        with pytest.raises(Exception):
            Alert(
                alert_id="uuid-123",
                tx_id="test",
                severity=Severity.LOW,
                title="x" * 81,  # Exceeds 80 char limit
                summary="test",
                routing=[],
            )


class TestTokenUsageRecord:
    def test_create_valid(self):
        record = TokenUsageRecord(
            agent="anomaly_detector",
            model="mimo-v2.5",
            tx_id="1:0xabc:0",
            prompt_tokens=1200,
            completion_tokens=250,
            total_tokens=1450,
            latency_ms=800,
            status="ok",
        )
        assert record.total_tokens == 1450
        assert record.status == "ok"


class TestPipelineResult:
    def test_stopped_at_monitor(self):
        result = PipelineResult(
            tx_id="1:0xabc:0",
            stopped_at="monitor",
            total_tokens_used=0,
            total_latency_ms=5,
        )
        assert result.anomaly_report is None
        assert result.alert is None

    def test_full_pipeline(self):
        result = PipelineResult(
            tx_id="1:0xabc:0",
            stopped_at="reporter",
            anomaly_report=AnomalyReport(
                tx_id="1:0xabc:0",
                is_anomaly=True,
                confidence=0.9,
                tags=[AnomalyTag.UNUSUAL_SIZE],
                reasoning="Big tx",
                novelty_score=0.8,
            ),
            risk_assessment=RiskAssessment(
                tx_id="1:0xabc:0",
                score=85,
                severity=Severity.HIGH,
                factors=[],
                reasoning="High risk",
                recommended_action=Action.ALERT,
            ),
            alert=Alert(
                alert_id="uuid-456",
                tx_id="1:0xabc:0",
                severity=Severity.HIGH,
                title="Critical bridge anomaly",
                summary="Immediate attention required.",
                routing=[Channel.SLACK, Channel.PAGERDUTY],
            ),
            total_tokens_used=5850,
            total_latency_ms=2700,
        )
        assert result.stopped_at == "reporter"
        assert result.alert is not None
        assert result.total_tokens_used == 5850
