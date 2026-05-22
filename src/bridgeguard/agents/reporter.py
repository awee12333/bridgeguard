"""Agent 4 — Alert Reporter (LLM).

Generates human-readable alerts from risk assessments.
Routes by severity and builds incident timelines.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from bridgeguard.llm.mimo_client import MiMoClient
from bridgeguard.models.schemas import (
    Alert,
    Channel,
    RiskAssessment,
    Severity,
    TimelineEvent,
)


SYSTEM_PROMPT = """You are BridgeGuard's Alert Reporter. Given a risk assessment and any
correlated recent alerts, produce a concise operator-facing alert.

Title is plain English (no jargon), max 80 chars. Summary states what was detected,
why it matters, and the recommended action. Timeline lists correlated
events oldest-first.

Output strict JSON:
{
  "alert_id": "string (uuid)",
  "tx_id": "string",
  "severity": "low" | "medium" | "high" | "critical",
  "title": "string (max 80 chars)",
  "summary": "string (2-3 sentences for Slack/PD)",
  "timeline": [{"timestamp": "ISO datetime", "event_type": "string", "description": "string", "tx_id": "string or null"}],
  "runbook_url": "string or null",
  "routing": ["slack", "pagerduty", "email", "webhook"]
}

Routing rules:
- LOW/MEDIUM: ["slack"]
- HIGH: ["slack", "pagerduty"]
- CRITICAL: ["slack", "pagerduty", "email"]"""


class AlertReporter:
    """Agent 4: LLM-powered alert generation and routing."""

    def __init__(self, client: MiMoClient | None = None):
        self.client = client or MiMoClient()
        self._recent_alerts: list[Alert] = []

    def process(self, assessment: RiskAssessment) -> Alert:
        """Generate an alert from a risk assessment.

        Always returns an Alert (no short-circuit — this is the final agent).
        """
        user_content = self._build_prompt(assessment)

        result = self.client.call(
            system_prompt=SYSTEM_PROMPT,
            user_content=user_content,
            agent_name="alert_reporter",
            tx_id=assessment.tx_id,
            response_model=Alert,
        )

        # Ensure alert_id is set
        if not result.get("alert_id"):
            result["alert_id"] = str(uuid.uuid4())

        # Ensure routing matches severity
        result["routing"] = self._get_routing(assessment.severity)

        alert = Alert.model_validate(result)

        # Track recent alerts for correlation
        self._recent_alerts.append(alert)
        if len(self._recent_alerts) > 100:
            self._recent_alerts = self._recent_alerts[-100:]

        return alert

    def _build_prompt(self, assessment: RiskAssessment) -> str:
        """Build user prompt with risk assessment and recent context."""
        factors_str = "\n".join(
            f"  - {f.name}: {f.score:.2f} (weight: {f.weight:.2f}) — {f.description}"
            for f in assessment.factors
        )

        recent_str = "None"
        if self._recent_alerts:
            recent_items = self._recent_alerts[-5:]
            recent_str = "\n".join(
                f"  - [{a.severity.value.upper()}] {a.title} (tx: {a.tx_id})"
                for a in recent_items
            )

        return f"""## Risk Assessment
- TX ID: {assessment.tx_id}
- Score: {assessment.score}/100
- Severity: {assessment.severity.value.upper()}
- Recommended action: {assessment.recommended_action.value}
- Model used: {assessment.model_used}
- Reasoning: {assessment.reasoning}

## Risk Factors
{factors_str or "  (none provided)"}

## Recent Alerts (last 30 min)
{recent_str}

Generate a clear, actionable alert for the bridge operator."""

    @staticmethod
    def _get_routing(severity: Severity) -> list[Channel]:
        """Determine routing channels based on severity."""
        routing_map = {
            Severity.LOW: [Channel.SLACK],
            Severity.MEDIUM: [Channel.SLACK],
            Severity.HIGH: [Channel.SLACK, Channel.PAGERDUTY],
            Severity.CRITICAL: [Channel.SLACK, Channel.PAGERDUTY, Channel.EMAIL],
        }
        return routing_map.get(severity, [Channel.SLACK])
