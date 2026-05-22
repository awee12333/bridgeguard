"""Agent 2 — Anomaly Detector (LLM).

Compares normalized transactions against rolling baseline.
Uses MiMo API to reason about novel patterns.
"""

from __future__ import annotations

import json
from decimal import Decimal

from bridgeguard.llm.mimo_client import MiMoClient
from bridgeguard.models.schemas import (
    AnomalyReport,
    AnomalyTag,
    BaselineSummary,
    BridgeName,
    NormalizedTx,
)


SYSTEM_PROMPT = """You are BridgeGuard's Anomaly Detector. Given a normalized cross-chain
transaction and the bridge's 24h baseline, identify whether this
transaction deviates in a way that warrants security review.

Consider: size relative to baseline, recipient novelty, function
selector deviation, gas profile, source-chain reputation, and
correlation patterns (multiple medium-size txs in a short window).

Output strict JSON matching this schema:
{
  "tx_id": "string",
  "is_anomaly": boolean,
  "confidence": float (0.0-1.0),
  "tags": ["unusual_size", "new_recipient", "function_deviation", "high_frequency", "gas_anomaly", "sanctions_proximity", "cross_chain_mismatch", "liquidity_drain"],
  "reasoning": "string (1-2 sentences)",
  "novelty_score": float (0.0-1.0)
}

Be calibrated: default to is_anomaly=false unless confidence >= 0.6.
Only flag genuine anomalies — false positives waste operator attention."""


class AnomalyDetector:
    """Agent 2: LLM-powered anomaly detection."""

    def __init__(self, client: MiMoClient | None = None):
        self.client = client or MiMoClient()
        self._baselines: dict[BridgeName, BaselineSummary] = {}

    def process(self, tx: NormalizedTx) -> AnomalyReport | None:
        """Analyze a transaction for anomalies.

        Returns AnomalyReport if anomaly detected, None if normal.
        """
        baseline = self._get_baseline(tx.bridge)
        user_content = self._build_prompt(tx, baseline)

        result = self.client.call(
            system_prompt=SYSTEM_PROMPT,
            user_content=user_content,
            agent_name="anomaly_detector",
            tx_id=tx.tx_id,
            response_model=AnomalyReport,
        )

        report = AnomalyReport.model_validate(result)

        # Short-circuit: only pass anomalies with sufficient confidence
        if report.is_anomaly and report.confidence >= 0.6:
            return report
        return None

    def _build_prompt(self, tx: NormalizedTx, baseline: BaselineSummary) -> str:
        """Build user prompt with transaction and baseline context."""
        return f"""## Transaction
- ID: {tx.tx_id}
- Bridge: {tx.bridge.value}
- Source chain: {tx.src_chain} → Destination: {tx.dst_chain}
- Sender: {tx.sender}
- Recipient: {tx.recipient}
- Amount: ${tx.amount_usd:,.2f}
- Gas used: {tx.gas_used:,}
- Timestamp: {tx.timestamp_utc.isoformat()}

## Features
- Amount percentile (24h): {tx.features.amount_percentile_24h:.1f}%
- Sender tx count (24h): {tx.features.sender_tx_count_24h}
- Recipient is new: {tx.features.recipient_is_new}
- Gas ratio to median: {tx.features.gas_ratio_to_median:.2f}x
- Bridge volume ratio (1h): {tx.features.bridge_volume_ratio_1h:.2f}x
- Time since last tx: {tx.features.time_since_last_tx_seconds}s

## 24h Baseline ({baseline.bridge.value})
- Avg tx size: ${baseline.avg_tx_size_usd:,.2f}
- Median tx size: ${baseline.median_tx_size_usd:,.2f}
- P95 tx size: ${baseline.p95_tx_size_usd:,.2f}
- Total txs (24h): {baseline.tx_count_24h:,}
- Unique senders: {baseline.unique_senders_24h:,}
- Unique recipients: {baseline.unique_recipients_24h:,}
- Avg gas: {baseline.avg_gas:,}
- Peak hour volume: ${baseline.peak_hour_volume_usd:,.2f}

Analyze this transaction against the baseline. Is it anomalous?"""

    def _get_baseline(self, bridge: BridgeName) -> BaselineSummary:
        """Get or create baseline for a bridge."""
        if bridge not in self._baselines:
            self._baselines[bridge] = self._default_baseline(bridge)
        return self._baselines[bridge]

    def update_baseline(self, bridge: BridgeName, baseline: BaselineSummary) -> None:
        """Update baseline for a bridge."""
        self._baselines[bridge] = baseline

    @staticmethod
    def _default_baseline(bridge: BridgeName) -> BaselineSummary:
        """Default baseline values for demo/testing."""
        return BaselineSummary(
            bridge=bridge,
            avg_tx_size_usd=Decimal("5200"),
            median_tx_size_usd=Decimal("1800"),
            p95_tx_size_usd=Decimal("45000"),
            tx_count_24h=850,
            unique_senders_24h=420,
            unique_recipients_24h=380,
            avg_gas=185000,
            peak_hour_volume_usd=Decimal("2500000"),
        )
