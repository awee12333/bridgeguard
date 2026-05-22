"""BridgeGuard — Pydantic schemas for all agent I/O models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# === Enums ===

class BridgeName(str, Enum):
    WORMHOLE = "wormhole"
    LAYERZERO = "layerzero"
    ACROSS = "across"
    STARGATE = "stargate"
    HOP = "hop"
    MULTICHAIN = "multichain"
    SYNAPSE = "synapse"


class AnomalyTag(str, Enum):
    UNUSUAL_SIZE = "unusual_size"
    NEW_RECIPIENT = "new_recipient"
    FUNCTION_DEVIATION = "function_deviation"
    HIGH_FREQUENCY = "high_frequency"
    GAS_ANOMALY = "gas_anomaly"
    SANCTIONS_PROXIMITY = "sanctions_proximity"
    CROSS_CHAIN_MISMATCH = "cross_chain_mismatch"
    LIQUIDITY_DRAIN = "liquidity_drain"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Action(str, Enum):
    MONITOR = "monitor"
    ALERT = "alert"
    PAUSE_BRIDGE = "pause_bridge"


class Channel(str, Enum):
    SLACK = "slack"
    PAGERDUTY = "pagerduty"
    EMAIL = "email"
    WEBHOOK = "webhook"


# === Agent 1: Transaction Monitor (Deterministic) ===

class RawBridgeEvent(BaseModel):
    """Raw event from bridge contract."""
    chain_id: int
    block_number: int
    tx_hash: str
    log_index: int
    contract: str
    event_name: str
    raw_args: dict[str, Any] = Field(default_factory=dict)
    timestamp_utc: datetime


class TxFeatures(BaseModel):
    """Deterministic features computed by Agent 1."""
    amount_percentile_24h: float = Field(ge=0, le=100)
    sender_tx_count_24h: int = Field(ge=0)
    recipient_is_new: bool
    gas_ratio_to_median: float = Field(ge=0)
    bridge_volume_ratio_1h: float = Field(ge=0)
    time_since_last_tx_seconds: int = Field(ge=0)


class NormalizedTx(BaseModel):
    """Output of Agent 1 — normalized transaction with features."""
    tx_id: str  # f"{chain_id}:{tx_hash}:{log_index}"
    bridge: BridgeName
    src_chain: int
    dst_chain: int
    sender: str
    recipient: str
    token: str
    amount_usd: Decimal
    gas_used: int
    features: TxFeatures
    timestamp_utc: datetime


# === Agent 2: Anomaly Detector (LLM) ===

class BaselineSummary(BaseModel):
    """24h rolling baseline for a bridge."""
    bridge: BridgeName
    avg_tx_size_usd: Decimal
    median_tx_size_usd: Decimal
    p95_tx_size_usd: Decimal
    tx_count_24h: int
    unique_senders_24h: int
    unique_recipients_24h: int
    avg_gas: int
    peak_hour_volume_usd: Decimal


class AnomalyReport(BaseModel):
    """Output of Agent 2 — anomaly detection result."""
    tx_id: str
    is_anomaly: bool
    confidence: float = Field(ge=0.0, le=1.0)
    tags: list[AnomalyTag] = Field(default_factory=list)
    reasoning: str
    novelty_score: float = Field(ge=0.0, le=1.0)


# === Agent 3: Risk Scorer (LLM) ===

class OnChainContext(BaseModel):
    """Additional on-chain context for risk scoring."""
    sender_is_sanctioned: bool = False
    recipient_is_sanctioned: bool = False
    contract_age_days: int = 0
    recent_admin_actions: list[str] = Field(default_factory=list)
    counterparty_cluster_risk: float = Field(ge=0.0, le=1.0, default=0.0)
    bridge_tvl_usd: Decimal = Decimal("0")


class RiskFactor(BaseModel):
    """Individual risk factor with weight."""
    name: str
    score: float = Field(ge=0.0, le=1.0)
    weight: float = Field(ge=0.0, le=1.0)
    description: str


class RiskAssessment(BaseModel):
    """Output of Agent 3 — risk score with reasoning."""
    tx_id: str
    score: int = Field(ge=0, le=100)
    severity: Severity
    factors: list[RiskFactor] = Field(default_factory=list)
    reasoning: str
    recommended_action: Action
    model_used: str = "mimo-v2.5"


# === Agent 4: Alert Reporter (LLM) ===

class TimelineEvent(BaseModel):
    """Single event in an incident timeline."""
    timestamp: datetime
    event_type: str
    description: str
    tx_id: str | None = None


class Alert(BaseModel):
    """Output of Agent 4 — human-readable alert."""
    alert_id: str
    tx_id: str
    severity: Severity
    title: str = Field(max_length=80)
    summary: str
    timeline: list[TimelineEvent] = Field(default_factory=list)
    runbook_url: str | None = None
    routing: list[Channel] = Field(default_factory=list)


# === Token Tracking ===

class TokenUsageRecord(BaseModel):
    """Record of a single LLM API call for token tracking."""
    agent: str
    model: str
    tx_id: str | None = None
    prompt_tokens: int = Field(ge=0)
    completion_tokens: int = Field(ge=0)
    total_tokens: int = Field(ge=0)
    latency_ms: int = Field(ge=0)
    status: str = "ok"  # ok | error | timeout
    timestamp_utc: datetime = Field(default_factory=datetime.utcnow)


# === Pipeline ===

class PipelineResult(BaseModel):
    """Result of processing a single transaction through the pipeline."""
    tx_id: str
    stopped_at: str  # agent name where pipeline stopped
    anomaly_report: AnomalyReport | None = None
    risk_assessment: RiskAssessment | None = None
    alert: Alert | None = None
    total_tokens_used: int = 0
    total_latency_ms: int = 0
