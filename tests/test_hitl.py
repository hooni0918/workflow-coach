"""HITL 게이트 테스트 — API·LLM 없이 오프라인으로 동작(가짜 결정 제공자)."""

import asyncio

from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny

from coach import config
from coach.hitl import DELIVER_TOOL, CoachDecision, make_gate
from coach.schema import CoachFeedback


def _deliver_input() -> dict:
    return {"feedback": CoachFeedback(overall="draft").model_dump()}


def _gate_with(decisions: list[CoachDecision]):
    it = iter(decisions)

    async def get_decision(draft, rnd):
        return next(it)

    return make_gate(get_decision)


def test_approve_allows_unchanged():
    gate = _gate_with([CoachDecision("approve")])
    res = asyncio.run(gate(DELIVER_TOOL, _deliver_input(), None))
    assert isinstance(res, PermissionResultAllow)
    assert res.updated_input is None


def test_edit_allows_with_updated_input():
    edited = CoachFeedback(overall="코치가 고친 총평")
    gate = _gate_with([CoachDecision("edit", edited=edited)])
    res = asyncio.run(gate(DELIVER_TOOL, _deliver_input(), None))
    assert isinstance(res, PermissionResultAllow)
    assert res.updated_input["feedback"]["overall"] == "코치가 고친 총평"


def test_reject_denies_until_cap_then_allows():
    gate = _gate_with([CoachDecision("reject", notes=f"n{i}") for i in range(config.MAX_REVISION_ROUNDS)])
    results = [asyncio.run(gate(DELIVER_TOOL, _deliver_input(), None)) for _ in range(config.MAX_REVISION_ROUNDS)]
    assert isinstance(results[0], PermissionResultDeny)
    assert results[0].message == "n0"
    # 마지막(상한 도달)은 현재 초안으로 전달
    assert isinstance(results[-1], PermissionResultAllow)


def test_non_deliver_tool_passes_through():
    gate = _gate_with([])
    res = asyncio.run(gate("mcp__coach__retrieve_practice", {}, None))
    assert isinstance(res, PermissionResultAllow)
