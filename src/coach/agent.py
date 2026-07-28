"""Claude Agent SDK 세션: 제출물 → 스트리밍 코칭 피드백 (+ HITL 게이트).

한 세션에서 시스템 프롬프트가 강제하는 흐름을 수행한다:
parse → flag_antipatterns → retrieve_practice → draft → self-critique → revise → deliver_feedback.
deliver_feedback는 allowed_tools에서 제외되어 can_use_tool(HITL) 게이트를 거친다.
"""

from __future__ import annotations

import sys
from typing import Callable

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
)

from coach import config
from coach.prompts import SYSTEM

RETRIEVE = "mcp__coach__retrieve_practice"
FLAG = "mcp__coach__flag_antipatterns"
DELIVER = "mcp__coach__deliver_feedback"

_TOOL_LABELS = {
    FLAG: "안티패턴 점검 중…",
    RETRIEVE: "베스트프랙티스 검색 중…",
    DELIVER: "코치 승인 대기…",
}

# on_event(kind, payload) — kind: "text" | "tool" | "done"
EventSink = Callable[[str, dict], None]


def build_options(gate) -> ClaudeAgentOptions:
    """MCP 서버 연결 + allowed_tools(전달 툴 제외) + HITL 게이트 옵션."""
    return ClaudeAgentOptions(
        model=config.MODEL,
        system_prompt=SYSTEM,
        mcp_servers={
            "coach": {
                "type": "stdio",
                "command": sys.executable,
                "args": ["-m", "coach.mcp_server"],
                # 서브프로세스가 coach 패키지를 import 할 수 있도록 src 경로 주입
                "env": {"PYTHONPATH": str(config.SRC_DIR.parent)},
            }
        },
        allowed_tools=[RETRIEVE, FLAG],  # deliver_feedback 제외 → can_use_tool 게이트 발화
        can_use_tool=gate,
    )


async def run_session(submission: str, gate, on_event: EventSink) -> None:
    """제출물을 코칭 세션에 넣고, 스트리밍 이벤트를 on_event로 흘려보낸다."""
    options = build_options(gate)
    async with ClaudeSDKClient(options=options) as client:
        await client.query(submission)
        async for msg in client.receive_response():
            if isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if isinstance(block, TextBlock):
                        on_event("text", {"text": block.text})
                    elif isinstance(block, ToolUseBlock):
                        on_event("tool", {"name": block.name, "label": _TOOL_LABELS.get(block.name, block.name)})
            elif isinstance(msg, ResultMessage):
                on_event("done", {})
