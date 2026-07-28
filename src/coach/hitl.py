"""Human-in-the-loop 승인 게이트 (Claude Agent SDK의 can_use_tool).

deliver_feedback 호출을 가로채 사람 코치의 결정을 받는다:
- 승인(approve) → PermissionResultAllow()                         → 초안 그대로 전달
- 편집(edit)    → PermissionResultAllow(updated_input=...)         → 코치 수정본이 전달 payload
- 반려(reject)  → PermissionResultDeny(message=사유)               → 에이전트가 사유 반영해 재작성

deliver_feedback는 allowed_tools에서 제외되므로 이 게이트가 반드시 발화한다.
검색/플래그 툴은 allowed_tools에 있어 여기까지 오지 않지만, 방어적으로 통과시킨다.
반려 상한(config.MAX_REVISION_ROUNDS) 초과 시 현재 초안으로 전달한다(코치가 여전히 최종 소유).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Awaitable, Callable, Literal

from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny

from coach import config
from coach.schema import CoachFeedback

DELIVER_TOOL = "mcp__coach__deliver_feedback"


@dataclass
class CoachDecision:
    action: Literal["approve", "edit", "reject"]
    edited: CoachFeedback | None = None
    notes: str = ""


# (draft, round_no) -> CoachDecision
DecisionProvider = Callable[[CoachFeedback, int], Awaitable[CoachDecision]]


def make_gate(get_decision: DecisionProvider):
    """사람 결정 제공자(get_decision)를 감싸 can_use_tool 콜백을 만든다."""
    state = {"rounds": 0}

    async def gate(tool_name: str, tool_input: dict, context):
        if tool_name != DELIVER_TOOL:
            return PermissionResultAllow()
        state["rounds"] += 1
        draft = CoachFeedback.model_validate(tool_input["feedback"])
        decision = await get_decision(draft, state["rounds"])

        if decision.action == "approve":
            return PermissionResultAllow()
        if decision.action == "edit" and decision.edited is not None:
            return PermissionResultAllow(updated_input={"feedback": decision.edited.model_dump()})
        # reject
        if state["rounds"] >= config.MAX_REVISION_ROUNDS:
            return PermissionResultAllow()  # 상한 도달 → 현재 초안으로 전달
        return PermissionResultDeny(message=decision.notes or "다시 검토해 주세요.")

    return gate
