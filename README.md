# 🛡️ BridgeGuard

**Real-time security for the bridges that hold DeFi together.**

Multi-agent monitoring system that detects cross-chain bridge exploits in seconds, not hours. Powered by MiMo API.

[![Tests](https://img.shields.io/badge/tests-42%20passing-brightgreen)]()
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)]()
[![License](https://img.shields.io/badge/license-Apache%202.0-green)]()

---

## Architecture

```
Bridge Events → [Agent 1: Monitor] → [Agent 2: Detector] → [Agent 3: Scorer] → [Agent 4: Reporter]
                 (Deterministic)        (LLM: mimo-v2.5)    (LLM: mimo-v2.5)    (LLM: mimo-v2.5)
                                                             (mimo-v2.5pro deep)
```

| Agent | Type | Purpose | Token Cost |
|-------|------|---------|-----------|
| Transaction Monitor | Deterministic | Normalize events, compute features | 0 |
| Anomaly Detector | LLM | Identify novel patterns vs baseline | ~1,450/call |
| Risk Scorer | LLM | Grade risk 0-100 with reasoning | ~2,400/call |
| Alert Reporter | LLM | Generate human-readable alerts | ~2,000/call |

**Short-circuit design:** ~85% of transactions stop at Agent 1 (zero LLM cost). Only genuinely suspicious activity reaches the LLM agents.

**Daily token target:** ~5,000,000 tokens/day

---

## Quick Start

```bash
# Install
git clone https://github.com/bridgeguard/bridgeguard.git
cd bridgeguard
uv venv .venv && source .venv/bin/activate
uv pip install -e ".[dev]"

# Configure MiMo API
export MIMO_API_KEY="your-key"
export MIMO_BASE_URL="http://your-endpoint/v1"

# Run monitoring simulation
bridgeguard monitor --bridge wormhole --count 50

# Check token usage
bridgeguard tokens

# System status
bridgeguard status

# Replay a transaction
bridgeguard replay --tx-hash 0xabc123...
```

---

## API

```bash
# Start API server
uvicorn bridgeguard.api.app:app --host 0.0.0.0 --port 8000

# Endpoints
GET  /api/status          # System health
GET  /api/tokens          # Token usage summary
GET  /api/tokens/{agent}  # Per-agent stats
GET  /api/alerts          # List alerts
POST /api/replay          # Replay transaction
WS   /ws/alerts           # Live alert stream
```

---

## Testing

```bash
# Run all tests
python -m pytest tests/ -v

# With coverage
python -m pytest tests/ --cov=bridgeguard --cov-report=term-missing

# Results: 42 tests passing
```

---

## Token Consumption

| Agent | Calls/day | Tokens/call | Daily Total |
|-------|-----------|-------------|-------------|
| Monitor (det.) | 20,000 | 0 | 0 |
| Detector | 2,500 | ~1,450 | 3,625,000 |
| Scorer (v2.5) | 510 | ~2,400 | 1,224,000 |
| Scorer (100t) | 90 | ~5,000 | 450,000 |
| Reporter | 100 | ~2,000 | 200,000 |
| **Total** | | | **~5,500,000** |

---

## Project Structure

```
bridgeguard/
├── src/bridgeguard/
│   ├── agents/
│   │   ├── monitor.py      # Agent 1 (deterministic)
│   │   ├── detector.py     # Agent 2 (LLM)
│   │   ├── scorer.py       # Agent 3 (LLM)
│   │   └── reporter.py     # Agent 4 (LLM)
│   ├── models/schemas.py   # Pydantic I/O models
│   ├── llm/mimo_client.py  # MiMo API client
│   ├── storage/
│   │   ├── database.py     # SQLite setup
│   │   └── token_tracker.py
│   ├── pipeline.py         # Pipeline orchestration
│   ├── cli.py              # Click CLI
│   └── api/app.py          # FastAPI server
├── tests/                   # 42 tests
├── PRD.md                   # Product Requirements
├── design.md                # UI/UX Design
└── pyproject.toml
```

---

## Key Features

- **Sub-30s detection** — From on-chain event to operator alert
- **Multi-agent pipeline** — 4 specialized agents with short-circuit
- **Tiered model routing** — mimo-v2.5 default, mimo-v2.5pro for critical cases
- **Per-agent token tracking** — SQLite with full audit trail
- **Rich CLI** — Beautiful terminal output with progress bars
- **REST API** — FastAPI with WebSocket live alerts
- **85% filter rate** — Deterministic agent filters most traffic (zero LLM cost)

---

## Supported Bridges

- Wormhole
- LayerZero
- Across
- Stargate
- Hop
- Multichain
- Synapse

---

## MiMo Models Used

| Model | Purpose | When |
|-------|---------|------|
| `mimo-v2.5` | Primary analysis | All LLM agents (default) |
| `mimo-v2.5pro` | Deep re-scoring | High-novelty anomalies (score ≥ 0.85) |

---

## License

Apache 2.0
