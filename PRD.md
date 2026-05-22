# BridgeGuard — Product Requirements Document

**Version:** 1.0
**Date:** 2026-05-22
**Status:** MiMo 100T Grant Submission
**Author:** BridgeGuard Team

---

## 1. Executive Summary

| Field | Value |
|---|---|
| **Project Name** | BridgeGuard |
| **Tagline** | *Real-time security for the bridges that hold DeFi together.* |
| **One-Liner** | Multi-agent monitoring system that detects cross-chain bridge exploits in seconds, not hours. |
| **Domain** | Cross-chain bridge security |
| **Target Token Consumption** | ~5,000,000 tokens/day (≈150M/month) |
| **Key Differentiator** | Real-time multi-agent analysis pipeline (deterministic monitor → LLM anomaly detection → LLM risk scoring → LLM alerting) instead of reactive forensic analysis after funds are gone. |
| **MiMo Model** | `mimo-v2.5` primary, `mimo-100t` for deep risk re-scoring |

Bridge hacks have drained more than $2.8B from cross-chain protocols since 2021. The Ronin ($625M), Wormhole ($323M), Nomad ($190M), and Multichain ($210M) exploits all share one trait: they were detected hours after exploitation began. BridgeGuard collapses that detection window from hours to seconds by streaming every cross-chain transaction through a coordinated four-agent pipeline.

---

## 2. Problem Statement

### 2.1 The Problem

Cross-chain bridges currently secure **$50B+ in TVL**, yet operate with security tooling that lags the threat by orders of magnitude:

- **Detection latency.** Average time-to-detection for a major bridge exploit is **3.5 hours**. By that point, attackers have typically swept the contract and laundered funds through Tornado Cash or RailGun.
- **Reactive monitoring.** Existing tools (Forta, Chainalysis KYT) are tuned for *post-hoc* alerts on flagged addresses. They miss novel exploits that don't match prior signatures.
- **Single-signal alerts.** Most monitoring is rule-based ("withdrawal > $10M → alert"). Sophisticated attackers stay just under thresholds.
- **No risk gradation.** Operators get binary alerts (suspicious / not), with no contextual scoring to triage in a flood of false positives.
- **No correlation.** Anomalies on the source chain are evaluated independently from the destination chain — exactly the seam that bridge exploits target.

### 2.2 Target Users

| Persona | Pain | What BridgeGuard Delivers |
|---|---|---|
| **Bridge operators** (LayerZero, Wormhole, Across, Stargate) | "We don't know we're being drained until Twitter tells us." | Sub-30-second alerts on anomalous flow patterns. |
| **DeFi protocol security teams** | "We integrate 5 bridges and have no unified risk view." | Cross-bridge risk dashboard with normalized scoring. |
| **Bridge insurance underwriters** (Nexus, Sherlock) | "We can't price risk we can't measure in real time." | Continuous risk telemetry per bridge contract. |
| **L2 sequencers** | "Withdrawal queues need exit-fraud detection." | Anomaly detection on settlement layer flows. |

### 2.3 Current Limitations We Solve

1. **Hours → seconds** detection latency.
2. **Rules → reasoning.** LLM agents catch novel patterns that rule engines miss.
3. **Binary → graded** risk scoring (0–100, with reasoning).
4. **Isolated → correlated** source + destination chain analysis.
5. **Post-hoc → predictive.** Anomalies surfaced *during* exploit progression, not after.

---

## 3. Architecture Design

### 3.1 Pipeline Diagram

