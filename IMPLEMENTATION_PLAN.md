# BridgeGuard — Implementation Plan

## Overview
Build BridgeGuard multi-agent bridge security monitoring system.
4 agents, ~5M tokens/day target, Python + Click + FastAPI + SQLite.

---

## Task Breakdown

### Phase 1: Project Setup
- [x] PRD.md
- [x] design.md
- [ ] Task 1.1: Create pyproject.toml + requirements.txt
- [ ] Task 1.2: Create package structure (src/bridgeguard/)
- [ ] Task 1.3: Setup SQLite schema + token tracking

### Phase 2: Models (Pydantic Schemas)
- [ ] Task 2.1: src/bridgeguard/models/schemas.py
  - RawBridgeEvent, NormalizedTx, TxFeatures
  - AnomalyReport, AnomalyTag
  - RiskAssessment, RiskFactor, Severity, Action
  - Alert, TimelineEvent, Channel

### Phase 3: Core Utils
- [ ] Task 3.1: src/bridgeguard/llm/mimo_client.py
  - OpenAI-compatible client wrapper
  - Retry + circuit breaker
  - Token counting
- [ ] Task 3.2: src/bridgeguard/storage/database.py
  - SQLite WAL mode setup
  - token_usage table
  - CRUD operations
- [ ] Task 3.3: src/bridgeguard/storage/token_tracker.py
  - Per-agent token logging
  - Daily/hourly aggregation queries

### Phase 4: Agents
- [ ] Task 4.1: src/bridgeguard/agents/monitor.py (Agent 1 - Deterministic)
  - Subscribe to bridge events (simulated for grant)
  - Normalize raw events → NormalizedTx
  - Compute features (size, frequency, gas, recipients)
  - Short-circuit: pass only 15% to next agent
- [ ] Task 4.2: src/bridgeguard/agents/detector.py (Agent 2 - LLM)
  - Compare tx against rolling baseline
  - MiMo API call with system prompt
  - Output AnomalyReport
  - Short-circuit: pass only anomalies (confidence >= 0.6)
- [ ] Task 4.3: src/bridgeguard/agents/scorer.py (Agent 3 - LLM)
  - Combine anomaly + on-chain context
  - Risk score 0-100 with reasoning
  - Tiered model: mimo-v2.5 default, mimo-100t for high novelty
  - Short-circuit: pass only score >= 50
- [ ] Task 4.4: src/bridgeguard/agents/reporter.py (Agent 4 - LLM)
  - Generate human-readable alert
  - Route by severity
  - Build incident timeline

### Phase 5: Pipeline
- [ ] Task 5.1: src/bridgeguard/pipeline.py
  - Orchestrate agents in sequence
  - Handle short-circuits
  - Error handling + retry
  - Async queue between agents

### Phase 6: CLI
- [ ] Task 6.1: src/bridgeguard/cli.py
  - `bridgeguard monitor` — start monitoring pipeline
  - `bridgeguard replay <tx_hash>` — replay single tx
  - `bridgeguard tokens` — show token usage stats
  - `bridgeguard status` — show system status
  - Rich output (tables, progress bars, colored alerts)

### Phase 7: API
- [ ] Task 7.1: src/bridgeguard/api/app.py
  - FastAPI app setup
  - GET /api/alerts — list alerts
  - GET /api/tokens — token usage stats
  - GET /api/status — system health
  - POST /api/replay — replay a transaction
  - WebSocket /ws/alerts — live alert stream

### Phase 8: Tests
- [ ] Task 8.1: tests/test_models.py — schema validation
- [ ] Task 8.2: tests/test_agents.py — each agent with mocked LLM
- [ ] Task 8.3: tests/test_pipeline.py — end-to-end pipeline
- [ ] Task 8.4: tests/test_cli.py — CLI commands
- [ ] Task 8.5: tests/test_api.py — API endpoints
- [ ] Task 8.6: tests/conftest.py — shared fixtures

### Phase 9: README + Docs
- [ ] Task 9.1: README.md with badges, install, usage, architecture diagram

---

## File Map

```
bridgeguard/
├── pyproject.toml
├── requirements.txt
├── README.md
├── PRD.md
├── design.md
├── src/
│   └── bridgeguard/
│       ├── __init__.py
│       ├── models/
│       │   ├── __init__.py
│       │   └── schemas.py
│       ├── llm/
│       │   ├── __init__.py
│       │   └── mimo_client.py
│       ├── storage/
│       │   ├── __init__.py
│       │   ├── database.py
│       │   └── token_tracker.py
│       ├── agents/
│       │   ├── __init__.py
│       │   ├── monitor.py
│       │   ├── detector.py
│       │   ├── scorer.py
│       │   └── reporter.py
│       ├── pipeline.py
│       ├── cli.py
│       └── api/
│           ├── __init__.py
│           └── app.py
└── tests/
    ├── __init__.py
    ├── conftest.py
    ├── test_models.py
    ├── test_agents.py
    ├── test_pipeline.py
    ├── test_cli.py
    └── test_api.py
```

---

## Dependencies

```
# Core
pydantic>=2.0
openai>=1.0
httpx>=0.25
click>=8.0
rich>=13.0
fastapi>=0.100
uvicorn>=0.23

# Testing
pytest>=7.0
pytest-asyncio>=0.21
pytest-cov>=4.0
respx>=0.20

# Utils
python-dotenv>=1.0
```

---

## Build Order

1. Models (schemas) — foundation, everything depends on this
2. Storage (database + token tracker) — needed by agents
3. LLM client — needed by agents
4. Agents (monitor → detector → scorer → reporter)
5. Pipeline — orchestrates agents
6. CLI — user interface
7. API — programmatic interface
8. Tests — validate everything
9. README — documentation
