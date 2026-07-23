from coach.antipatterns import run_all


def _ids(steps: list[str]) -> set[str]:
    return {f.rule_id for f in run_all(steps)}


def test_clean_workflow_has_no_flags():
    steps = [
        "새 문의가 오면(이벤트 트리거) 처리를 시작한다",
        "API 키는 환경변수로 주입한다",
        "외부 API 호출은 실패 시 지수 백오프로 재시도한다",
        "처리 결과는 로그로 남기고 실패하면 슬랙으로 알림을 보낸다",
        "중복 방지 키로 같은 항목을 두 번 처리하지 않는다(멱등성)",
        "반복 호출에는 속도 제한(rate limit)을 적용한다",
        "고객에게 회신을 전송하기 전에 사람이 확인한다",
    ]
    assert _ids(steps) == set()


def test_bad_workflow_flags_expected_rules():
    steps = [
        "OpenAI API 키(sk-abc123def)를 스크립트에 직접 넣고 호출한다",
        "문의를 분류한다",
        "분류 결과대로 고객에게 자동으로 회신을 전송한다",
        "구글시트에 결과를 추가한다",
    ]
    ids = _ids(steps)
    assert "SECRET_INLINE" in ids
    assert "NO_HITL" in ids
    assert "NO_ERROR_HANDLING" in ids
    assert "NO_OBSERVABILITY" in ids


def test_each_flag_points_to_a_card():
    flags = run_all(["sk-abc123을 코드에 넣고 고객에게 자동 전송한다"])
    assert flags
    for f in flags:
        assert f.card_id
        assert f.severity in {"high", "medium", "low"}
