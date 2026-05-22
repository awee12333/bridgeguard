"""MiMo LLM client — OpenAI-compatible wrapper with retry and token tracking."""

from __future__ import annotations

import json
import os
import time
from typing import Any

from openai import OpenAI
from pydantic import BaseModel

from bridgeguard.models.schemas import TokenUsageRecord
from bridgeguard.storage.token_tracker import TokenTracker


DEFAULT_MODEL = "mimo-v2.5"
DEEP_MODEL = "mimo-100t"


class MiMoClient:
    """Wrapper around OpenAI-compatible MiMo API with retry and tracking."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        tracker: TokenTracker | None = None,
        max_retries: int = 3,
    ):
        self.api_key = api_key or os.getenv("MIMO_API_KEY", "sk-mock")
        self.base_url = base_url or os.getenv("MIMO_BASE_URL", "http://localhost:8000/v1")
        self.tracker = tracker or TokenTracker()
        self.max_retries = max_retries

        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
        )

    def call(
        self,
        system_prompt: str,
        user_content: str,
        agent_name: str,
        tx_id: str | None = None,
        model: str | None = None,
        temperature: float = 0.1,
        response_model: type[BaseModel] | None = None,
    ) -> dict[str, Any]:
        """Make an LLM call with retry and token tracking.

        Returns parsed JSON response dict.
        """
        model = model or DEFAULT_MODEL
        start_ms = int(time.time() * 1000)
        last_error: Exception | None = None

        for attempt in range(self.max_retries):
            try:
                response = self.client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_content},
                    ],
                    temperature=temperature,
                    response_format={"type": "json_object"},
                )

                latency_ms = int(time.time() * 1000) - start_ms
                usage = response.usage

                # Track tokens
                record = TokenUsageRecord(
                    agent=agent_name,
                    model=model,
                    tx_id=tx_id,
                    prompt_tokens=usage.prompt_tokens if usage else 0,
                    completion_tokens=usage.completion_tokens if usage else 0,
                    total_tokens=(usage.prompt_tokens + usage.completion_tokens) if usage else 0,
                    latency_ms=latency_ms,
                    status="ok",
                )
                self.tracker.log(record)

                # Parse response
                content = response.choices[0].message.content or "{}"
                parsed = json.loads(content)

                # Validate against response model if provided
                if response_model:
                    validated = response_model.model_validate(parsed)
                    return validated.model_dump()

                return parsed

            except json.JSONDecodeError as e:
                last_error = e
                # Log error and retry
                latency_ms = int(time.time() * 1000) - start_ms
                self._log_error(agent_name, model, tx_id, latency_ms)
                continue

            except Exception as e:
                last_error = e
                latency_ms = int(time.time() * 1000) - start_ms
                self._log_error(agent_name, model, tx_id, latency_ms)
                if attempt < self.max_retries - 1:
                    # Exponential backoff
                    time.sleep(2 ** attempt)
                continue

        raise RuntimeError(
            f"MiMo API call failed after {self.max_retries} attempts: {last_error}"
        )

    def _log_error(self, agent: str, model: str, tx_id: str | None, latency_ms: int) -> None:
        """Log a failed API call."""
        record = TokenUsageRecord(
            agent=agent,
            model=model,
            tx_id=tx_id,
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            latency_ms=latency_ms,
            status="error",
        )
        self.tracker.log(record)
