"""
AFI Web API — FastAPI + SSE for Streaming Research Agent, weekly memo, topics.
Run: uvicorn api.server:app --reload --port 8000
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import AsyncGenerator, Dict

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

# Project root (parent of api/)
_ROOT = Path(__file__).resolve().parent.parent

app = FastAPI(
    title="AFI Research Agent API",
    description="SSE streaming ReAct agent + weekly memo / topics JSON",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AgentStreamBody(BaseModel):
    question: str = Field(..., min_length=1, description="User question in natural language")


def _ensure_db() -> None:
    from storage import init_db

    init_db()


@app.on_event("startup")
def _startup() -> None:
    try:
        _ensure_db()
    except Exception:
        # Allow server to start for static UI; agent endpoints will fail with clear errors
        pass


@app.post("/api/agent/stream")
async def agent_stream(body: AgentStreamBody) -> StreamingResponse:
    """Stream ReAct steps as SSE: event `step` (JSON) then `done`."""
    from agent.streaming_agent import StreamingResearchAgent

    try:
        _ensure_db()
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {e}") from e

    question = body.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="question is required")

    agent = StreamingResearchAgent()

    async def event_generator() -> AsyncGenerator[bytes, None]:
        try:
            for chunk in agent.stream(question):
                yield chunk.encode("utf-8")
                await asyncio.sleep(0)
        except Exception as e:
            payload = json.dumps({"type": "error", "message": str(e)}, ensure_ascii=False)
            yield f"event: step\ndata: {payload}\n\n".encode("utf-8")
            done = json.dumps(
                {"type": "done", "total_steps": 0, "tools_used": [], "error": str(e)},
                ensure_ascii=False,
            )
            yield f"event: done\ndata: {done}\n\n".encode("utf-8")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/weekly/latest")
async def weekly_latest() -> JSONResponse:
    """Latest stored weekly memo as JSON."""
    from storage import MemoStore

    try:
        _ensure_db()
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e)) from e

    try:
        recent = MemoStore.list_memos(limit=1)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e

    if not recent:
        return JSONResponse({"week_id": None, "memo": None})

    week_id = recent[0].get("week_id")
    memo = MemoStore.load(week_id) if week_id else None
    return JSONResponse({"week_id": week_id, "memo": memo})


@app.get("/api/topics")
async def topics_list(
    limit: int = Query(50, ge=1, le=200),
    weeks: int = Query(4, ge=1, le=52),
) -> JSONResponse:
    """Recent frontier topics from DB (ordered by week_id desc, signal_score desc)."""
    from storage import TopicStore

    try:
        _ensure_db()
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e)) from e

    try:
        rows = TopicStore.load_recent(weeks=weeks)[:limit]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e

    return JSONResponse({"topics": rows, "count": len(rows)})


@app.get("/api/claims/search")
async def claims_search(
    q: str = Query(..., min_length=1, description="Keyword"),
    limit: int = Query(20, ge=1, le=100),
) -> JSONResponse:
    """Search claims by keyword (ILIKE on content/subject)."""
    from storage import ClaimStore

    try:
        _ensure_db()
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e)) from e

    try:
        claims = ClaimStore.search(q, limit=limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e

    return JSONResponse({"query": q, "claims": claims, "count": len(claims)})


@app.get("/api/health")
async def health() -> Dict[str, str]:
    return {"status": "ok", "service": "afi-api"}


# Single-page UI (avoid mounting "/" which can shadow /api in some setups)
@app.get("/")
async def root() -> FileResponse:
    index = _ROOT / "web" / "index.html"
    if not index.is_file():
        raise HTTPException(status_code=404, detail="web/index.html not found")
    return FileResponse(index, media_type="text/html; charset=utf-8")