```
                       ┌────────────────────────────────────┐
                       │        Bridge Event Sources        │
                       │  (RPC subs, Etherscan, Alchemy WS) │
                       └─────────────────┬──────────────────┘
                                         │ raw tx stream
                                         ▼
                  ┌──────────────────────────────────────────┐
                  │  AGENT 1 — Transaction Monitor (det.)    │
                  │  • Pulls cross-chain msgs each block     │
                  │  • Normalizes ABI events                 │
                  │  • Computes deterministic features       │
                  │    (size, frequency, gas, recipients)    │
                  └─────────────────┬────────────────────────┘
                                    │ NormalizedTx
                                    ▼
                  ┌──────────────────────────────────────────┐
                  │  AGENT 2 — Anomaly Detector (LLM)        │
                  │  • Compares against rolling baseline     │
                  │  • Reasons about novel patterns          │
                  │  • Outputs anomaly tags + confidence     │
                  │  Model: mimo-v2.5                        │
                  └─────────────────┬────────────────────────┘
                                    │ AnomalyReport (if flagged)
                                    ▼
                  ┌──────────────────────────────────────────┐
                  │  AGENT 3 — Risk Scorer (LLM)             │
                  │  • Combines anomaly signal + on-chain    │
                  │    context (sanctions, contract age,     │
                  │    counterparty graph)                   │
                  │  • Emits 0–100 risk score with reasoning │
                  │  Model: mimo-v2.5 (mimo-100t for >70)    │
                  └─────────────────┬────────────────────────┘
                                    │ RiskAssessment
                                    ▼
                  ┌──────────────────────────────────────────┐
                  │  AGENT 4 — Alert Reporter (LLM)          │
                  │  • Generates human-readable alert        │
                  │  • Routes by severity (Slack/PD/email)   │
                  │  • Builds incident timeline              │
                  │  Model: mimo-v2.5                        │
                  └─────────────────┬────────────────────────┘
                                    │ Alert
                                    ▼
                  ┌──────────────────────────────────────────┐
                  │  SQLite (token tracking + audit log)     │
                  │  FastAPI dashboard (React SPA)           │
                  │  Webhook fanout (Slack, PagerDuty)       │
                  └──────────────────────────────────────────┘
```

### 3.2 Agent Roles at a Glance

| # | Agent | Type | Trigger | Avg Latency |
|---|---|---|---|---|
| 1 | Transaction Monitor | Deterministic | Every new bridge event | <100ms |
| 2 | Anomaly Detector | LLM | Every NormalizedTx | ~800ms |
| 3 | Risk Scorer | LLM | Every flagged anomaly | ~1.2s |
| 4 | Alert Reporter | LLM | Risk score ≥ 50 | ~600ms |

End-to-end p50: **~2.7s**. p95: **~5s**.

### 3.3 Data Flow

```
Block N → [Monitor] → NormalizedTx ─┐
                                    ├─▶ [Detector] ─▶ AnomalyReport ─┐
                                    │                                 ├─▶ [Scorer] ─▶ RiskAssessment ─┐
                                    │                                 │                                ├─▶ [Reporter] ─▶ Alert
Block N → [Monitor] → NormalizedTx ─┘                                 │                                │
                                                                      │                                │
                                                                      └─ skipped if low novelty        └─ skipped if score < 50
```

Each stage **short-circuits** on low-signal input to control token spend. ~85% of transactions stop at Agent 1 (deterministic only). ~12% reach Agent 2. ~3% reach Agent 3. ~0.5% reach Agent 4.

### 3.4 Error Handling

- **Retry policy.** Exponential backoff (1s → 2s → 4s, max 3 attempts) on transient API errors. Circuit breaker after 10 consecutive failures.
- **Timeout management.** 10s per LLM call, 30s end-to-end pipeline budget. Hard kill on overrun.
- **Graceful degradation.** If Agent 2 is unavailable, Agent 1 still records all transactions and a degraded-mode banner is shown in the dashboard.
- **Idempotency.** Each tx keyed by `(chain_id, tx_hash, log_index)`. Replays are no-ops.
- **Backpressure.** Async queue between agents with bounded size (1000); oldest dropped with a counter, never the newest.
- **Audit trail.** Every agent call (input hash, output, tokens, model, latency) written to SQLite for post-incident review.

---

## 4. Agent Specifications

### 4.1 Agent 1 — Transaction Monitor (Deterministic)

**Purpose.** Subscribe to cross-chain bridge events across supported chains, normalize them into a uniform schema, and compute deterministic features used downstream.

**Input model:**
```python
class RawBridgeEvent(BaseModel):
    chain_id: int
    block_number: int
    tx_hash: str
    log_index: int
    contract: str           # bridge contract address
    event_name: str         # e.g. "MessageSent", "Deposit"
    raw_args: dict[str, Any]
    timestamp_utc: datetime
```

