"""BridgeGuard Pipeline — Orchestrates all 4 agents in sequence."""

from __future__ import annotations

import time
from datetime import datetime

from bridgeguard.agents.detector import AnomalyDetector
from bridgeguard.agents.monitor import TransactionMonitor
from bridgeguard.agents.reporter import AlertReporter
from bridgeguard.agents.scorer import RiskScorer
from bridgeguard.llm.mimo_client import MiMoClient
from bridgeguard.models.schemas import (
    NormalizedTx,
    OnChainContext,
    PipelineResult,
    RawBridgeEvent,
)
from bridgeguard.storage.token_tracker import TokenTracker


class Pipeline:
    """Orchestrates the 4-agent pipeline with short-circuits.

    Flow:
        RawBridgeEvent → Monitor → Detector → Scorer → Reporter
                          (det)     (LLM)     (LLM)    (LLM)

    Short-circuits:
        - Monitor: ~85% of txs stop here (no LLM cost)
        - Detector: only anomalies (confidence >= 0.6) pass
        - Scorer: only score >= 50 triggers alert
    """

    def __init__(
        self,
        mimo_client: MiMoClient | None = None,
        tracker: TokenTracker | None = None,
    ):
        self.tracker = tracker or TokenTracker()
        self.client = mimo_client or MiMoClient(tracker=self.tracker)

        # Initialize agents
        self.monitor = TransactionMonitor()
        self.detector = AnomalyDetector(client=self.client)
        self.scorer = RiskScorer(client=self.client)
        self.reporter = AlertReporter(client=self.client)

        # Stats
        self.stats = {
            "total_processed": 0,
            "passed_monitor": 0,
            "passed_detector": 0,
            "passed_scorer": 0,
            "alerts_generated": 0,
        }

    def process_event(
        self,
        event: RawBridgeEvent,
        context: OnChainContext | None = None,
    ) -> PipelineResult:
        """Process a single bridge event through the full pipeline.

        Returns PipelineResult with details of where processing stopped.
        """
        start_ms = int(time.time() * 1000)
        self.stats["total_processed"] += 1

        # === Agent 1: Transaction Monitor (Deterministic) ===
        normalized = self.monitor.process(event)

        if normalized is None:
            # Short-circuited at monitor — no anomaly signals
            return PipelineResult(
                tx_id=f"{event.chain_id}:{event.tx_hash}:{event.log_index}",
                stopped_at="monitor",
                total_tokens_used=0,
                total_latency_ms=int(time.time() * 1000) - start_ms,
            )

        self.stats["passed_monitor"] += 1

        # === Agent 2: Anomaly Detector (LLM) ===
        anomaly_report = self.detector.process(normalized)

        if anomaly_report is None:
            return PipelineResult(
                tx_id=normalized.tx_id,
                stopped_at="detector",
                total_tokens_used=self._get_tokens_since(start_ms),
                total_latency_ms=int(time.time() * 1000) - start_ms,
            )

        self.stats["passed_detector"] += 1

        # === Agent 3: Risk Scorer (LLM) ===
        risk_assessment = self.scorer.process(anomaly_report, context)

        if risk_assessment is None:
            return PipelineResult(
                tx_id=normalized.tx_id,
                stopped_at="scorer",
                anomaly_report=anomaly_report,
                total_tokens_used=self._get_tokens_since(start_ms),
                total_latency_ms=int(time.time() * 1000) - start_ms,
            )

        self.stats["passed_scorer"] += 1

        # === Agent 4: Alert Reporter (LLM) ===
        alert = self.reporter.process(risk_assessment)
        self.stats["alerts_generated"] += 1

        return PipelineResult(
            tx_id=normalized.tx_id,
            stopped_at="reporter",
            anomaly_report=anomaly_report,
            risk_assessment=risk_assessment,
            alert=alert,
            total_tokens_used=self._get_tokens_since(start_ms),
            total_latency_ms=int(time.time() * 1000) - start_ms,
        )

    def process_batch(
        self,
        events: list[RawBridgeEvent],
        context: OnChainContext | None = None,
    ) -> list[PipelineResult]:
        """Process a batch of events."""
        return [self.process_event(event, context) for event in events]

    def get_stats(self) -> dict:
        """Get pipeline processing statistics."""
        total = self.stats["total_processed"]
        return {
            **self.stats,
            "filter_rates": {
                "monitor": f"{((total - self.stats['passed_monitor']) / max(total, 1)) * 100:.1f}%",
                "detector": f"{((self.stats['passed_monitor'] - self.stats['passed_detector']) / max(self.stats['passed_monitor'], 1)) * 100:.1f}%",
                "scorer": f"{((self.stats['passed_detector'] - self.stats['passed_scorer']) / max(self.stats['passed_detector'], 1)) * 100:.1f}%",
            },
            "tokens_today": self.tracker.get_total_tokens_today(),
        }

    def _get_tokens_since(self, start_ms: int) -> int:
        """Estimate tokens used since start (from tracker)."""
        # In production, track per-pipeline-run tokens
        # For now, return today's total as approximation
        return self.tracker.get_total_tokens_today()
