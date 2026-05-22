"""Agent 3 — Risk Scorer (LLM).

Combines anomaly report with on-chain context to produce a calibrated risk score.
Uses mimo-v2.5 by default, escalates to mimo-100t for high-novelty cases.
"""

from __future__ import annotations

from bridgeguard.llm.mimo_client import DEFAULT_MODEL, DEEP_MODEL, MiMoClient
from bridgeguard.models.schemas import (
    Action,
    AnomalyReport,
    OnChainContext,
    RiskAssessment,
    Severity,
)


SYSTEM_PROMPT = """You are BridgeGuard's Risk Scorer. Given an anomaly report and
relevant on-chain context, produce a calibrated risk score (0-100).

Scoring rubric:
  0-24   informational (LOG only)
  25-49  watch (MONITOR)
  50-74  alert (notify operator)
  75-89  high (page on-call)
  90-100 critical (recommend bridge pause)

Weight factors: sanctions exposure, contract age, recipient graph
distance from known-bad clusters, anomaly novelty, USD size.
Justify the score in 2-4 sentences. Output strict JSON.

Output schema:
{
  "tx_id": "string",
  "score": int (0-100),
  "severity": "low" | "medium" | "high" | "critical",
  "factors": [{"name": "string", "score": float, "weight": float, "description": "string"}],
  "reasoning": "string (2-4 sentences)",
  "recommended_action": "monitor" | "alert" | "pause_bridge",
  "model_used": "string"
}"""


class RiskScorer:
    """Agent 3: LLM-powered risk scoring with tiered model routing."""

    # Novelty threshold for escalation to deep model
    DEEP_MODEL_THRESHOLD = 0.85

    def __init__(self, client: MiMoClient | None = None):
        self.client = client or MiMoClient()

    def process(
        self,
        anomaly: AnomalyReport,
        context: OnChainContext | None = None,
    ) -> RiskAssessment | None:
        """Score risk for an anomaly.

        Returns RiskAssessment if score >= 50, None otherwise (short-circuit).
        """
        if context is None:
            context = OnChainContext()

        # Tiered model routing
        model = DEEP_MODEL if anomaly.novelty_score >= self.DEEP_MODEL_THRESHOLD else DEFAULT_MODEL

        user_content = self._build_prompt(anomaly, context)

        result = self.client.call(
            system_prompt=SYSTEM_PROMPT,
            user_content=user_content,
            agent_name="risk_scorer",
            tx_id=anomaly.tx_id,
            model=model,
            response_model=RiskAssessment,
        )

        # Inject model_used
        result["model_used"] = model
        assessment = RiskAssessment.model_validate(result)

        # Short-circuit: only pass score >= 50 to Alert Reporter
        if assessment.score >= 50:
            return assessment
        return None

    def _build_prompt(self, anomaly: AnomalyReport, context: OnChainContext) -> str:
        """Build user prompt with anomaly and on-chain context."""
        tags_str = ", ".join(t.value for t in anomaly.tags) if anomaly.tags else "none"

        return f"""## Anomaly Report
- TX ID: {anomaly.tx_id}
- Confidence: {anomaly.confidence:.2f}
- Novelty score: {anomaly.novelty_score:.2f}
- Tags: {tags_str}
- Reasoning: {anomaly.reasoning}

## On-Chain Context
- Sender sanctioned: {context.sender_is_sanctioned}
- Recipient sanctioned: {context.recipient_is_sanctioned}
- Contract age: {context.contract_age_days} days
- Recent admin actions: {', '.join(context.recent_admin_actions) or 'none'}
- Counterparty cluster risk: {context.counterparty_cluster_risk:.2f}
- Bridge TVL: ${context.bridge_tvl_usd:,.2f}

Score this anomaly on a 0-100 scale with full reasoning."""