**Output model:**
```python
class NormalizedTx(BaseModel):
    tx_id: str              # f"{chain_id}:{tx_hash}:{log_index}"
    bridge: BridgeName      # enum: WORMHOLE, LAYERZERO, ACROSS, ...
    src_chain: int
    dst_chain: int
    sender: str
    recipient: str
    token: str              # contract address
    amount_usd: Decimal
    gas_used: int
    features: TxFeatures    # rolling stats: 24h volume, sender_age, ...
    timestamp_utc: datetime
```

**Token consumption:** **0** (deterministic). Counts are still logged for parity in the SQLite token table.

**Implementation:** Web3.py + websockets, ABI registry for supported bridges, rolling 24h Redis-backed stats (or SQLite when Redis unavailable).

---

### 4.2 Agent 2 — Anomaly Detector (LLM)

**Purpose.** Decide whether a normalized transaction sits outside the bridge's recent baseline. LLM-driven so that *novel* attack patterns (no prior signature) can still be flagged.

**Input:** `NormalizedTx` + last 24h baseline summary (compressed).

**Output:**
```python
class AnomalyReport(BaseModel):
    tx_id: str
    is_anomaly: bool
    confidence: float        # 0.0–1.0
    tags: list[AnomalyTag]   # e.g. UNUSUAL_SIZE, NEW_RECIPIENT, FUNCTION_DEVIATION
    reasoning: str           # 1–2 sentences, audit trail
    novelty_score: float     # 0.0–1.0, controls escalation
```

**Token estimate per call:**
- Prompt: ~1,200 tokens (system + baseline summary + tx)
- Completion: ~250 tokens
- **~1,450 tokens/call**

**System prompt outline:**
```
You are BridgeGuard's Anomaly Detector. Given a normalized cross-chain
transaction and the bridge's 24h baseline, identify whether this
transaction deviates in a way that warrants security review.

Consider: size relative to baseline, recipient novelty, function
selector deviation, gas profile, source-chain reputation, and
correlation patterns (multiple medium-size txs in a short window).

Output strict JSON matching the AnomalyReport schema. Be calibrated:
default to is_anomaly=false unless confidence ≥ 0.6.
```

**Calls/day estimate:** ~2,500 (12% of 20k bridge txs).

---

### 4.3 Agent 3 — Risk Scorer (LLM)

**Purpose.** Convert an anomaly into a graded risk score with reasoning, factoring in on-chain context the detector didn't see (sanctions lists, contract age, counterparty graph, recent governance changes).

**Input:** `AnomalyReport` + `OnChainContext` (sanctioned addresses, contract age, recent admin actions).

**Output:**
```python
class RiskAssessment(BaseModel):
    tx_id: str
    score: int               # 0–100
    severity: Severity       # LOW | MEDIUM | HIGH | CRITICAL
    factors: list[RiskFactor]
    reasoning: str           # 2–4 sentences
    recommended_action: Action  # MONITOR | ALERT | PAUSE_BRIDGE
```

**Token estimate per call:**
- Prompt: ~2,000 tokens (anomaly + context + scoring rubric)
- Completion: ~400 tokens
- **~2,400 tokens/call (mimo-v2.5)**
- ~5,000 tokens/call when escalated to **mimo-100t** (anomaly score ≥ 0.85)

**System prompt outline:**
```
You are BridgeGuard's Risk Scorer. Given an anomaly report and
relevant on-chain context, produce a calibrated risk score (0–100).

Scoring rubric:
  0–24   informational
  25–49  watch
  50–74  alert (notify operator)
  75–89  high (page on-call)
  90–100 critical (recommend bridge pause)

Weight factors: sanctions exposure, contract age, recipient graph
distance from known-bad clusters, anomaly novelty, USD size.
Justify the score in 2–4 sentences. Output strict JSON.
```

**Calls/day estimate:** ~600 (anomalies that pass detection threshold).

---

### 4.4 Agent 4 — Alert Reporter (LLM)

**Purpose.** Turn structured risk assessments into clear, human-readable alerts. Routes by severity and constructs an incident timeline when multiple alerts cluster.

**Input:** `RiskAssessment` + correlated recent alerts (last 30 min).

