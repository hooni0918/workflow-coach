"""Pydantic 모델: 코퍼스 카드 + 구조화된 코칭 피드백."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class RubricDimension(str, Enum):
    fit = "fit"  # 문제 적합성·적정 자동화
    flow = "flow"  # 트리거·흐름 설계
    reliability = "reliability"  # 신뢰성
    safety = "safety"  # 안전성·HITL
    observability = "observability"  # 관측 가능성


DIMENSION_LABELS_KO: dict[str, str] = {
    "fit": "문제 적합성·적정 자동화",
    "flow": "트리거·흐름 설계",
    "reliability": "신뢰성",
    "safety": "안전성·HITL",
    "observability": "관측 가능성",
}


class Card(BaseModel):
    """corpus/cards/*.md 한 장 (frontmatter + 본문)."""

    id: str
    title: str
    category: str = "general"
    severity: Literal["high", "medium", "low"] = "medium"
    tags: list[str] = Field(default_factory=list)
    rubric_dims: list[RubricDimension] = Field(default_factory=list)
    antipattern_signals: list[str] = Field(default_factory=list)
    body: str = ""


class RubricScore(BaseModel):
    dimension: RubricDimension
    score: int = Field(ge=1, le=5)
    rationale: str
    citations: list[str] = Field(default_factory=list)  # 인용한 카드 id
    needs_human_review: bool = False


class Improvement(BaseModel):
    title: str
    why_it_matters: str  # Korbit: 왜 중요한가
    socratic_question: str  # CS50/Khanmigo: 스스로 생각하게
    concrete_next_step: str | None = None  # 최대 1개, 완성 해답·전체 코드 금지
    citations: list[str] = Field(default_factory=list)


class CoachFeedback(BaseModel):
    strengths: list[str] = Field(default_factory=list)
    improvements: list[Improvement] = Field(default_factory=list)
    rubric: list[RubricScore] = Field(default_factory=list)
    overall: str = ""
    overall_confidence: float = Field(ge=0.0, le=1.0, default=0.7)
