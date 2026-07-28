import pytest
from pydantic import ValidationError

from coach.schema import CoachFeedback, Improvement, RubricDimension, RubricScore


def _feedback() -> CoachFeedback:
    return CoachFeedback(
        strengths=["트리거를 이벤트 기반으로 잡은 점이 좋다"],
        improvements=[
            Improvement(
                title="실패 처리가 없다",
                why_it_matters="외부 호출은 반드시 실패할 수 있어 조용히 멈추면 데이터가 유실된다",
                socratic_question="이 단계가 3번 연속 실패하면 무슨 일이 벌어질까요?",
                concrete_next_step="실패 시 1회 재시도만 우선 추가해보세요",
                citations=["error-handling-retry"],
            )
        ],
        rubric=[
            RubricScore(
                dimension=RubricDimension.reliability,
                score=3,
                rationale="재시도가 없어 신뢰성이 낮다",
                citations=["error-handling-retry"],
                needs_human_review=True,
            )
        ],
        overall="방향은 좋으나 실패 처리를 보강하면 훨씬 견고해집니다.",
        overall_confidence=0.6,
    )


def test_feedback_roundtrips():
    fb = _feedback()
    restored = CoachFeedback.model_validate(fb.model_dump())
    assert restored == fb


@pytest.mark.parametrize("bad_score", [0, 6, -1])
def test_rubric_score_out_of_range_rejected(bad_score):
    with pytest.raises(ValidationError):
        RubricScore(dimension=RubricDimension.fit, score=bad_score, rationale="x")


def test_confidence_bounds_enforced():
    with pytest.raises(ValidationError):
        CoachFeedback(overall_confidence=1.5)