**Output:**
```python
class Alert(BaseModel):
    alert_id: str
    tx_id: str
    severity: Severity
    title: str               # ≤ 80 chars
    summary: str             # 2–3 sentences for Slack/PD
    timeline: list[TimelineEvent]
    runbook_url: str | None
    routing: list[Channel]   # SLACK | PAGERDUTY | EMAIL | WEBHOOK
```

**Token estimate per call:**
- Prompt: ~1,500 tokens
- Completion: ~500 tokens
- **~2,000 tokens/call**

**System prompt outline:**
```
You are BridgeGuard's Alert Reporter. Given a risk assessment and any
correlated recent alerts, produce a concise operator-facing alert.

Title is plain English (no jargon). Summary states what was detected,
why it matters, and the recommended action. Timeline lists correlated
events oldest-first. Output strict JSON.
```

**Calls/day estimate:** ~100 (only score ≥ 50).

---

## 5. Token Consumption Plan

### 5.1 Per-Agent Daily Breakdown

Assumes 20,000 cross-chain transactions/day across monitored bridges (current LayerZero + Wormhole + Across baseline).

| Agent | Calls/day | Tokens/call | Daily tokens | Notes |
|---|---:|---:|---:|---|
| 1. Transaction Monitor | 20,000 | 0 | 0 | Deterministic |
| 2. Anomaly Detector | 2,500 | ~1,450 | **3,625,000** | mimo-v2.5 |
| 3. Risk Scorer (v2.5) | 510 | ~2,400 | **1,224,000** | 85% of escalations |
| 3. Risk Scorer (100t) | 90 | ~5,000 | **450,000** | 15% deep re-score |
| 4. Alert Reporter | 100 | ~2,000 | **200,000** | mimo-v2.5 |
| **Subtotal** | | | **~5,499,000** | |
| Overhead (retries, audit summaries) | | | ~500,000 | |
| **Total** | | | **~6,000,000** | Headroom above 5M target |

### 5.2 Projections

| Period | Transactions | Tokens |
|---|---:|---:|
| Daily | 20,000 | ~5–6M |
| Weekly | 140,000 | ~35–42M |
| Monthly | 600,000 | ~150–180M |

### 5.3 Scaling Strategy

- **Vertical (per-bridge):** Add bridges incrementally (LayerZero → +Wormhole → +Across → +Stargate). Each bridge adds ~5–8k tx/day.
- **Adaptive sampling:** When daily budget projection exceeds 90% of target, raise the Agent 2 novelty threshold from 0.6 → 0.7 to reduce escalation rate.
- **Caching:** Risk Scorer caches `(sender, recipient, amount_bucket)` results for 5 minutes to avoid re-scoring repeated tx patterns.
- **Tiered model routing:** 85% of risk scoring stays on `mimo-v2.5`; only the top novelty 15% escalates to `mimo-100t`. This is configurable per bridge.
- **Batch summarization:** Hourly digest job consolidates LOW-severity alerts into a single mimo-v2.5 summary, replacing 20 individual reporter calls with 1.

---

## 6. Technical Stack

| Layer | Choice | Rationale |
|---|---|---|
| Language | **Python 3.10+** | `match`, structural pattern matching, async maturity. |
| LLM API | **MiMo** (`mimo-v2.5`, `mimo-100t`) via OpenAI-compatible client | Drop-in `openai.OpenAI(base_url=...)`. |
| Async client | `httpx` with retry + circuit breaker | Backup path when `openai` SDK lacks features. |
| Data validation | **Pydantic v2** | Type-safe contracts between agents, JSON schema export. |
| Storage | **SQLite** (WAL mode) | Zero-ops, sufficient for token tracking + audit log up to ~10M rows. |
| Migrations | `alembic` | Required for production roll-forward. |
| CLI | **Click + Rich** | Operator commands: `bridgeguard monitor`, `bridgeguard replay`, `bridgeguard tokens`. |
| Web | **FastAPI** + **React SPA** | Real-time dashboard via WebSocket; SPA built with Vite. |
| Realtime | WebSocket (FastAPI) | Push alerts to dashboard. |
| Chain access | `web3.py`, Alchemy WS, Etherscan API | Multi-provider failover. |
| Tests | **pytest** + `pytest-asyncio` + `respx` | Mocked HTTP transports, no network in CI. |
| Lint/format | `ruff`, `mypy --strict` | Strict typing across agent boundaries. |
| Container | Docker multi-stage | <150MB final image. |
| CI | GitHub Actions | Lint, mypy, pytest, build, publish. |

