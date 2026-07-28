"""MCP 서버 테스트 — API 키·LLM 없이 offline로 동작 (임베딩은 monkeypatch로 대체)."""

import asyncio

from coach import corpus, mcp_server
from coach.schema import Card, CoachFeedback


def test_flag_antipatterns_impl_detects_secret():
    out = mcp_server.flag_antipatterns_impl(["sk-abc123을 코드에 넣고 고객에게 자동 전송한다"])
    ids = {f["rule_id"] for f in out["flags"]}
    assert "SECRET_INLINE" in ids
    assert out["checked"] == 1


def test_deliver_feedback_impl_echoes():
    out = mcp_server.deliver_feedback_impl(CoachFeedback(overall="좋은 시작입니다"))
    assert out["status"] == "delivered"
    assert out["feedback"]["overall"] == "좋은 시작입니다"


def test_retrieve_practice_impl_shape(monkeypatch):
    card = Card(id="error-handling-retry", title="에러 처리", body="## 원칙\n원칙 내용\n## 코칭 질문\n- 질문1")
    monkeypatch.setattr(corpus, "retrieve", lambda q, k=3: [corpus.Hit(card=card, score=0.9)])
    out = mcp_server.retrieve_practice_impl("실패하면?")
    assert out["citations"] == ["error-handling-retry"]
    assert out["cards"][0]["coaching_questions"] == ["질문1"]
    assert out["cards"][0]["score"] == 0.9


def test_server_registers_three_tools():
    from fastmcp import Client

    async def _run():
        async with Client(mcp_server.mcp) as c:
            return {t.name for t in await c.list_tools()}

    names = asyncio.run(_run())
    assert {"retrieve_practice", "flag_antipatterns", "deliver_feedback"} <= names
