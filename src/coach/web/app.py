"""FastAPI + SSE 웹 데모: 제출물 → 스트리밍 피드백 → 승인/편집/반려.

게이트(에이전트 이벤트 루프 내부)와 사람 결정(별도 HTTP 요청)을 세션별 asyncio.Future로 브리지한다.
실제 에이전트 실행에는 ANTHROPIC_API_KEY가 필요하다.

실행: uv run uvicorn coach.web.app:app --reload  →  http://localhost:8000
"""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from sse_starlette.sse import EventSourceResponse

from coach import config
from coach.agent import run_session
from coach.hitl import CoachDecision, make_gate
from coach.schema import CoachFeedback

app = FastAPI(title="workflow-coach")

_STATIC = Path(__file__).parent / "static"
_SAMPLES_DIR = config.PROJECT_ROOT / "samples"


class Session:
    def __init__(self) -> None:
        self.queue: asyncio.Queue = asyncio.Queue()
        self.decision: asyncio.Future | None = None
        self.loop = asyncio.get_event_loop()


sessions: dict[str, Session] = {}


def _emit(sess: Session, event: str, payload: dict) -> None:
    sess.queue.put_nowait({"event": event, "data": json.dumps(payload, ensure_ascii=False)})


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return (_STATIC / "index.html").read_text(encoding="utf-8")


@app.get("/samples")
async def samples() -> list[dict]:
    out = []
    if _SAMPLES_DIR.exists():
        for p in sorted(_SAMPLES_DIR.glob("*.md")):
            out.append({"name": p.stem, "text": p.read_text(encoding="utf-8")})
    return out


@app.post("/run")
async def run(req: Request) -> dict:
    body = await req.json()
    submission = (body.get("submission") or "").strip()
    if not submission:
        raise HTTPException(400, "submission is empty")

    sid = uuid.uuid4().hex
    sess = Session()
    sessions[sid] = sess

    def on_event(kind: str, payload: dict) -> None:
        _emit(sess, kind, payload)

    async def get_decision(draft: CoachFeedback, round_no: int) -> CoachDecision:
        fut = sess.loop.create_future()
        sess.decision = fut
        _emit(sess, "gate", {"round": round_no, "feedback": draft.model_dump()})
        return await fut

    async def drive() -> None:
        gate = make_gate(get_decision)
        try:
            await run_session(submission, gate, on_event)
        except Exception as e:  # 실행 오류(키 누락 등)를 클라이언트에 알림
            _emit(sess, "error", {"message": str(e)})
        finally:
            _emit(sess, "end", {})

    asyncio.create_task(drive())
    return {"session_id": sid}


@app.get("/stream/{sid}")
async def stream(sid: str) -> EventSourceResponse:
    sess = sessions.get(sid)
    if sess is None:
        raise HTTPException(404, "unknown session")

    async def gen():
        try:
            while True:
                item = await sess.queue.get()
                yield item
                if item["event"] == "end":
                    break
        finally:
            sessions.pop(sid, None)

    return EventSourceResponse(gen())


@app.post("/decision/{sid}")
async def decision(sid: str, req: Request) -> dict:
    sess = sessions.get(sid)
    if sess is None or sess.decision is None or sess.decision.done():
        raise HTTPException(409, "no pending decision")
    body = await req.json()
    action = body.get("action")
    if action not in ("approve", "edit", "reject"):
        raise HTTPException(400, "invalid action")
    edited = CoachFeedback.model_validate(body["feedback"]) if action == "edit" else None
    sess.decision.set_result(CoachDecision(action=action, edited=edited, notes=body.get("notes", "")))
    return {"ok": True}
