"""corpus 로딩·파싱 테스트 (임베딩 모델 다운로드 없이 offline로 동작)."""

from coach import corpus
from coach.schema import Card, RubricDimension

EXPECTED_IDS = {
    "trigger-design",
    "error-handling-retry",
    "idempotency",
    "secrets-management",
    "rate-limits",
    "hitl-checkpoints",
    "over-automation",
    "observability",
}


def test_load_cards_returns_expected_set():
    cards = corpus.load_cards()
    ids = {c.id for c in cards}
    assert EXPECTED_IDS <= ids, f"누락된 카드: {EXPECTED_IDS - ids}"


def test_cards_have_valid_metadata():
    for c in corpus.load_cards():
        assert c.title.strip()
        assert c.severity in {"high", "medium", "low"}
        assert all(isinstance(d, RubricDimension) for d in c.rubric_dims)
        assert c.body.strip()


def test_section_and_question_parsing():
    card = Card(
        id="x",
        title="t",
        body="## 원칙\n원칙 내용\n\n## 왜 중요한가\n중요한 이유\n\n## 코칭 질문\n- 질문1\n- 질문2\n",
    )
    assert "원칙 내용" in corpus.excerpt(card)
    assert "중요한 이유" in corpus.excerpt(card)
    assert corpus.coaching_questions(card) == ["질문1", "질문2"]
