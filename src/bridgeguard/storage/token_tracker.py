"""Token usage tracker — logs every LLM call to SQLite."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from bridgeguard.models.schemas import TokenUsageRecord
from bridgeguard.storage.database import get_connection, get_db_path


class TokenTracker:
    """Track token usage per agent per call."""

    def __init__(self, db_path: Path | None = None):
        self.db_path = db_path or get_db_path()

    def log(self, record: TokenUsageRecord) -> None:
        """Log a single token usage record."""
        with get_connection(self.db_path) as conn:
            conn.execute(
                """INSERT INTO token_usage (ts_utc, agent, model, tx_id, prompt_tokens, completion_tokens, latency_ms, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    record.timestamp_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    record.agent,
                    record.model,
                    record.tx_id,
                    record.prompt_tokens,
                    record.completion_tokens,
                    record.latency_ms,
                    record.status,
                ),
            )

    def get_daily_summary(self, date: str | None = None) -> dict:
        """Get token usage summary for a day. date format: YYYY-MM-DD."""
        if date is None:
            date = datetime.utcnow().strftime("%Y-%m-%d")
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """SELECT agent, model,
                          COUNT(*) as calls,
                          SUM(prompt_tokens) as total_prompt,
                          SUM(completion_tokens) as total_completion,
                          SUM(prompt_tokens + completion_tokens) as total_tokens,
                          AVG(latency_ms) as avg_latency_ms,
                          SUM(CASE WHEN status = 'error' THEN 1 ELSE 0 END) as errors
                   FROM token_usage
                   WHERE substr(ts_utc, 1, 10) = ?
                   GROUP BY agent, model
                   ORDER BY total_tokens DESC""",
                (date,),
            ).fetchall()
            return {
                "date": date,
                "agents": [dict(row) for row in rows],
                "total_tokens": sum(row["total_tokens"] or 0 for row in rows),
                "total_calls": sum(row["calls"] for row in rows),
            }

    def get_agent_stats(self, agent: str, days: int = 7) -> list[dict]:
        """Get daily stats for a specific agent over N days."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """SELECT substr(ts_utc, 1, 10) as date,
                          COUNT(*) as calls,
                          SUM(prompt_tokens + completion_tokens) as total_tokens,
                          AVG(latency_ms) as avg_latency_ms
                   FROM token_usage
                   WHERE agent = ?
                     AND ts_utc >= strftime('%Y-%m-%dT%H:%M:%SZ', 'now', ?)
                   GROUP BY date
                   ORDER BY date DESC""",
                (agent, f"-{days} days"),
            ).fetchall()
            return [dict(row) for row in rows]

    def get_total_tokens_today(self) -> int:
        """Get total tokens used today."""
        today = datetime.utcnow().strftime("%Y-%m-%d")
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """SELECT COALESCE(SUM(prompt_tokens + completion_tokens), 0) as total
                   FROM token_usage
                   WHERE substr(ts_utc, 1, 10) = ?""",
                (today,),
            ).fetchone()
            return row["total"] if row else 0