### 6.1 Token Tracking Schema

```sql
CREATE TABLE token_usage (
  id INTEGER PRIMARY KEY,
  ts_utc TEXT NOT NULL,
  agent TEXT NOT NULL,
  model TEXT NOT NULL,
  tx_id TEXT,
  prompt_tokens INTEGER NOT NULL,
  completion_tokens INTEGER NOT NULL,
  total_tokens INTEGER GENERATED ALWAYS AS (prompt_tokens + completion_tokens) VIRTUAL,
  latency_ms INTEGER NOT NULL,
  status TEXT NOT NULL  -- ok | error | timeout
);
CREATE INDEX idx_token_usage_agent_day ON token_usage(agent, substr(ts_utc, 1, 10));
```

---

## 7. Implementation Roadmap

### Phase 1 — MVP (Weeks 1–2)
- Agent 1 (deterministic) on a single bridge (LayerZero, Ethereum ↔ Polygon).
- Agent 2 with mocked baseline; LLM call shape verified.
- SQLite token tracking + Click CLI (`monitor`, `tokens`).
- pytest harness with mocked transports.
- **Exit criteria:** `bridgeguard monitor` runs for 24h without crashes; tokens table populated.

### Phase 2 — Multi-Agent Pipeline (Weeks 3–4)
- Agents 3 and 4 wired in.
- Real baseline computation (24h rolling).
- FastAPI server + minimal SPA showing live tx feed.
- Webhook fanout (Slack only).
- **Exit criteria:** End-to-end p95 < 5s; 100 simulated exploits caught in replay test.

### Phase 3 — Production Hardening (Weeks 5–6)
- Multi-bridge support (Wormhole, Across).
- Circuit breakers, backpressure, graceful shutdown.
- PagerDuty + email routing.
- Adaptive sampling.
- **Exit criteria:** 7-day soak run, <0.1% pipeline error rate, 5M tokens/day sustained.

### Phase 4 — Public Beta (Weeks 7–8)
- React dashboard with risk timeline, replay viewer, runbooks.
- Public API for bridge operators.
- Documentation site.
- 3 design partners onboarded.
- **Exit criteria:** First customer alert acted on in production.

---

## 8. Success Metrics

### 8.1 Token Targets
- **Daily steady-state:** 5M tokens/day (±15%)
- **Cost predictability:** 95% of days within ±10% of forecast
- **Deterministic ratio:** ≥ 85% of txs stop at Agent 1 (no LLM spend)

### 8.2 Accuracy Benchmarks
- **Recall on historical exploits:** Replay Ronin, Wormhole, Nomad, Multichain, Harmony, Poly Network. Target ≥ **5/6 detected** within 60s of first malicious tx.
- **False-positive rate:** < **2%** on normal-traffic days (curated 30-day sample).
- **Severity calibration:** ≤ 1 CRITICAL alert/week during normal operations.

### 8.3 Operational Metrics
- **End-to-end latency:** p95 < 5s, p99 < 10s.
- **Uptime:** 99.5% over rolling 30 days.
- **Mean time to alert (MTTA):** < 30s from on-chain event to operator notification.

### 8.4 User Metrics
- 3 design partner bridges onboarded by end of Phase 4.
- Net Promoter Score (NPS) ≥ 40 from operator survey.
- ≥ 1 publicly attributable "saved funds" incident in first 6 months.

---

