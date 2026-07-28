# workflow-coach

> 입문자가 만든 AI/자동화 워크플로우를 읽고, 근거 있는 코칭 피드백 초안을 만들어 **사람 코치가 승인·편집·반려**한 뒤 전달하는 human-in-the-loop 에이전트.

*A human-in-the-loop coaching agent that reviews a beginner's AI/automation workflow and drafts rubric-based feedback for a human coach to approve, edit, or reject.*

> ⚠️ 개발 중(WIP) — 아래 마일스톤 참고.

## 왜 (문제)

입문자는 "반복 업무는 있는데 이걸 어떤 AI/자동화로 옮길지" 막막하고, 만들더라도 실패 처리·비밀정보·과자동화 같은 함정에 빠진다. 좋은 코칭은 **정답을 대신 주는 게 아니라** 학습자의 설계에서 강점과 개선점을 짚고 "다음 한 걸음"을 유도한다. 이 프로젝트는 그 코칭 루프를 코드로 재현한다 — 단, **최종 판단은 사람 코치**가 한다.

## 무엇 (핵심)

- 제출된 워크플로우를 파싱 → **규칙 기반 안티패턴 점검**(결정론적) + **베스트프랙티스 RAG 검색**(근거 인용)
- **5점 루브릭 + 근거 + 소크라테스식 후속질문**을 스트리밍 생성 (draft → 자기비평 → 수정)
- **사람 코치 승인/편집/반려 게이트**(HITL) 뒤에서만 피드백 전달

## 아키텍처

```mermaid
flowchart LR
  S[제출 워크플로우] --> A[Coach Agent<br/>Claude Agent SDK]
  A -->|flag_antipatterns| M[FastMCP 서버]
  A -->|retrieve_practice| M
  M --> C[(베스트프랙티스<br/>corpus + 임베딩)]
  A -->|deliver_feedback| G{{HITL 게이트<br/>can_use_tool}}
  G -->|승인 / 편집| D[피드백 전달]
  G -->|반려 + 사유| A
```

## 스택

Python · **Claude Agent SDK**(에이전트 브레인) · **FastMCP**(커스텀 툴 서버) · sentence-transformers(로컬 한국어 임베딩) · Pydantic(구조화 출력) · FastAPI + SSE(웹 데모)

## 상태 (마일스톤)

- [x] **M0** 레포·스캐폴딩
- [x] **M1** corpus + RAG + 안티패턴 규칙
- [x] **M2** FastMCP 서버 (커스텀 툴 3종)
- [x] **M3** 에이전트 + evaluator-optimizer + HITL 게이트 + CLI
- [x] **M4** 웹 데모 (FastAPI+SSE) — *데모 GIF 녹화 예정*

## 실행

```bash
uv sync --extra dev --extra web
cp .env.example .env                     # ANTHROPIC_API_KEY 설정

uv run pytest                            # 오프라인 테스트
uv run python -m coach.corpus build      # 임베딩 캐시 (최초 e5-small 다운로드)

# CLI 데모 (권장)
uv run coach --submission samples/submission_email_triage.md

# 웹 데모 → http://localhost:8000
uv run uvicorn coach.web.app:app --reload
```

> 코칭 피드백 생성(에이전트)에는 `ANTHROPIC_API_KEY`가 필요합니다. 코퍼스 검색·안티패턴 점검·테스트는 키 없이 동작합니다.

## 설계 근거

이 도구의 코칭 UX·아키텍처는 다음 실제 시스템/연구에서 근거를 가져왔다:

- **CoGrader** (ACM UIST 2025) — 사람·LLM 협업 루브릭 설계 + AI 보조 피드백, 최종 판단은 사람. <https://arxiv.org/abs/2507.20655>
- **Tutor CoPilot** (Stanford) — AI가 사람 튜터를 실시간 코칭(사람은 루프에 잔류), 저평가 튜터가 가장 큰 효과. <https://arxiv.org/abs/2410.03017>
- **Harvard CS50.ai / Khanmigo** — 정답을 스포하지 않고 힌트·질문으로 유도. <https://cs50.harvard.edu/x/2025/notes/ai/>
- **Korbit** — 고쳐주는 게 아니라 "왜"를 가르쳐 반복 실수를 막음. <https://www.korbit.ai/>

## 라이선스

MIT
