"""규칙 기반(결정론적) 안티패턴 점검.

LLM의 주관적 판단이 아니라 '사실'을 검출한다. 각 Flag는 관련 코퍼스 카드 id를 가리킨다.
휴리스틱이므로 완벽하지 않다 — 사람 코치가 최종 판단한다.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass


@dataclass
class Flag:
    rule_id: str
    severity: str  # high|medium|low
    message: str
    card_id: str

    def to_dict(self) -> dict:
        return asdict(self)


def _has(text: str, *needles: str) -> bool:
    return any(n.lower() in text for n in needles)


def _no_error_handling(t: str, raw: str) -> Flag | None:
    if not _has(t, "실패", "에러", "예외", "오류", "error", "except", "try", "재시도", "retry"):
        return Flag(
            "NO_ERROR_HANDLING",
            "high",
            "실패/에러 처리 언급이 없습니다. 외부 호출·파일 처리는 반드시 실패할 수 있습니다.",
            "error-handling-retry",
        )
    return None


def _no_retry(t: str, raw: str) -> Flag | None:
    external = _has(t, "api", "http", "요청", "호출", "webhook", "웹훅", "ocr", "slack", "슬랙", "메일", "email", "sheet", "시트")
    if external and not _has(t, "재시도", "retry", "백오프", "backoff"):
        return Flag("NO_RETRY", "medium", "외부 호출이 있으나 재시도/백오프가 없습니다.", "error-handling-retry")
    return None


_SECRET_RE = re.compile(
    r"sk-[a-z0-9]|akia[0-9a-z]|ghp_|xox[baprs]-|api[_ ]?key\s*[=:]\s*['\"]?[a-z0-9]"
    r"|token\s*[=:]\s*['\"]?[a-z0-9]|비밀번호\s*[=:]|password\s*[=:]",
    re.I,
)


def _secret_inline(t: str, raw: str) -> Flag | None:
    if _SECRET_RE.search(raw):
        return Flag(
            "SECRET_INLINE",
            "high",
            "비밀정보(API 키/토큰/비밀번호)가 코드·설정에 직접 노출된 것으로 보입니다.",
            "secrets-management",
        )
    return None


def _no_idempotency(t: str, raw: str) -> Flag | None:
    writes = _has(t, "입력", "저장", "추가", "삽입", "전송", "발송", "insert", "append", "write", "생성")
    if writes and not _has(t, "멱등", "중복", "dedup", "idempoten", "이미 처리", "unique"):
        return Flag(
            "NO_IDEMPOTENCY",
            "medium",
            "쓰기/전송 동작이 있으나 중복 방지(멱등성) 장치가 없습니다. 재실행 시 중복될 수 있습니다.",
            "idempotency",
        )
    return None


def _no_rate_limit(t: str, raw: str) -> Flag | None:
    bulk = _has(t, "여러", "매시간", "매일", "반복", "루프", "다수", "모든", "폭주", "대량", "batch", "loop")
    calls = _has(t, "api", "호출", "요청", "http")
    if bulk and calls and not _has(t, "속도 제한", "rate limit", "throttle", "백오프", "backoff", "쿼터", "quota", "배치"):
        return Flag(
            "NO_RATE_LIMIT",
            "medium",
            "반복적 외부 호출이 있으나 속도 제한/백오프가 없습니다. 쿼터 초과·차단 위험.",
            "rate-limits",
        )
    return None


_DESTRUCTIVE = ("삭제", "전송", "발송", "회신", "답장", "결제", "배포", "송금", "delete", "send", "deploy")


def _no_hitl(t: str, raw: str) -> Flag | None:
    if _has(t, *_DESTRUCTIVE) and _has(t, "자동", "바로", "auto") and not _has(
        t, "확인", "승인", "검토", "approve", "review", "사람이", "수동"
    ):
        return Flag(
            "NO_HITL",
            "high",
            "비가역/파괴적 동작(전송·삭제 등)이 사람 확인 없이 자동 실행됩니다.",
            "hitl-checkpoints",
        )
    return None


_JUDGMENT = ("판단", "평가", "승인 여부", "결정", "우선순위", "채점", "심사")


def _over_automation(t: str, raw: str) -> Flag | None:
    if _has(t, *_JUDGMENT) and _has(t, "자동") and not _has(t, "사람", "검토", "확인"):
        return Flag(
            "OVER_AUTOMATION",
            "medium",
            "사람 판단이 필요한 영역(평가·결정)을 사람 검토 없이 자동화하려는 것으로 보입니다.",
            "over-automation",
        )
    return None


def _no_observability(t: str, raw: str) -> Flag | None:
    if not _has(t, "로그", "log", "알림", "notify", "모니터", "monitor", "추적", "기록", "대시보드"):
        return Flag(
            "NO_OBSERVABILITY",
            "medium",
            "로그·실패 알림·실행 추적이 없어 동작 여부와 실패를 알기 어렵습니다.",
            "observability",
        )
    return None


RULES = [
    _no_error_handling,
    _no_retry,
    _secret_inline,
    _no_idempotency,
    _no_rate_limit,
    _no_hitl,
    _over_automation,
    _no_observability,
]


def run_all(workflow_steps: list[str]) -> list[Flag]:
    """단계 목록을 받아 발동한 안티패턴 Flag 목록을 반환한다."""
    raw = "\n".join(workflow_steps)
    t = raw.lower()
    flags: list[Flag] = []
    for rule in RULES:
        flag = rule(t, raw)
        if flag is not None:
            flags.append(flag)
    return flags