## 9. Risk Mitigation

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| **MiMo API outage** | Low | High | Circuit breaker → degraded mode (deterministic Agent 1 keeps logging); secondary path through `httpx` with manual JSON parsing. |
| **LLM hallucination on risk score** | Medium | Medium | Strict Pydantic validation; out-of-range scores treated as errors and re-tried; calibration suite run weekly against labeled historical data. |
| **Token budget overrun** | Medium | Medium | Adaptive sampling kicks in at 90% of daily budget; hard stop at 110% with operator-paged warning. |
| **Chain RPC instability** | High | Medium | Multi-provider (Alchemy, Infura, public RPC) with automatic failover; gap detection + replay. |
| **False positive flood** | Medium | High | Calibration loop + adjustable thresholds per bridge; severity ≤ MEDIUM batched into hourly digest. |
| **Novel attack class missed** | Medium | Critical | LLM agents (vs pure rules) explicitly designed to catch novelty; weekly red-team replay against new exploits in the wild. |
| **SQLite write contention at scale** | Low | Medium | WAL mode + single-writer pattern; migrate to Postgres if sustained > 50 writes/sec. |
| **Operator alert fatigue** | High | High | Severity routing; runbook links; auto-suppress repeated same-cluster alerts within 30 min. |

---

## 10. Grant Application Narrative

### Why this deserves MiMo tokens

Bridge security is the **single highest-leverage application of LLM reasoning in DeFi**. Every other category (lending, DEX, perps) has had years of incremental security tooling. Bridges have not — and they hold $50B. A single prevented exploit pays back the grant by orders of magnitude.

LLM agents are uniquely suited to this problem because **bridge attacks are structurally novel.** Each major exploit (Ronin's compromised validator keys, Wormhole's signature verification bug, Nomad's faulty initialization) had no prior signature. Rule engines were always going to miss them. Reasoning systems can catch them because they reason about *what's unusual*, not *what matches a known-bad pattern*.

BridgeGuard is built specifically to amortize MiMo tokens across the highest-value queries: 85% of transactions never invoke an LLM, and the deep `mimo-100t` model is reserved for the top 0.5% of cases. This is not a token sink — it's a token *multiplier*, where every 1k tokens spent has a credible path to protecting $1M+ in TVL.

### Ecosystem benefits

- **Open methodology.** All agent prompts, scoring rubrics, and replay suites are open source (Apache 2.0). Other security tools can adopt the patterns directly.
- **Public alert feed.** A redacted public feed of HIGH+ alerts goes out as an open WebSocket, benefiting the entire DeFi ecosystem, not just paying customers.
- **MiMo as the security substrate.** A successful BridgeGuard makes MiMo the default model behind real-time DeFi security — a category that didn't previously exist as an LLM workload.
- **Reference architecture.** The deterministic + LLM hybrid pattern, the tiered model routing, and the audit-grade SQLite schema are reusable for any high-stakes monitoring system (oracle integrity, MEV detection, governance attack monitoring).

### Long-term vision

BridgeGuard in year one is a **bridge security tool**. In year two it becomes a **DeFi-wide reasoning layer**, with parallel pipelines for oracles, governance, and L2 settlement. In year three, the same architecture watches the seams between *AI-powered* DeFi protocols — reasoning about reasoning agents — which is the security category that will matter most by 2027.

The bet is simple: cross-chain TVL is going up, exploits are going up, and the only defense that scales with novelty is a model that can reason. MiMo + BridgeGuard makes that defense real.

---

## Appendix A — File / Module Layout (Proposed)

```
bridgeguard/
├── agents/
│   ├── monitor.py        # Agent 1 (deterministic)
│   ├── detector.py       # Agent 2 (LLM)
│   ├── scorer.py         # Agent 3 (LLM)
│   └── reporter.py       # Agent 4 (LLM)
├── models/               # Pydantic schemas
├── chain/                # web3 + ABI registry
├── llm/                  # MiMo client + retry/circuit-breaker
├── storage/              # SQLite + alembic migrations
├── api/                  # FastAPI app
├── web/                  # React SPA (Vite)
├── cli/                  # Click commands
├── tests/                # pytest + respx fixtures
└── pyproject.toml
```

## Appendix B — Open Questions

1. Should mimo-100t escalation threshold (0.85) be per-bridge or global?
2. Public alert feed: real-time or 60s-delayed to avoid front-running?
3. Do we open-source the calibration dataset, or only the methodology?
4. Should Agent 4 generate runbooks dynamically, or only link to curated ones?

— *End of PRD* —
