"""Agent 1 — Transaction Monitor (Deterministic).

Subscribes to bridge events, normalizes them, computes features.
No LLM calls — pure deterministic processing.
"""

from __future__ import annotations

import hashlib
import random
from datetime import datetime, timedelta
from decimal import Decimal

from bridgeguard.models.schemas import (
    BridgeName,
    NormalizedTx,
    RawBridgeEvent,
    TxFeatures,
)


class TransactionMonitor:
    """Agent 1: Deterministic transaction monitor and normalizer."""

    # Short-circuit threshold: only pass ~15% of txs to next agent
    ESCALATION_THRESHOLD = 0.85  # percentile above which we escalate

    def __init__(self):
        # Rolling stats (in production: Redis-backed)
        self._tx_history: list[NormalizedTx] = []
        self._sender_counts: dict[str, int] = {}
        self._known_recipients: set[str] = set()
        self._hourly_volumes: list[Decimal] = []

    def process(self, event: RawBridgeEvent) -> NormalizedTx | None:
        """Process a raw bridge event into a normalized transaction.

        Returns NormalizedTx if the tx should be escalated, None if filtered out.
        """
        normalized = self._normalize(event)
        features = self._compute_features(normalized)
        normalized.features = features

        # Update rolling stats
        self._update_stats(normalized)

        # Short-circuit: only escalate if features indicate potential anomaly
        if self._should_escalate(features):
            return normalized
        return None

    def _normalize(self, event: RawBridgeEvent) -> NormalizedTx:
        """Normalize raw event into standard schema."""
        args = event.raw_args

        tx_id = f"{event.chain_id}:{event.tx_hash}:{event.log_index}"
        bridge = self._detect_bridge(event.contract)

        return NormalizedTx(
            tx_id=tx_id,
            bridge=bridge,
            src_chain=event.chain_id,
            dst_chain=args.get("dst_chain", 0),
            sender=args.get("sender", "0x" + "0" * 40),
            recipient=args.get("recipient", "0x" + "0" * 40),
            token=args.get("token", "0x" + "0" * 40),
            amount_usd=Decimal(str(args.get("amount_usd", "0"))),
            gas_used=args.get("gas_used", 21000),
            features=TxFeatures(
                amount_percentile_24h=0.0,
                sender_tx_count_24h=0,
                recipient_is_new=False,
                gas_ratio_to_median=1.0,
                bridge_volume_ratio_1h=1.0,
                time_since_last_tx_seconds=0,
            ),
            timestamp_utc=event.timestamp_utc,
        )

    def _compute_features(self, tx: NormalizedTx) -> TxFeatures:
        """Compute deterministic features for anomaly detection."""
        # Amount percentile relative to 24h history
        amounts = [t.amount_usd for t in self._tx_history[-1000:]]
        if amounts:
            below = sum(1 for a in amounts if a <= tx.amount_usd)
            percentile = (below / len(amounts)) * 100
        else:
            percentile = 50.0

        # Sender frequency
        sender_count = self._sender_counts.get(tx.sender, 0)

        # Recipient novelty
        recipient_is_new = tx.recipient not in self._known_recipients

        # Gas ratio
        gas_values = [t.gas_used for t in self._tx_history[-100:]]
        median_gas = sorted(gas_values)[len(gas_values) // 2] if gas_values else 21000
        gas_ratio = tx.gas_used / max(median_gas, 1)

        # Volume ratio (current hour vs average)
        volume_ratio = 1.0
        if self._hourly_volumes:
            avg_volume = sum(self._hourly_volumes) / len(self._hourly_volumes)
            if avg_volume > 0:
                volume_ratio = float(tx.amount_usd / avg_volume)

        # Time since last tx
        if self._tx_history:
            delta = tx.timestamp_utc - self._tx_history[-1].timestamp_utc
            time_since = max(0, int(delta.total_seconds()))
        else:
            time_since = 0

        return TxFeatures(
            amount_percentile_24h=min(percentile, 100.0),
            sender_tx_count_24h=sender_count,
            recipient_is_new=recipient_is_new,
            gas_ratio_to_median=round(gas_ratio, 2),
            bridge_volume_ratio_1h=round(volume_ratio, 2),
            time_since_last_tx_seconds=time_since,
        )

    def _should_escalate(self, features: TxFeatures) -> bool:
        """Determine if transaction should be passed to Agent 2.

        ~15% of transactions should be escalated.
        """
        score = 0.0

        # High amount = suspicious
        if features.amount_percentile_24h > 95:
            score += 0.4
        elif features.amount_percentile_24h > 85:
            score += 0.2

        # New recipient = suspicious
        if features.recipient_is_new:
            score += 0.2

        # Abnormal gas
        if features.gas_ratio_to_median > 2.0 or features.gas_ratio_to_median < 0.3:
            score += 0.15

        # High volume ratio
        if features.bridge_volume_ratio_1h > 3.0:
            score += 0.15

        # Very frequent sender
        if features.sender_tx_count_24h > 50:
            score += 0.1

        return score >= 0.2

    def _update_stats(self, tx: NormalizedTx) -> None:
        """Update rolling statistics."""
        self._tx_history.append(tx)
        # Keep last 24h only (approx 20k txs)
        if len(self._tx_history) > 20000:
            self._tx_history = self._tx_history[-20000:]

        self._sender_counts[tx.sender] = self._sender_counts.get(tx.sender, 0) + 1
        self._known_recipients.add(tx.recipient)

        self._hourly_volumes.append(tx.amount_usd)
        if len(self._hourly_volumes) > 24:
            self._hourly_volumes = self._hourly_volumes[-24:]

    def _detect_bridge(self, contract: str) -> BridgeName:
        """Detect bridge from contract address."""
        # Simplified mapping — in production this would be a full registry
        bridge_map = {
            "0x3ee18b2214aff97000d974cf647e7c347e8fa585": BridgeName.WORMHOLE,
            "0x1a44076050125825900e736c501f859c50fe728c": BridgeName.LAYERZERO,
            "0x5c7bcd6e7de5423a257d81b442095a1a6ced35c5": BridgeName.ACROSS,
            "0x8731d54e9d02c286767d56ac03e8037c07e01e98": BridgeName.STARGATE,
        }
        return bridge_map.get(contract.lower(), BridgeName.WORMHOLE)

    @staticmethod
    def generate_sample_event(
        bridge: BridgeName = BridgeName.WORMHOLE,
        amount_usd: float = 1000.0,
        suspicious: bool = False,
    ) -> RawBridgeEvent:
        """Generate a sample bridge event for testing/demo."""
        sender = "0x" + hashlib.md5(f"sender_{random.randint(1, 100)}".encode()).hexdigest()[:40]
        recipient = "0x" + hashlib.md5(f"recipient_{random.randint(1, 1000)}".encode()).hexdigest()[:40]

        if suspicious:
            amount_usd = random.uniform(500000, 5000000)
            recipient = "0x" + "dead" * 10  # Known suspicious pattern

        return RawBridgeEvent(
            chain_id=1,
            block_number=random.randint(18000000, 19000000),
            tx_hash="0x" + hashlib.sha256(str(random.random()).encode()).hexdigest(),
            log_index=0,
            contract="0x3ee18b2214aff97000d974cf647e7c347e8fa585",
            event_name="MessageSent",
            raw_args={
                "sender": sender,
                "recipient": recipient,
                "token": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
                "amount_usd": str(amount_usd),
                "dst_chain": 137,
                "gas_used": random.randint(100000, 500000) if suspicious else 21000,
            },
            timestamp_utc=datetime.utcnow(),
        )
