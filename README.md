# workflow-coach

> 입문자가 만든 AI/자동화 워크플로우를 읽고, 근거 있는 코칭 피드백 초안을 만들어 **사람 코치가 승인·편집·반려**한 뒤 전달하는 human-in-the-loop 에이전트.

*A human-in-the-loop coaching agent that reviews a beginner's AI/automation workflow and drafts rubric-based feedback for a human coach to approve, edit, or reject.*

## 배경

저는 실무에서 흩어진 사내 지식(코드·정책 히스토리)을 **RAG로 색인하고 MCP 툴로 LLM에 연결해** 질문에 답하는 사내 지식 에이전트를 만들어 운영해 왔고, 사내 AI Guild에서 개발 생산성·자동화를 개선하고 있습니다. 그 과정에서 반복적으로 마주친 병목이 **"입문자가 자기 업무를 어떤 AI/자동화로 옮길지, 무엇이 위험한지 모른다"**는 것이었습니다.

`workflow-coach`는 그 코칭 경험을 **사내 데이터 없이 공개적으로 재현**한 것입니다 — 실무에서 쓰던 `RAG + 커스텀 MCP 툴 + 에이전트 + HITL(사람 개입)` 패턴을 그대로 코칭 도메인에 적용했습니다.

## 무엇을 하나

입문자가 자기 자동화를 글로 제출하면(예: *"고객 문의를 GPT로 분류해 자동 회신하는 Zapier 봇을 만들었어요"*), 이 에이전트가:

1. 제출물을 개별 단계로 분해하고,
2. **규칙 기반 점검**(결정론적)으로 사실 문제를 잡고 — 예: *API 키를 코드에 그대로 박음, 사람 확인 없이 자동 회신, 실패 시 재시도 없음*,
3. **베스트프랙티스 검색(RAG)**으로 근거 카드를 찾아,
4. **강점 · 개선점 · 5점 루브릭(+근거) · 소크라테스식 질문 · 총평** 초안을 스트리밍으로 만들고,
5. **사람 코치가 승인 · 편집 · 반려**한 뒤에만 학습자에게 전달합니다.

정답을 대신 주지 않고 질문·힌트로 유도하며(스포일러 방지), **주관적 판단의 최종 결정권은 항상 사람 코치**에게 있습니다.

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

**핵심 설계 한 가지:** `deliver_feedback` 툴을 에이전트의 `allowed_tools`에서 **의도적으로 제외**했습니다. 그래서 학습자에게 전달하려는 순간 반드시 사람 승인 게이트(`can_use_tool`)가 발화합니다 — "사람이 최종 판단"을 프롬프트 부탁이 아니라 **구조로 강제**한 것. (자세한 설계 판단은 [`docs/DESIGN.md`](docs/DESIGN.md))

## 스택

Python · **Claude Agent SDK**(에이전트 브레인) · **FastMCP**(커스텀 툴 서버) · sentence-transformers(로컬 한국어 임베딩, 추가 키 불필요) · Pydantic(구조화 출력) · FastAPI + SSE(웹 데모) · rich(CLI)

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

이 도구의 코칭 UX·아키텍처는 다음 실제 시스템/연구에서 근거를 가져왔습니다:

- **CoGrader** (ACM UIST 2025) — 사람·LLM 협업 루브릭 설계 + AI 보조 피드백, 최종 판단은 사람. <https://arxiv.org/abs/2507.20655>
- **Tutor CoPilot** (Stanford) — AI가 사람 코치를 코칭(사람은 루프에 잔류), 저평가 코치에게 가장 큰 효과. <https://arxiv.org/abs/2410.03017>
- **Harvard CS50.ai / Khanmigo** — 정답을 스포하지 않고 질문·힌트로 유도. <https://cs50.harvard.edu/x/2025/notes/ai/>
- **Korbit** — 고쳐주는 대신 "왜"를 가르쳐 반복 실수를 막음. <https://www.korbit.ai/>

## 라이선스

MIT
