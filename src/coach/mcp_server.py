"""FastMCP 서버: 코칭 에이전트가 사용하는 커스텀 툴.

- retrieve_practice : 베스트프랙티스/안티패턴 카드 의미검색 (RAG)
- flag_antipatterns : 규칙 기반 안티패턴 점검 (결정론적)
- deliver_feedback  : 최종 피드백 전달 (allowed_tools에서 제외 → can_use_tool 게이트 대상)

주의(중요): stdio 전송이므로 stdout에 절대 print 하지 않는다 (JSON-RPC 오염).
로그는 stderr로만. 실제 로직은 *_impl 순수 함수에 두어 오프라인 단위 테스트가 가능하게 한다.
"""

from __future__ import annotations

import logging
import sys

from fastmcp import FastMCP

from coach import corpus
from coach.antipatterns import run_all
from coach.schema import CoachFeedback

logger = logging.getLogger("coach.mcp")

mcp = FastMCP("coach")


# --- 순수 로직 (테스트 대상) ---
def retrieve_practice_impl(query: str, k: int = 3) -> dict:
    hits = corpus.retrieve(query, k)
    return {
        "cards": [
            {
                "id": h.card.id,
                "title": h.card.title,
                "category": h.card.category,
                "severity": h.card.severity,
                "rubric_dims": [d.value for d in h.card.rubric_dims],
                "excerpt": corpus.excerpt(h.card),
                "coaching_questions": corpus.coaching_questions(h.card),
                "score": round(h.score, 3),
            }
            for h in hits
        ],
        "citations": [h.card.id for h in hits],
    }


def flag_antipatterns_impl(workflow_steps: list[str]) -> dict:
    flags = run_all(workflow_steps)
    return {"checked": len(workflow_steps), "flags": [f.to_dict() for f in flags]}


def deliver_feedback_impl(feedback: CoachFeedback) -> dict:
    logger.info(
        "deliver_feedback: %d improvements, %d rubric scores",
        len(feedback.improvements),
        len(feedback.rubric),
    )
    return {"status": "delivered", "feedback": feedback.model_dump()}


# --- MCP 툴 등록 (얇은 래퍼) ---
@mcp.tool
def retrieve_practice(query: str, k: int = 3) -> dict:
    """제출물의 약점 영역과 관련된 베스트프랙티스 카드를 의미 검색으로 가져온다(근거·인용)."""
    return retrieve_practice_impl(query, k)


@mcp.tool
def flag_antipatterns(workflow_steps: list[str]) -> dict:
    """워크플로우 단계 목록에 대해 규칙 기반(결정론적) 안티패턴을 점검한다."""
    return flag_antipatterns_impl(workflow_steps)


@mcp.tool
def deliver_feedback(feedback: CoachFeedback) -> dict:
    """최종 코칭 피드백을 전달한다. allowed_tools에서 제외되어 사람 승인 게이트(can_use_tool)를 반드시 거친다."""
    return deliver_feedback_impl(feedback)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(levelname)s %(name)s: %(message)s")
    mcp.run()  # stdio (기본)
