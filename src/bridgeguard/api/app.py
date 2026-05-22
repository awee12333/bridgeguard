"""BridgeGuard FastAPI — REST API + WebSocket for live alerts."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from bridgeguard.models.schemas import BridgeName, Severity
from bridgeguard.storage.database import init_db
from bridgeguard.storage.token_tracker import TokenTracker

app = FastAPI(
    title="BridgeGuard API",
    description="Multi-agent cross-chain bridge security monitoring",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize on startup
tracker = TokenTracker()


@app.on_event("startup")
async def startup():
    init_db()


# === Models ===

class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str = "0.1.0"
    timestamp: str
    tokens_today: int
    daily_target: int = 5_000_000


class TokenSummaryResponse(BaseModel):
    date: str
    agents: list[dict[str, Any]]
    total_tokens: int
    total_calls: int


class ReplayRequest(BaseModel):
    tx_hash: str
    bridge: BridgeName = BridgeName.WORMHOLE


class ReplayResponse(BaseModel):
    tx_id: str
    stopped_at: str
    total_tokens_used: int
    total_latency_ms: int
    has_anomaly: bool
    has_alert: bool
    risk_score: int | None = None
    severity: str | None = None


# === Endpoints ===

@app.get("/api/status", response_model=HealthResponse)
async def get_status():
    """System health and status."""
    tokens_today = tracker.get_total_tokens_today()
    return HealthResponse(
        timestamp=datetime.utcnow().isoformat() + "Z",
        tokens_today=tokens_today,
    )


@app.get("/api/tokens", response_model=TokenSummaryResponse)
async def get_tokens(date: str | None = None):
    """Token usage summary for a given day."""
    summary = tracker.get_daily_summary(date)
    return TokenSummaryResponse(**summary)


@app.get("/api/tokens/{agent}")
async def get_agent_tokens(agent: str, days: int = 7):
    """Token usage for a specific agent."""
    stats = tracker.get_agent_stats(agent, days=days)
    return {"agent": agent, "days": days, "stats": stats}


@app.post("/api/replay", response_model=ReplayResponse)
async def replay_transaction(request: ReplayRequest):
    """Replay a transaction through the pipeline."""
    from bridgeguard.agents.monitor import TransactionMonitor
    from bridgeguard.pipeline import Pipeline as _Pipeline

    pipeline = _Pipeline(tracker=tracker)

    event = TransactionMonitor.generate_sample_event(
        bridge=request.bridge,
        suspicious=True,
    )
    event.tx_hash = request.tx_hash

    result = pipeline.process_event(event)

    return ReplayResponse(
        tx_id=result.tx_id,
        stopped_at=result.stopped_at,
        total_tokens_used=result.total_tokens_used,
        total_latency_ms=result.total_latency_ms,
        has_anomaly=result.anomaly_report is not None,
        has_alert=result.alert is not None,
        risk_score=result.risk_assessment.score if result.risk_assessment else None,
        severity=result.risk_assessment.severity.value if result.risk_assessment else None,
    )


@app.get("/api/alerts")
async def get_alerts(severity: str | None = None, limit: int = 50):
    """List recent alerts."""
    from bridgeguard.storage.database import get_connection
    import json

    with get_connection() as conn:
        if severity:
            rows = conn.execute(
                "SELECT * FROM alerts WHERE severity = ? ORDER BY created_at DESC LIMIT ?",
                (severity, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM alerts ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()

    return {
        "alerts": [dict(row) for row in rows],
        "count": len(rows),
    }


# === WebSocket ===

class ConnectionManager:
    """Manage WebSocket connections for live alert streaming."""

    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                pass


ws_manager = ConnectionManager()


@app.websocket("/ws/alerts")
async def websocket_alerts(websocket: WebSocket):
    """WebSocket endpoint for live alert streaming."""
    await ws_manager.connect(websocket)
    try:
        while True:
            # Keep connection alive, wait for disconnect
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)


def run_server(host: str = "0.0.0.0", port: int = 8000):
    """Run the API server."""
    import uvicorn
    uvicorn.run(app, host=host, port=port)
