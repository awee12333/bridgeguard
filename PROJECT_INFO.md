# BridgeGuard

## Domain
Bridge Security

## Description
Cross-chain bridge security monitoring with multi-agent analysis

## Multi-Agent Architecture
- Agent 1: Transaction Monitor
- Agent 2: Anomaly Detector
- Agent 3: Risk Scorer
- Agent 4: Alert Reporter

## Target Token Consumption
~5M/day

## MiMo API Integration
- Model: mimo-v2.5 (or mimo-100t)
- Endpoint: OpenAI-compatible (https://platform.xiaomimimo.com/v1/chat/completions)
- Pattern: Multi-agent pipeline with token tracking

## Key Patterns (from successful repos)
1. Deterministic + LLM hybrid (verified facts → LLM reasoning)
2. Pydantic models for type safety
3. SQLite token tracking
4. CLI + Web dashboard
5. Async pipeline with retry logic
6. Comprehensive test suite
7. Proof bundle (screenshots, reports)
